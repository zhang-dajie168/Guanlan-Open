"""单机工作台，同一个任务队列处理手动和定时请求。"""
import re,argparse,threading,webbrowser,subprocess,sys,json,os,time,datetime as dt
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit
from pathlib import Path
from market import ROOT,now,write_json,CACHE
from daily import PLAN,read,OUT,POOL,BASE,CAL,trading,closes
WEB=ROOT/'web'
STATE=OUT/'tasks.json'
lock=threading.RLock()
state={'busy':False,'message':''}
book=read(STATE,{'enabled':False,'runs':{},'recent':[]})
actions={'calendar':'更新日历','pool':'更新股票池','industry':'行业排名','review':'每日复盘','scan':'手动扫描'}
def days():
    return read(CAL,{}).get('days',[])
def kind(slot):
    return {'08:30':'pool','16:00':'industry','16:30':'review'}.get(slot,'scan')
def active_pool():
    return args.pool or (POOL if POOL.is_file() else BASE)
def record(key,status,msg):
    with lock:
        if status!='运行中':
            book['recent']=[v for v in book['recent'] if v['status']!='运行中']
        book['runs'][key]=status
        book['recent']=([dict(time=now(),name=state['name'],status=status,message=msg)]+book['recent'])[:40]
        write_json(STATE,book)
def due(stamp,dates,runs):
    day,clock=stamp[:10],stamp[11:16]
    if trading(day,dates)!=True:return []
    minute=lambda t:int(t[:2])*60+int(t[3:5])
    result=[]
    for slot in PLAN:
        elapsed=minute(clock)-minute(slot)
        if elapsed<0 or day+' '+slot in runs:continue
        if kind(slot)=='scan' and slot!='15:15' and elapsed>=15:continue
        result.append(slot)
    return result
def line(text):
    state['message']=state['name']+' · '+text[:140]
def run_once(action,slot,day):
    env=dict(os.environ,PYTHONIOENCODING='utf8',PYTHONUTF8='1')
    if action=='scan':
        if not args.pool and not active_pool().exists():
            line('首次获取股票池')
            run_once('pool',None,day)
        cmd=['scan.py','--pool',str(active_pool())]
        if slot:
            env['GUANLAN_DAY']=day
            env['GUANLAN_MIN']={'09:35':'09:30','10:00':'09:50','11:30':'11:25','14:30':'14:20','15:15':'15:00'}[slot]
    else:cmd=['daily.py',action]
    last=''
    with (OUT/'scan.log').open('a',encoding='utf8') as log:
        print(now(),state['name'],file=log,flush=True)
        with subprocess.Popen([sys.executable,'-u',*cmd],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                              cwd=ROOT,env=env,encoding='utf8',errors='replace') as proc:
            timer=threading.Timer({'calendar':60,'pool':180,'industry':2400,'review':180}.get(action,3600),proc.kill)
            timer.daemon=True
            timer.start()
            try:
                for msg in proc.stdout:
                    log.write(msg);log.flush()
                    if msg.strip():last=msg.strip()[:140]
                    if msg.startswith(('已获取报价','请求历史范围','有效历史缓存','日线完成','正在核对','行业日线')):line(last)
                if proc.wait():raise RuntimeError(last or '任务超时或中断')
            finally:timer.cancel()
    if action=='scan':
        info=read(OUT/'latest.json',{})['summary']
        msg=f"有效报价 {info['valid']} · 入选 {info['counts'].get('入选',0)} · 待核验 {info['counts'].get('待核验',0)}"
        if slot=='15:15' and day not in closes():raise RuntimeError('收盘报价或日线未齐，暂不纳入复盘')
        return msg
    return last
def worker(action,key,slot,day):
    try:
        for attempt in range(2):
            try:
                msg=run_once(action,slot,day)
                record(key,'完成',msg)
                line(msg)
                return
            except Exception as exc:
                if attempt or action=='review' or now()[:10]!=day:raise
                line('请求失败，15 秒后重试')
                time.sleep(15)
    except Exception as exc:
        record(key,'失败',str(exc)[:160])
        line('未完成，请查看任务记录及 results/scan.log')
    finally:
        with lock:state['busy']=False
def launch(action,slot=None):
    with lock:
        if state['busy'] or (slot and not book['enabled']):return False
        stamp=now()
        day=stamp[:10]
        key=day+' '+slot if slot else stamp+' '+action
        if slot and key in book['runs']:return False
        name=PLAN[slot] if slot else actions[action]
        state.update(busy=True,name=name,message=name+' · 正在执行')
        record(key,'运行中','正在执行')
        threading.Thread(target=worker,args=(action,key,slot,day),daemon=True).start()
        return True
def tick():
    if not book['enabled'] or state['busy']:return
    stamp=now()
    day=stamp[:10]
    calendar=read(CAL,{})
    if calendar.get('updated')!=day and (not calendar or stamp[11:16]>='08:00'):
        if not any(k.startswith(stamp[:13]) and k.endswith('calendar') for k in book['runs']):
            launch('calendar');return
    for slot in due(stamp,calendar.get('days',[]),book['runs']):
        if slot=='15:15' and day in closes():
            book['runs'][day+' '+slot]='已有收盘报告'
        elif slot=='08:30' and args.pool:
            book['runs'][day+' '+slot]='指定名单'
        else:
            launch(kind(slot),slot);return
        write_json(STATE,book)
def loop():
    while True:
        try:
            with lock:tick()
        except Exception as exc:state['message']='调度检查异常：'+str(exc)[:80]
        time.sleep(12)
