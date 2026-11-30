import unittest
from datetime import date, timedelta
from execution import execute, check_costs
from backtest import backtest
from validation import validate
from walk_forward import walk_forward

class ExecutionTests(unittest.TestCase):
    def test_buy_and_sell_costs_at_known_prices(self):
        buy = execute('BUY', 1000, 0, 100, fee_bps=100, spread_bps=200, slippage_bps=100)
        self.assertAlmostEqual(buy['fill_price'], 102)
        self.assertAlmostEqual(buy['shares'], 1000 / (102 * 1.01))
        self.assertAlmostEqual(buy['spread_cost'], buy['shares'])
        self.assertAlmostEqual(buy['slippage_cost'], buy['shares'])
        self.assertAlmostEqual(buy['fee'], buy['shares'] * 102 * .01)
        sell = execute('SELL', 0, buy['shares'], 100, 100, 200, 100)
        self.assertAlmostEqual(sell['fill_price'], 98)
        self.assertAlmostEqual(sell['cash'], buy['shares'] * 98 * .99)
        self.assertEqual(sell['shares'], 0)
        self.assertAlmostEqual(1000-sell['cash'], buy['fee']+sell['fee']+buy['spread_cost']+sell['spread_cost']+buy['slippage_cost']+sell['slippage_cost'])

    def test_invalid_costs(self):
        for fee, spread, slip in [(-1,0,0),(0,-1,0),(0,0,float('nan')),(10000,0,0),(0,10000,5000)]:
            with self.assertRaises(ValueError): check_costs(fee, spread, slip)

    def test_all_engines_charge_and_report_benchmark(self):
        prices = [(date(2020,1,1)+timedelta(days=i),100.+i) for i in range(50)]
        rows = backtest(prices, 1, 3, 1000, 10, spread_bps=20, slippage_bps=5)
        self.assertGreater(rows[3]['fill_price'], rows[3]['close'])
        self.assertGreater(rows[3]['benchmark_spread_cost'], 0)
        self.assertAlmostEqual(rows[-1]['equity'], rows[-1]['buy_and_hold'])
        result, grid, test_rows = validate(prices, [1], [3], .6, 1000, 10, 20, 5)
        self.assertEqual(result['spread_bps'], 20)
        self.assertGreater(result['training']['spread_cost'], 0)
        self.assertGreater(result['test']['benchmark_slippage_cost'], 0)
        summary, folds, grid, test_rows = walk_forward(prices, [1], [3], 10, 5, 1000, 10, 20, 5)
        self.assertGreater(grid[0]['spread_cost'], 0)
        self.assertGreater(summary['aggregate']['benchmark_fee'], 0)
        self.assertAlmostEqual(summary['aggregate']['strategy_return_pct'], summary['aggregate']['benchmark_return_pct'])
        self.assertEqual(sum(r['benchmark_fee'] > 0 for r in test_rows), 1)
        self.assertEqual(sum(r['action'] == 'BUY' for r in test_rows), 1)

if __name__ == '__main__':
    unittest.main()
