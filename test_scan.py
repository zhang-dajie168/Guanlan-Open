import unittest,json,datetime as dt
from market import ROOT,universe,reason,decode_quotes
from scan import settings,evaluate,volume_lots
class Check(unittest.TestCase):
    def test_input(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.csv'
            p.write_text('code,name,class,is_st\n000001,甲,示例,False\n600036,乙,示例,False\n',encoding='utf8')
            stocks=universe(p)
        self.assertIn('000001',stocks)
        self.assertIn('600036',stocks)
        self.assertEqual(decode_quotes('bad',stocks),{})
    def test_rules(self):
        cfg=settings()
        q=dict(t='2026-12-30 13:00:00',p=11,op=10.9,high=11.1,low=10.8,amt=66000000,ch=1,v=60000,st=False)
        self.assertEqual(reason(q,'2026-12-30',cfg),'')
        self.assertNotEqual(reason(q,'2026-12-29',cfg),'')
        self.assertEqual(reason(dict(q,st=True),'2026-12-30',cfg),'ST剔除')
        h=[[str(dt.date(2026,9,1)+dt.timedelta(days=i)),10,10+i/100,11,9,30000] for i in range(85)]
        self.assertEqual(volume_lots(dict(q,v=6000000)),60000)
        row={}
        evaluate(row,q,h,cfg)
        self.assertEqual(row['五日量比'],2)
        self.assertEqual(row['技术分'],sum(row[k] for k in ['趋势分','动能分','成交量分','风险分']))
        with self.assertRaises(ValueError):evaluate({},q,h[:5],cfg)
        self.assertIn('五日量比不足',evaluate({},dict(q,v=12000,amt=13200000),h,cfg))
if __name__=='__main__':unittest.main()
