"""为当前用户安装或移除登录自启。请用已安装依赖的 Python 运行。"""
import argparse,subprocess,sys,os
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def run(*cmd):
    subprocess.run(cmd,check=True)
def unitarg(s):
    return '"'+str(s).replace('\\','\\\\').replace('"','\\"').replace('%','%%').replace('$','$$')+'"'
def install(remove,port):
    name='GuanlanAuto'
    if os.name=='nt':
        if remove:
            run('schtasks','/Delete','/TN',name,'/F')
            return
        python=Path(sys.executable).with_name('pythonw.exe')
        if not python.exists():raise SystemExit('未找到 pythonw.exe')
        action=subprocess.list2cmdline([str(python),str(ROOT/'server.py'),'--port',str(port),'--no-browser'])
        run('schtasks','/Create','/SC','ONLOGON','/TN',name,'/TR',action,'/IT','/RL','LIMITED')
        run('schtasks','/Run','/TN',name)
    elif sys.platform.startswith('linux'):
        name='guanlan-auto.service'
        path=Path.home()/'.config/systemd/user'/name
        def ctl(*args):run('systemctl','--user',*args)
        if path.exists() and not path.read_text().startswith('# GuanlanAuto\n'):raise SystemExit('已有同名服务，请先核对')
        if remove:
            if path.exists():
                ctl('disable','--now',name)
                path.unlink()
                ctl('daemon-reload')
            return
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(f'''# GuanlanAuto
[Unit]
Description=Guanlan local A-share workspace
After=network-online.target

[Service]
Type=simple
WorkingDirectory={ROOT}
ExecStart={unitarg(sys.executable)} {unitarg(ROOT/'server.py')} --no-browser --port {port}
Restart=on-failure
RestartSec=30
Environment=PYTHONUTF8=1
UMask=0077

[Install]
WantedBy=default.target
''',encoding='utf8')
        ctl('daemon-reload')
        ctl('enable','--now',name)
    else:raise SystemExit('仅支持 Windows 和 Ubuntu')
    print('已设置当前用户登录启动。地址 http://127.0.0.1:'+str(port))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--remove',action='store_true')
    p.add_argument('--port',type=int,default=8765)
    a=p.parse_args()
    if not a.remove:
        import pandas,akshare
        import socket
        with socket.socket() as s:
            if s.connect_ex(('127.0.0.1',a.port))==0:raise SystemExit('端口已使用，请先关闭前台工作台。')
    install(a.remove,a.port)
