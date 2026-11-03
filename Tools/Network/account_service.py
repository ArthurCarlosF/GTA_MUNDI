"""HTTPS accounts for this game's self-hosted server; no external account provider."""
from __future__ import annotations
import argparse, asyncio, hashlib, hmac, ipaddress, json, os, re, secrets, sqlite3, ssl, sys, time
from collections import defaultdict, deque
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT=Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[2]
if (ROOT/'GTA_MUNDI/Data/generated/world.json').exists():ROOT=ROOT/'GTA_MUNDI'
sys.path.insert(0,str(ROOT/'Dependencies/python'))

class AccountError(ValueError):pass

class AccountStore:
    def __init__(self,root:Path,tickets:Path,clock=time.time,lifetime=120):
        self.root=Path(root);self.tickets=Path(tickets);self.clock=clock;self.lifetime=min(600,max(30,lifetime))
        self.root.mkdir(parents=True,exist_ok=True);self.tickets.mkdir(parents=True,exist_ok=True)
        self.database=self.root/'accounts.sqlite3'
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS accounts (name TEXT PRIMARY KEY,salt BLOB NOT NULL,verifier BLOB NOT NULL,created_at INTEGER NOT NULL)')
        self.dummy_salt=secrets.token_bytes(16)
    @contextmanager
    def connect(self):
        connection=sqlite3.connect(self.database,timeout=10)
        try:
            with connection:yield connection
        finally:connection.close()
    @staticmethod
    def name(value):
        if not isinstance(value,str) or not re.fullmatch(r'[A-Za-z0-9_]{3,24}',value):raise AccountError('Use de 3 a 24 letras, numeros ou sublinhado no nome.')
        return value.lower()
    @staticmethod
    def password(value):
        if not isinstance(value,str) or not 12<=len(value)<=128:raise AccountError('A senha deve ter entre 12 e 128 caracteres.')
        return value.encode('utf-8')
    @staticmethod
    def derive(password,salt):return hashlib.scrypt(password,salt=salt,n=16384,r=8,p=1,dklen=32,maxmem=64*1024*1024)
    def register(self,name,password):
        name=self.name(name);password=self.password(password);salt=secrets.token_bytes(16);verifier=self.derive(password,salt)
        try:
            with self.connect() as db:db.execute('INSERT INTO accounts VALUES(?,?,?,?)',(name,salt,verifier,int(self.clock())))
        except sqlite3.IntegrityError:raise AccountError('Nao foi possivel criar esta conta. Tente outro nome.') from None
        return name
    def authenticate(self,name,password):
        name=self.name(name);password=self.password(password)
        with self.connect() as db:row=db.execute('SELECT salt,verifier FROM accounts WHERE name=?',(name,)).fetchone()
        candidate=self.derive(password,row[0] if row else self.dummy_salt)
        if row is None or not hmac.compare_digest(candidate,row[1]):raise AccountError('Nome ou senha incorretos.')
        return name
    def issue_ticket(self,name):
        name=self.name(name);self.prune_tickets();token=secrets.token_hex(32)
        data={'name':name,'expires_at':int(self.clock())+self.lifetime,'key':secrets.token_hex(32),'proof':secrets.token_hex(32)}
        temporary=self.tickets/(token+'.tmp');temporary.write_text(json.dumps(data),encoding='utf-8')
        os.replace(temporary,self.tickets/(token+'.json'))
        return {'ticket':token,'expires_at':data['expires_at'],'session_key':data['key'],'proof':data['proof']}
    def prune_tickets(self):
        for path in self.tickets.glob('*.json'):
            try:
                if json.loads(path.read_text(encoding='utf-8')).get('expires_at',0)<self.clock():path.unlink()
            except (FileNotFoundError,json.JSONDecodeError):pass

class RateLimiter:
    def __init__(self,limit=10,window=60,clock=time.monotonic):self.limit=limit;self.window=window;self.clock=clock;self.entries=defaultdict(deque)
    def allow(self,identity):
        now=self.clock()
        if identity not in self.entries and len(self.entries)>=2048:
            self.entries={key:times for key,times in self.entries.items() if times and now-times[-1]<self.window}
            self.entries=defaultdict(deque,self.entries)
            if len(self.entries)>=2048:return False
        events=self.entries[identity]
        while events and now-events[0]>=self.window:events.popleft()
        if len(events)>=self.limit:return False
        events.append(now);return True

