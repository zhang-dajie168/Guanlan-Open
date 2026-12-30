import unittest, tempfile
from pathlib import Path
from unittest.mock import patch
import level2
from market import write_json

class Subindustry(unittest.TestCase):
    def setUp(self):
        mocked=patch.object(level2,'local_codes',return_value={'4802':('银行','国有大型银行Ⅱ'),'4803':('银行','股份制银行Ⅱ'),'4804':('银行','城商行Ⅱ')})
        mocked.start()
        self.addCleanup(mocked.stop)
        self.pool={'000001':{'class':'银行'},'000002':{'class':'房地产'}}
        self.history={'items':{'000001':[['2020-02-01','4802'],['2023-01-01','4803']],
                               '000002':[['2021-01-01','4802']]}}
    def test_dates_and_conflict(self):
        self.assertEqual(level2.match(self.history,self.pool,'2019-01-01'),{})
        self.assertEqual(level2.match(self.history,self.pool,'2022-05-01'),{'000001':'国有大型银行Ⅱ'})
        self.assertEqual(level2.match(self.history,self.pool,'2023-01-01'),{'000001':'股份制银行Ⅱ'})
    def test_fallback_and_manual(self):
        with tempfile.TemporaryDirectory() as d,patch.object(level2,'FILE',Path(d)/'history'),patch.object(level2,'MANUAL',Path(d)/'manual'),patch.object(level2,'fetch',side_effect=TimeoutError):
            write_json(level2.FILE,self.history)
            result,info=level2.classify(self.pool,'2024-01-01',True)
            self.assertEqual(result,{'000001':'股份制银行Ⅱ'})
            self.assertIn('失败',info['status'])
            level2.MANUAL.write_text('代码,一级行业,二级行业\n000001,银行,城商行Ⅱ\n000002,房地产,城商行Ⅱ',encoding='utf8')
            self.assertEqual(level2.classify(self.pool,'2024-01-01')[0],{'000001':'城商行Ⅱ'})
