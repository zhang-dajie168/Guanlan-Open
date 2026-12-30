import unittest,tempfile,datetime as dt,csv
from unittest.mock import patch
from pathlib import Path
import daily,server,market

class Automation(unittest.TestCase):
    def test_plan(self):
        d='2026-12-30'
        days=['2026-01-05',d,'2026-12-31']
        self.assertFalse(server.due('2026-10-01 10:01',days,{}))
        self.assertFalse(server.due('2027-01-04 10:01',days,{}))
        self.assertFalse(server.due(d+' 08:00',days,{}))
        self.assertEqual(server.due(d+' 10:01',days,{d+' 08:30':'完成'}),['10:00'])
        self.assertEqual(server.due(d+' 16:30',days,{d+' 08:30':'完成'}),['15:15','16:00','16:30'])
        self.assertFalse(server.due(d+' 16:30',[],{}))
    def test_cache(self):
        h=[[str(i),10,10,10,10,100] for i in range(1,6)]
        self.assertEqual(market.join_daily(h[:4],h[2:]),h)
        self.assertIsNone(market.join_daily(h[:4],h[3:]))
        self.assertIsNone(market.join_daily(h[:4],[h[2],['4',9,9,9,9,100],h[4]]))
    def test_duplicate(self):
        with patch.dict(server.state,busy=True):
            self.assertFalse(server.launch('scan'))
    def test_review(self):
        with tempfile.TemporaryDirectory() as t,patch.object(daily,'OUT',Path(t)),patch.object(daily,'CAL',Path(t)/'cal'):
            dates=[str(dt.date(2026,1,5)+dt.timedelta(days=i)) for i in range(15) if (i%7)<5]
            market.write_json(daily.CAL,dict(days=dates))
            for i,d in enumerate(dates):
                folder=Path(t)/(d.replace('-','')+'_153000')
                folder.mkdir()
                market.write_json(folder/'summary.json',dict(date=d,total=1,valid=1,first=d+' 15:00:00',last=d+' 15:00:00'))
                (folder/'全市场明细.csv').write_text('代码,名称,行业,结果,最新价\n000001,测试,行业,入选,'+str(100+i),encoding='utf8')
            daily.review(dates[-1])
            r=daily.read(Path(t)/'review.json',{})
            self.assertEqual(r['changes']['连续'],['000001'])
            self.assertEqual([x['mean'] for x in r['stats']],[.92,2.8,4.76,10.0])
            (Path(t)/(dates[-2].replace('-','')+'_153000')/'summary.json').unlink()
            daily.review(dates[-1])
            r=daily.read(Path(t)/'review.json',{})
            self.assertIsNone(r['stats'][0]['mean'])
            self.assertIsNone(r['prior'])
