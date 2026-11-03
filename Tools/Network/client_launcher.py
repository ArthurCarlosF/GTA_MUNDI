"""Interactive login; validates the server certificate pin before sending a password."""
import hashlib, hmac, http.client, json, queue, re, ssl, subprocess, sys, tempfile, threading, time
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

ROOT=Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[2]

def request_json(host,port,fingerprint,path,payload=None):
    if not re.fullmatch(r'[A-Za-z0-9.-]{1,253}',host):raise ValueError('Endereco de servidor invalido.')
    if not re.fullmatch(r'[a-fA-F0-9]{64}',fingerprint):raise ValueError('Carregue o convite com a identidade do servidor.')
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT);context.check_hostname=False;context.verify_mode=ssl.CERT_NONE;context.minimum_version=ssl.TLSVersion.TLSv1_2
    connection=http.client.HTTPSConnection(host,int(port),timeout=15,context=context)
    try:
        connection.connect();actual=hashlib.sha256(connection.sock.getpeercert(binary_form=True)).hexdigest()
        if not hmac.compare_digest(actual,fingerprint.lower()):raise ValueError('A identidade do servidor mudou. Confira um novo convite com o dono do servidor.')
        body=json.dumps(payload).encode() if payload is not None else None
        connection.request('POST' if payload is not None else 'GET',path,body,{'Content-Type':'application/json','Connection':'close'})
        response=connection.getresponse();raw=response.read(16385)
        if len(raw)>16384:raise ValueError('Resposta de servidor invalida.')
        result=json.loads(raw)
        if response.status!=200:raise ValueError(result.get('error','Nao foi possivel entrar.'))
        return result
    finally:connection.close()

def session_key_file(ticket,session_key):
    if not all(re.fullmatch(r'[a-f0-9]{64}',value) for value in (ticket,session_key)):raise ValueError('Acesso de jogo invalido.')
    directory=Path(tempfile.gettempdir())/'GTA_MUNDI_Sessions';directory.mkdir(parents=True,exist_ok=True)
    for previous in directory.glob('gta_mundi_session_*.json'):
        try:
            if previous.stat().st_mtime<time.time()-610:previous.unlink()
        except FileNotFoundError:pass
    path=directory/f'gta_mundi_session_{ticket}.json'
    with path.open('x',encoding='utf-8') as stream:json.dump({'token':ticket,'key':session_key},stream)
    return path

def game_url(host,game_port,ticket,proof):
    if not all(re.fullmatch(r'[a-f0-9]{64}',value) for value in (ticket,proof)):raise ValueError('Acesso de jogo invalido.')
    return f'{host}:{int(game_port)}?EncryptionToken={ticket}?LoginId={ticket}?Ticket={proof}'

def game_command(host,game_port,ticket,proof,key_file):
    url=game_url(host,game_port,ticket,proof);options=['-d3d11','-windowed','-ResX=1280','-ResY=720',f'-SessionKeyFile={key_file}']
    packaged=ROOT/'GTA_MUNDI.exe'
    if packaged.exists():return [str(packaged),url,*options]
    archived=ROOT/'Build/Windows/GTA_MUNDI.exe'
    if archived.exists():return [str(archived),url,*options]
    editor=Path('D:/UE_5.5/Engine/Binaries/Win64/UnrealEditor.exe')
    if editor.exists() and (ROOT/'GTA_MUNDI.uproject').exists():return [str(editor),str(ROOT/'GTA_MUNDI.uproject'),url,'-game',*options]
    raise ValueError('O executavel do jogo nao foi encontrado ao lado do launcher.')

def main():
    app=tk.Tk();app.title('GTA MUNDI — Entrar no mundo');app.geometry('550x425');app.resizable(False,False)
    frame=ttk.Frame(app,padding=24);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='GTA MUNDI',font=('Segoe UI',22,'bold')).pack(anchor='w')
    ttk.Label(frame,text='Cidade Industrial • Barreiro',font=('Segoe UI',11)).pack(anchor='w',pady=(0,15))
    profile={};server=tk.StringVar(value='127.0.0.1');name=tk.StringVar();password=tk.StringVar();status=tk.StringVar(value='Carregue o convite enviado pelo dono do servidor.')
    def load_profile(path=None):
        path=path or filedialog.askopenfilename(title='Convite do servidor',filetypes=[('Convite JSON','*.json')])
        if not path:return
        try:
            data=json.loads(Path(path).read_text(encoding='utf-8-sig'))
            if not re.fullmatch(r'[a-fA-F0-9]{64}',data.get('certificate_sha256','')):raise ValueError('Convite invalido.')
            profile.clear();profile.update(data);server.set(data.get('server','127.0.0.1'));status.set('Servidor identificado. Digite sua conta para entrar.')
        except Exception as error:messagebox.showerror('Convite',str(error))
    ttk.Button(frame,text='Carregar convite do servidor',command=load_profile).pack(anchor='w',pady=(0,8))
    for label,variable,mask in [('Servidor',server,None),('Nome de jogador',name,None),('Senha',password,'•')]:
        ttk.Label(frame,text=label).pack(anchor='w');entry=ttk.Entry(frame,textvariable=variable,show=mask or '',width=55);entry.pack(fill='x',pady=(2,8))
    messages=queue.Queue();buttons=[]
    def submit(register=False):
        if not profile:messagebox.showinfo('Servidor','Carregue o convite do servidor primeiro.');return
        host=server.get().strip();username=name.get().strip();secret=password.get();password.set('')
        for button in buttons:button.configure(state='disabled')
        status.set('Confirmando acesso com o servidor…')
        def worker():
            try:
                result=request_json(host,profile.get('auth_port',8765),profile['certificate_sha256'],'/register' if register else '/login',{'name':username,'password':secret})
                project=ROOT/'GTA_MUNDI' if (ROOT/'GTA_MUNDI/Data/generated/world.json').exists() else ROOT
                manifest=project/'Data/generated/world.json'
                if not manifest.exists() or hashlib.sha256(manifest.read_bytes()).hexdigest()!=result.get('world_hash'):raise ValueError('Seu mapa difere do servidor. Instale a mesma versao do jogo.')
                key_file=session_key_file(result['ticket'],result['session_key'])
                try:subprocess.Popen(game_command(host,result['game_port'],result['ticket'],result['proof'],key_file),cwd=ROOT)
                except Exception:key_file.unlink(missing_ok=True);raise
                messages.put((True,'Jogo iniciado. Boa exploracao!'))
            except Exception as error:messages.put((False,str(error)))
        threading.Thread(target=worker,daemon=True).start()
    actions=ttk.Frame(frame);actions.pack(fill='x',pady=(4,10))
    for text,create in [('Entrar e jogar',False),('Criar conta e jogar',True)]:
        button=ttk.Button(actions,text=text,command=lambda value=create:submit(value));button.pack(side='left',padx=(0,10));buttons.append(button)
    ttk.Label(frame,textvariable=status,wraplength=500).pack(anchor='w')
    def poll():
        try:
            success,message=messages.get_nowait();status.set(message)
            for button in buttons:button.configure(state='normal')
            if not success:messagebox.showerror('Nao foi possivel entrar',message)
        except queue.Empty:pass
        app.after(100,poll)
    for candidate in (ROOT/'servidor.json',ROOT/'Saved/Network/server-invite.json'):
        if candidate.exists():load_profile(candidate);break
    poll();app.mainloop()

if __name__=='__main__':main()
