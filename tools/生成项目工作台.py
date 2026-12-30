from pathlib import Path
import json,base64,sys
here=Path(__file__).resolve().parents[1]/'results'/'本地行情'
here.mkdir(parents=True,exist_ok=True)
web=Path(__file__).resolve().parents[1]/'web'
data=Path(sys.argv[1]).expanduser() if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'data'
ind=data/'industry'
if not any(ind.glob("industry_composite_ranking_*.csv")):
    raise SystemExit("未找到行业综合排名，请先按 README.md 生成排名或传入原项目 data 目录。")
rank=sorted(ind.glob('industry_composite_ranking_*.csv'))[-1]
stock=data/'stocks/stock_universe.csv'
if not stock.exists():stock=here.parents[1]/'cache/auto-pool.csv'
inputs=[rank,ind/'industry_mapping_manual.csv',data/'stocks'/'stock_universe.csv',*(ind/'history').glob('*_daily.csv')]
files={('stock_universe.csv' if p==stock else p.name):p.read_text(encoding='utf-8-sig') for p in inputs if p.is_file()}
quotes=(here/'个股快照.json').read_text(encoding='utf8').replace('<',r'\u003c')
payload=json.dumps(files,ensure_ascii=False).replace('<',r'\u003c')
page=(web/'live.html').read_text(encoding='utf8').replace('?v=8','').replace('<link rel="stylesheet" href="style.css">','<style>'+(web/'style.css').read_text(encoding='utf8')+'</style>')
for script in ['project.js','candles.js','stock-feed.js','app.js']:
    code=(web/script).read_text(encoding='utf8').replace('href="同步行情.py" download','href="data:application/octet-stream;base64,'+base64.b64encode((web/'同步行情.py').read_bytes()).decode()+'" download="同步行情.py"')
    code=code.replace('href="refresh.py"','href="data:application/octet-stream;base64,'+base64.b64encode((web/'refresh.py').read_bytes()).decode()+'"')
    page=page.replace('<script src="'+script+'"></script>','<script>'+('window.preloadedQuotes='+quotes+';window.projectInput='+payload+';\n' if script=='project.js' else '')+code+'</script>')
(here/'观澜量化·实时个股.html').write_text(page,encoding='utf8')
print(rank.name,len(files))
