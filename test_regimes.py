import math
import unittest
from datetime import date, timedelta
from regimes import analyze_regimes
from walk_forward import walk_forward

class RegimeTests(unittest.TestCase):
    def setUp(self):
        self.prices = [(date(2020, 1, 1) + timedelta(days=i), p) for i, p in enumerate([100,101,102,103,104,105,110,100,111,99,113,98,115,97,116,96,117,95,118,94,120,93,121,92,122,91,123,90,124,89])]
        _, _, _, self.rows = walk_forward(self.prices, [1], [3], 5, 4, 1000, 10, 20, 5)

    def test_no_current_or_future_prices_in_classification(self):
        daily, _ = analyze_regimes(self.prices, self.rows, 1000, 3, 3, .25)
        index = next(i for i, (d, _) in enumerate(self.prices) if d.isoformat() == daily[0]['date'])
        changed = self.prices[:index] + [(d, p*3) for d,p in self.prices[index:]]
        changed_daily, _ = analyze_regimes(changed, self.rows, 1000, 3, 3, .25)
        for key in ('trailing_return', 'annualized_volatility', 'trend', 'volatility_regime'):
            self.assertEqual(daily[0][key], changed_daily[0][key])
        expected = self.prices[index-1][1] / self.prices[index-4][1] - 1
        self.assertAlmostEqual(daily[0]['trailing_return'], expected)

    def test_contributions_reconcile_and_initial_fee_counted(self):
        daily, groups = analyze_regimes(self.prices, self.rows, 1000, 3, 3, .25)
        self.assertAlmostEqual(daily[0]['strategy_daily_return'], self.rows[0]['equity']/1000 - 1)
        for dimension in ('trend','volatility'):
            group = [g for g in groups if g['dimension'] == dimension]
            self.assertEqual(sum(g['days'] for g in group), len(self.rows))
            log_total = sum(g['strategy_log_contribution_pct'] for g in group) / 100
            self.assertAlmostEqual(math.expm1(log_total), self.rows[-1]['equity']/1000 - 1)
            benchmark_log = sum(g['benchmark_log_contribution_pct'] for g in group) / 100
            self.assertAlmostEqual(math.expm1(benchmark_log), self.rows[-1]['buy_and_hold']/1000 - 1)

    def test_insufficient_history_and_input_errors(self):
        daily, groups = analyze_regimes(self.prices, self.rows, 1000, 100, 100, .25)
        self.assertTrue(all(r['trend'] == 'unknown' and r['volatility_regime'] == 'unknown' for r in daily))
        self.assertEqual(len(groups), 2)
        with self.assertRaises(ValueError): analyze_regimes(self.prices, self.rows, 1000, 0, 3, .25)
        with self.assertRaises(ValueError): analyze_regimes(self.prices, self.rows, 1000, 3, 1, .25)
        with self.assertRaises(ValueError): analyze_regimes(self.prices, self.rows[::2], 1000, 3, 3, .25)

if __name__ == '__main__':
    unittest.main()
