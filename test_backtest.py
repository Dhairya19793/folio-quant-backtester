import unittest
from datetime import date, timedelta
from backtest import backtest, max_drawdown

class BacktestTests(unittest.TestCase):
    def prices(self, values):
        return [(date(2025, 1, 1) + timedelta(days=i), p) for i, p in enumerate(values)]

    def test_signal_timing_and_costs(self):
        rows = backtest(self.prices([100, 100, 110, 120, 90, 80]), 1, 2, 1000, 100)
        self.assertEqual(rows[2]['action'], 'HOLD')
        self.assertEqual(rows[3]['action'], 'BUY')
        self.assertAlmostEqual(rows[3]['equity'], 1000 / 1.01)
        self.assertEqual(rows[4]['action'], 'HOLD')
        self.assertEqual(rows[5]['action'], 'SELL')
        self.assertAlmostEqual(rows[5]['equity'], (1000 / 1.01) * (80 / 120) * .99)
        self.assertAlmostEqual(rows[2]['buy_and_hold'], 1000 / 1.01)

    def test_flat_prices_and_drawdown(self):
        rows = backtest(self.prices([100]*6), 1, 3)
        self.assertTrue(all(r['action'] == 'HOLD' for r in rows))
        self.assertEqual(rows[-1]['equity'], 10000)
        self.assertAlmostEqual(max_drawdown([100, 120, 90, 110]), .25)

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            backtest(self.prices([1, 2, 3]), 2, 2)
        with self.assertRaises(ValueError):
            backtest(self.prices([1, 2, 3, float('nan')]), 1, 2)

if __name__ == '__main__':
    unittest.main()
