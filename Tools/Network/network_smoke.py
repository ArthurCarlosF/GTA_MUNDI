"""Launch an isolated Unreal server and two real encrypted loopback clients."""
import argparse,asyncio,hashlib,json,os,secrets,socket,subprocess,sys,time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
runtime=ROOT/'Dependencies/python'
if runtime.is_dir():
    sys.path.insert(0,str(runtime))

from account_service import AccountStore,create_app,ensure_certificate
from client_launcher import request_json,session_key_file,game_url
from aiohttp import web

sys.path.insert(0,str(ROOT/'Tools'))
from disk_guard import check

async def wait_for(predicate,seconds,description):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        value=predicate()
        if value:return value
        await asyncio.sleep(1)
    raise RuntimeError('Timed out: '+description)

def latest_report(path):
    try:
        value=json.loads(path.read_text(encoding='utf-8-sig'))
        return next((entry for entry in value['tests'] if entry['fullTestPath']=='GTA_MUNDI.NetworkSmoke' and entry['state'] in ('Success','Fail')),None)
    except (OSError,ValueError,KeyError):return None

async def run(engine,packaged):
    check(1024**3);run_dir=ROOT/'Saved/NetworkTests'/time.strftime('%Y%m%d-%H%M%S');run_dir.mkdir(parents=True,exist_ok=False)
    temporary=ROOT/'Dependencies/Temp';temporary.mkdir(parents=True,exist_ok=True);os.environ['TEMP']=os.environ['TMP']=str(temporary)
    import tempfile;tempfile.tempdir=str(temporary)
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.bind(('127.0.0.1',0));game_port=sock.getsockname()[1]
    store=AccountStore(run_dir/'Accounts',run_dir/'Tickets',lifetime=600);ssl_context,pin=ensure_certificate(run_dir/'TLS')
    game_root=ROOT/'Build/Windows/GTA_MUNDI' if packaged else ROOT
    digest=hashlib.sha256((game_root/'Data/generated/world.json').read_bytes()).hexdigest()
    runner=web.AppRunner(create_app(store,game_port,True,digest),access_log=None);await runner.setup()
    site=web.TCPSite(runner,'127.0.0.1',0,ssl_context=ssl_context);await site.start();auth_port=site._server.sockets[0].getsockname()[1]
    processes={};files=[];keys=[]
    if packaged:prefix=[str(game_root/'Binaries/Win64/GTA_MUNDI.exe')]
    else:prefix=[str(engine/'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'),str(ROOT/'GTA_MUNDI.uproject')]
    if not Path(prefix[0]).is_file():raise FileNotFoundError(prefix[0])
    env=dict(os.environ);env['UE-LocalDataCachePath']=str(ROOT/'DerivedDataCache');env['UE-ZenDataPath']=str(ROOT/'DerivedDataCache/Zen');env['UE-ZenSubprocessDataPath']=env['UE-ZenDataPath']
    common=['-nullrhi','-nosound','-unattended','-nosplash','-stdout','-FullStdOutLogOutput',f'-ZenDataPath={env["UE-ZenDataPath"]}',
            '-ExecCmds=t.IdleWhenNotForeground 0,Slate.bAllowThrottling 0,t.MaxFPS 45,Automation RunTests GTA_MUNDI.NetworkSmoke','-TestExit=Automation Test Queue Empty']
    def launch(role,url,extra):
        report=run_dir/role;report.mkdir();log=run_dir/f'{role}.log';stream=log.open('wb');files.append(stream)
        command=[*prefix,url,*extra,*common,f'-UserDir={run_dir/(role+"-user")}',
                 f'-AbsLog={run_dir/(role+".unreal.log")}',f'-ReportExportPath={report}']
        process=subprocess.Popen(command,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,env=env,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));processes[role]=process
        print(f'{role} started (PID {process.pid})',flush=True)
    try:
        launch('server','/Game/Maps/Bootstrap?listen',['-game','-HeadlessHost','-multihome=127.0.0.1',f'-port={game_port}',f'-AuthTicketDir={store.tickets}'])
        def ready():
            if processes['server'].poll() is not None:raise RuntimeError('Unreal server exited before listening; inspect server.log')
            log=(run_dir/'server.log').read_text(encoding='utf-8',errors='replace')
            if 'CreateNamedNetDriver failed to create driver' in log:
                raise RuntimeError('Unreal could not initialize the game network driver; inspect server.log')
            return f'IpNetDriver listening on port {game_port}' in log
        await wait_for(ready,900,'Unreal server listen')
        for role in ('qa_alpha','qa_beta'):
            credentials={'name':role,'password':secrets.token_urlsafe(28)}
            ticket=await asyncio.to_thread(request_json,'127.0.0.1',auth_port,pin,'/register',credentials)
            key_file=session_key_file(ticket['ticket'],ticket['session_key']);keys.append(key_file)
            launch(role,game_url('127.0.0.1',game_port,ticket['ticket'],ticket['proof']),['-game',f'-SessionKeyFile={key_file}'])
        first_failure=None
        def reports_ready():
            nonlocal first_failure
            results={role:latest_report(run_dir/role/'index.json') for role in processes}
            for role,process in processes.items():
                if process.poll() is not None and not results[role]:raise RuntimeError(f'{role} exited without a fresh automation result; inspect {role}.log')
            if any(result and result['state']!='Success' for result in results.values()):
                if first_failure is None:
                    first_failure=time.monotonic()
                if all(results.values()) or time.monotonic()-first_failure>30:
                    states=', '.join(f'{role}: {result["state"] if result else "pending"}' for role,result in results.items())
                    raise RuntimeError(f'Network automation failed ({states}); see {run_dir}')
            return results if all(results.values()) else None
        results=await wait_for(reports_ready,1200,'server and both client reports')
        summary={'server_and_clients':{role:entry['state'] for role,entry in results.items()},
                 'build':'Windows distribution' if packaged else 'Unreal editor executable',
                 'scope':'Actual encrypted Unreal UDP on loopback; no public Internet reachability claim',
                 'test_directory':str(run_dir)}
        report_name='network_validation_packaged.json' if packaged else 'network_validation.json'
        (ROOT/'Artifacts'/report_name).write_text(json.dumps(summary,indent=2),encoding='utf-8')
        print(json.dumps(summary,indent=2),flush=True)
    finally:
        for process in processes.values():
            if process.poll() is None:process.terminate()
        for process in processes.values():
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:process.kill()
        for stream in files:stream.close()
        for path in keys:path.unlink(missing_ok=True)
        await runner.cleanup()

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--engine',type=Path,default=Path('D:/UE_5.5'));parser.add_argument('--packaged',action='store_true');args=parser.parse_args();asyncio.run(run(args.engine,args.packaged))
