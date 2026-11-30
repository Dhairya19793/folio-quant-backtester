import unittest
from datetime import date, timedelta
from walk_forward import walk_forward

class WalkForwardTests(unittest.TestCase):
    def setUp(self):
        self.prices = [(date(2020, 1, 1) + timedelta(days=i), 100. + i * .25 + (i % 7) * 2) for i in range(80)]

    def test_no_future_leakage_and_consecutive_folds(self):
        summary, folds, grid, rows = walk_forward(self.prices, [2, 3], [5, 8], 20, 10)
        self.assertEqual(len(rows), 52)
        self.assertEqual(len({r['date'] for r in rows}), len(rows))
        self.assertTrue(all(f['train_end'] < f['test_start'] for f in folds))
        self.assertEqual(folds[-1]['test_observations'], 2)
        self.assertTrue(folds[-1]['partial_test'])
        start = summary['warmup_observations'] + 20
        modified = self.prices[:start] + [(d, p * 3) for d, p in self.prices[start:]]
        _, new_folds, new_grid, _ = walk_forward(modified, [2, 3], [5, 8], 20, 10)
        self.assertEqual(grid[:4], new_grid[:4])
        self.assertEqual((folds[0]['selected_short'], folds[0]['selected_long']), (new_folds[0]['selected_short'], new_folds[0]['selected_long']))

    def test_continuous_account_and_benchmark_fees(self):
        prices = [(date(2020, 1, 1) + timedelta(days=i), 100. + i) for i in range(35)]
        summary, folds, _, rows = walk_forward(prices, [1], [3], 5, 4, 1000, 100)
        self.assertEqual(rows[0]['action'], 'BUY')
        self.assertEqual(sum(r['action'] != 'HOLD' for r in rows), 1)
        self.assertTrue(all(r['action'] == 'HOLD' for r in rows[1:]))
        self.assertAlmostEqual(rows[-1]['equity'], (1000 / 1.01) * prices[-1][1] / prices[8][1])
        self.assertAlmostEqual(rows[-1]['buy_and_hold'], rows[-1]['equity'])
        self.assertAlmostEqual(summary['aggregate']['fees'], 1000 / 1.01 * .01)
        self.assertAlmostEqual(folds[1]['strategy_return_pct'], (rows[7]['equity'] / rows[3]['equity'] - 1) * 100)

    def test_parameter_change_rebalances_only_when_signal_changes(self):
        prices = [(date(2020, 1, 1) + timedelta(days=i), p) for i, p in enumerate([100, 100, 100, 100, 100, 101, 102, 103, 102, 100, 98, 96, 95, 96, 98, 100, 102, 104, 106, 108, 106, 104, 102, 100, 98])]
        _, folds, _, rows = walk_forward(prices, [1, 2], [3, 5], 6, 3, 1000, 100)
        for before, after in zip(rows, rows[1:]):
            if after['fold'] != before['fold']:
                if after['action'] == 'HOLD':
                    self.assertAlmostEqual(after['shares'], before['shares'])
                    self.assertAlmostEqual(after['cash'], before['cash'])
                    self.assertEqual(after['trade_cost'], 0)
                else:
                    self.assertGreater(after['trade_cost'], 0)
        self.assertGreater(len(folds), 1)

    def test_invalid_sizes_and_data(self):
        for train, test in [(0, 2), (10, 0), (80, 2)]:
            with self.assertRaises(ValueError):
                walk_forward(self.prices, [2], [5], train, test)
        with self.assertRaises(ValueError):
            walk_forward(self.prices, [6], [5], 10, 2)
        with self.assertRaises(ValueError):
            walk_forward(self.prices[::-1], [2], [5], 10, 2)

if __name__ == '__main__':
    unittest.main()