def ensure_certificate(directory:Path):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes,serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID,ExtendedKeyUsageOID
    directory.mkdir(parents=True,exist_ok=True);cert_path=directory/'server.crt';key_path=directory/'server.key'
    if not cert_path.exists() and not key_path.exists():
        key=ec.generate_private_key(ec.SECP256R1());subject=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'GTA MUNDI self-hosted server')]);now=datetime.now(timezone.utc)
        cert=(x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(key.public_key()).serial_number(x509.random_serial_number())
              .not_valid_before(now-timedelta(minutes=5)).not_valid_after(now+timedelta(days=365))
              .add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost'),x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]),critical=False)
              .add_extension(x509.BasicConstraints(ca=False,path_length=None),critical=True)
              .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),critical=False).sign(key,hashes.SHA256()))
        key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
        cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    if not cert_path.exists() or not key_path.exists():raise RuntimeError('Certificado incompleto; preservar arquivos e reparar antes de iniciar.')
    cert=x509.load_pem_x509_certificate(cert_path.read_bytes())
    if cert.not_valid_after_utc<=datetime.now(timezone.utc):raise RuntimeError('Certificado expirado; gere um novo convite apos renovar o certificado.')
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);context.minimum_version=ssl.TLSVersion.TLSv1_2;context.load_cert_chain(cert_path,key_path)
    return context,cert.fingerprint(hashes.SHA256()).hex()

def create_app(store,game_port=7777,registration=True,world_hash=''):
    from aiohttp import web
    limiter=RateLimiter();work=asyncio.Semaphore(2)
    async def status(request):
        return web.json_response({'game':'GTA MUNDI','game_port':game_port,'registration':registration,'world_hash':world_hash},headers={'Cache-Control':'no-store'})
    async def credentials(request):
        if not limiter.allow(request.remote or 'unknown'):return web.json_response({'error':'Muitas tentativas. Aguarde um minuto.'},status=429)
        if request.content_type!='application/json':return web.json_response({'error':'Envie JSON.'},status=415)
        try:
            async with asyncio.timeout(10):body=await request.json()
            if not isinstance(body,dict):raise AccountError('Dados de conta invalidos.')
            async with asyncio.timeout(15):
                async with work:
                    name=body.get('name');password=body.get('password')
                    if request.path=='/register':
                        if not registration:return web.json_response({'error':'Criacao de contas desativada.'},status=403)
                        name=await asyncio.to_thread(store.register,name,password)
                    else:name=await asyncio.to_thread(store.authenticate,name,password)
                    ticket=store.issue_ticket(name)
            return web.json_response({'name':name,**ticket,'game_port':game_port,'world_hash':world_hash},headers={'Cache-Control':'no-store'})
        except AccountError as error:return web.json_response({'error':str(error)},status=400 if request.path=='/register' else 401)
        except (json.JSONDecodeError,UnicodeDecodeError,TimeoutError):return web.json_response({'error':'Solicitacao invalida ou tempo esgotado.'},status=400)
    app=web.Application(client_max_size=4096);app.router.add_get('/status',status);app.router.add_post('/register',credentials);app.router.add_post('/login',credentials)
    return app

def main():
    from aiohttp import web
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--state-dir',type=Path)
    parser.add_argument('--host',default='127.0.0.1')
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--game-port',type=int,default=7777)
    parser.add_argument('--closed-registration',action='store_true')
    parser.add_argument('--init-only',action='store_true')
    args=parser.parse_args()
    root=args.root.resolve()
    network=args.state_dir.resolve() if args.state_dir else root/'Saved/Network'
    if getattr(sys,'frozen',False):
        distribution=Path(sys.executable).resolve().parent
        if args.state_dir is None or network.is_relative_to(distribution):
            parser.error('Use INICIAR_SERVIDOR.ps1 com dados de contas fora da pasta de distribuicao.')
    world_hash=hashlib.sha256((root/'Data/generated/world.json').read_bytes()).hexdigest()
    store=AccountStore(network,network/'Tickets',lifetime=600)
    context,fingerprint=ensure_certificate(network/'TLS')
    invitation={'server':'127.0.0.1','auth_port':args.port,'game_port':args.game_port,'certificate_sha256':fingerprint,'world_hash':world_hash}
    (network/'server-invite.json').write_text(json.dumps(invitation,indent=2),encoding='utf-8')
    print('Conta HTTPS pronta. Convite publico: Saved/Network/server-invite.json',flush=True)
    if not args.init_only:web.run_app(create_app(store,args.game_port,not args.closed_registration,world_hash),host=args.host,port=args.port,ssl_context=context,access_log=None,handler_cancellation=True,shutdown_timeout=10,keepalive_timeout=10)

if __name__=='__main__':main()