def snapshot():
    with lock:
        day=now()[:10]
        dates=days()
        known=trading(day,dates)
        schedule=[dict(time=t,name=name,status=book['runs'].get(day+' '+t,
                 '休市' if known is False else '日历待确认' if known is None else
                 '暂停' if not book['enabled'] else '待执行' if t>now()[11:16] else
                 '等待' if t in due(now(),dates,book['runs']) else '已错过')) for t,name in PLAN.items()]
        return dict(**state,enabled=book['enabled'],recent=book['recent'][:12],plan=schedule,day=day,
            calendar='交易日' if known else '休市' if known is False else '日历待确认，暂停自动扫描',
            through=dates[-1] if dates else None,pool='指定名单' if args.pool else '自动更新' if POOL.exists() else '本地名单' if BASE.exists() else '待更新，请先更新股票池',
            review=read(OUT/'review.json',None),industry=read(OUT/'industry.json',None),
            version=(OUT/'latest.json').stat().st_mtime_ns//1000000 if (OUT/'latest.json').exists() else 0)
def fetch_chart(code,stamp):
    from market import cached_daily,load_daily,valid
    from scan import settings,volume_lots
    q=read(CACHE/'quotes.json',{}).get(code)
    day=stamp[:10]
    if not q or q['t']!=stamp or not valid(q,day):
        return {'error':'报价已更新或不可用，请刷新列表再查看。'}
    if not q['low']<=q['op']<=q['high']:
        return {'error':'开盘价格异常，无法绘制日线。'}
    lots=volume_lots(q)
    source=settings()['source']
    path=CACHE/source/day/(code+'.json')
    bars=cached_daily(path,day)
    if not bars:
        load_daily([code],day,1,source,interactive=True)
        bars=cached_daily(path,day)
    if not bars:return {'error':'未取到有效日线，请检查网络或稍后重试。'}
    return {'bars':bars[-249:]+[[day,q['op'],q['p'],q['high'],q['low'],lots]]}

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,code,body=b'',mime='text/plain'):
        self.send_response(code)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.end_headers()
        self.wfile.write(body)
    def local(self):
        return self.headers.get('Host')==address
    def do_GET(self):
        if not self.local():return self.reply(403)
        path=urlsplit(self.path).path
        if path=='/status':return self.reply(200,json.dumps(snapshot(),ensure_ascii=False).encode(),'application/json')
        if path in ('/changes.csv','/returns.csv'):
            d=read(OUT/'review.json',{}).get('date','')
            f=OUT/'复盘'/d/('名单变化.csv' if path=='/changes.csv' else '历史表现.csv')
            return self.reply(200,f.read_bytes(),'text/csv') if f.is_file() else self.reply(404)
        if path=='/latest':
            f=OUT/'latest.json'
            return self.reply(200,f.read_bytes(),'application/json') if f.exists() else self.reply(404)
        if path in ('/','/index.html'):
            html=(WEB/'index.html').read_text(encoding='utf8')
            html=html.replace('<div id="view"',(ROOT/'automation.html').read_text(encoding='utf8')+'<div id="view"')
            html=html[:html.index('async function status()')]+'initAuto();</script></html>'
            return self.reply(200,html.encode(),'text/html')
        if path[1:] not in {f.name for f in WEB.iterdir() if f.is_file()}:return self.reply(404)
        f=WEB/path[1:]
        self.reply(200,f.read_bytes(),{'.html':'text/html','.js':'text/javascript','.css':'text/css'}.get(f.suffix,'text/plain'))
    def do_POST(self):
        if not self.local() or self.headers.get('X-Scan')!='1' or self.headers.get('Origin')!=url:return self.reply(403)
        if self.path.startswith('/chart/'):
            m=re.fullmatch(r'/chart/([036][0-9]{5})/([0-9]{4}-[0-9]{2}-[0-9]{2})T([0-9]{2}:[0-9]{2}:[0-9]{2})',self.path)
            if not m:return self.reply(400)
            with lock:
                if state['busy']:return self.reply(409)
                state.update(busy=True,name='个股日线',message='正在补充 '+m[1]+' 的历史日线')
            try:
                payload=fetch_chart(m[1],m[2]+' '+m[3])
            except Exception:
                payload={'error':'日线或成交量暂不可用，请稍后重试。'}
            finally:
                with lock:state.update(busy=False,message='')
            return self.reply(200,json.dumps(payload,ensure_ascii=False).encode(),'application/json')
        cmd=self.path[1:]
        with lock:
            if cmd in ('pause','resume'):
                book['enabled']=cmd=='resume'
                write_json(STATE,book)
                return self.reply(200)
            if cmd not in actions:return self.reply(404)
            if cmd=='pool' and args.pool:return self.reply(409)
            return self.reply(202 if launch(cmd) else 409)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--pool',type=Path)
    parser.add_argument('--no-browser',action='store_true')
    args=parser.parse_args()
    if args.pool:args.pool=args.pool.resolve()
    address='127.0.0.1:'+str(args.port)
    url='http://'+address
    server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    book['recent']=[v for v in book['recent'] if v['status']!='运行中']
    for key,v in list(book['runs'].items()):
        if key[:10]<now()[:10]:del book['runs'][key]
        elif v=='运行中':del book['runs'][key]
    threading.Thread(target=loop,daemon=True).start()
    print('本地工作台',url,flush=True)
    if not args.no_browser:webbrowser.open(url)
    try:server.serve_forever()
    except KeyboardInterrupt:server.server_close()
