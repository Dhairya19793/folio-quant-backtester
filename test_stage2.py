import math
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
import pandas as pd
from market_data import download_prices
from charts import drawdowns, save_chart
from backtest import backtest

class StageTwoTests(unittest.TestCase):
    @patch('yfinance.Ticker')
    def test_download_uses_adjusted_close(self, ticker):
        ticker.return_value.history.return_value = pd.DataFrame({'Close': [100., 110.], 'Adj Close': [90., 99.]}, index=pd.to_datetime(['2023-01-03', '2023-01-04']))
        self.assertEqual(download_prices('aapl', '2023-01-01', '2023-02-01'), [(date(2023, 1, 3), 90.), (date(2023, 1, 4), 99.)])
        self.assertFalse(ticker.return_value.history.call_args.kwargs['auto_adjust'])
        self.assertEqual(ticker.return_value.history.call_args.kwargs['end'], '2023-02-01')

    @patch('yfinance.Ticker')
    def test_missing_data_is_rejected(self, ticker):
        ticker.return_value.history.return_value = pd.DataFrame()
        with self.assertRaisesRegex(ValueError, 'No adjusted historical prices'):
            download_prices('NOPE', '2023-01-01')
        ticker.return_value.history.return_value = pd.DataFrame({'Adj Close': [math.nan]}, index=pd.to_datetime(['2023-01-03']))
        with self.assertRaisesRegex(ValueError, 'invalid adjusted close'):
            download_prices('AAPL', '2023-01-01')

    def test_chart_and_drawdown(self):
        self.assertEqual(drawdowns([100, 120, 90]), [0., 0., -25.])
        rows = backtest([(date(2023, 1, d), 100. + d) for d in range(1, 7)], 1, 2)
        with tempfile.TemporaryDirectory() as folder:
            image = Path(folder) / 'chart.png'
            save_chart(rows, image, 'test', 1, 2)
            self.assertTrue(image.read_bytes().startswith(b'\x89PNG\r\n\x1a\n'))

if __name__ == '__main__':
    unittest.main()
