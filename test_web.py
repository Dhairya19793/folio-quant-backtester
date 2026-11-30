import unittest
from pathlib import Path
from unittest.mock import patch
from web_server import validate_request, run_research, STORE

class WebsiteTests(unittest.TestCase):
    def settings(self):
        return {'ticker':'AAPL','start':'2021-01-04','end':'2025-01-01','short':'30,50,70','long':'150,200,250','train':'504','test':'63','cash':'10000','fee':'10','spread':'10','slippage':'5','demo':True}
    def test_validation_rejects_invalid_inputs(self):
        for overrides in [{'ticker':'../etc'}, {'short':'250','long':'200'}, {'cash':'nan'}, {'fee':'-1'}, {'end':'2020-01-01'}]:
            with self.subTest(overrides=overrides), self.assertRaises(ValueError): validate_request({**self.settings(), **overrides})
    def test_saved_example_generates_report(self):
        result=run_research(self.settings())
        self.assertTrue(result['demo'])
        self.assertEqual(result['ticker'],'EXAMPLE')
        self.assertIn('synthetic', result['summary']['source']['price_basis'])
        self.assertGreater(len(result['chart']), 0)
        self.assertTrue((Path(STORE.name)/result['id']/'research.pdf').read_bytes().startswith(b'%PDF-'))
    @patch('web_server.download_prices', side_effect=ValueError('No data available'))
    def test_live_data_failure_is_reported(self, download):
        with self.assertRaisesRegex(ValueError,'No data available'): run_research({**self.settings(),'demo':False})
        download.assert_called_once()

if __name__=='__main__': unittest.main()
