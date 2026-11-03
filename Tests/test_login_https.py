import asyncio,hashlib,importlib.util,json,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'Dependencies/python'))
from aiohttp import web
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
accounts=load('https_accounts',ROOT/'Tools/Network/account_service.py')
client=load('https_client',ROOT/'Tools/Network/client_launcher.py')

class LoginHttpsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.store=accounts.AccountStore(self.root,self.root/'Tickets');context,self.fingerprint=accounts.ensure_certificate(self.root/'TLS')
        self.runner=web.AppRunner(accounts.create_app(self.store,world_hash='fixture-world'))
        await self.runner.setup();self.site=web.TCPSite(self.runner,'127.0.0.1',0,ssl_context=context);await self.site.start();self.port=self.site._server.sockets[0].getsockname()[1]
    async def asyncTearDown(self):await self.runner.cleanup();self.temp.cleanup()
    async def request(self,path,body=None,pin=None):return await asyncio.to_thread(client.request_json,'127.0.0.1',self.port,pin or self.fingerprint,path,body)
    async def test_register_login_and_world_identity_over_real_tls(self):
        body={'name':'network_player','password':'a good network test password'}
        created=await self.request('/register',body);logged=await self.request('/login',body)
        self.assertNotEqual(created['ticket'],logged['ticket']);self.assertEqual(logged['name'],'network_player');self.assertEqual(logged['world_hash'],'fixture-world')
        self.assertEqual((await self.request('/status'))['game_port'],7777)
    async def test_wrong_certificate_rejected_before_credentials(self):
        with self.assertRaisesRegex(ValueError,'identidade'):await self.request('/register',{'name':'network_player','password':'a good network test password'},'0'*64)
        with self.store.connect() as db:self.assertEqual(db.execute('SELECT count(*) FROM accounts').fetchone()[0],0)
    async def test_wrong_password_creates_no_ticket(self):
        self.store.register('network_player','a good network test password')
        with self.assertRaisesRegex(ValueError,'Nome ou senha'):await self.request('/login',{'name':'network_player','password':'a wrong network test password'})
        self.assertEqual(list(self.store.tickets.glob('*.json')),[])
    async def test_certificate_identity_persists(self):
        _,fingerprint=accounts.ensure_certificate(self.root/'TLS');self.assertEqual(fingerprint,self.fingerprint)

if __name__=='__main__':unittest.main()
