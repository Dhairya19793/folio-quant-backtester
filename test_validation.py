import unittest
from datetime import date, timedelta
from backtest import backtest
from validation import validate, parse_windows


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.prices = [(date(2020, 1, 1) + timedelta(days=i), 100 + i + 8 * (i % 5)) for i in range(80)]

    def test_holdout_cannot_change_selection_or_training(self):
        first, grid, _ = validate(self.prices, [2, 3], [5, 8], .6)
        split = int(len(self.prices) * .6)
        altered = self.prices[:split] + [(day, price * 5) for day, price in self.prices[split:]]
        second, altered_grid, _ = validate(altered, [2, 3], [5, 8], .6)
        self.assertEqual(grid, altered_grid)
        self.assertEqual((first['selected_short'], first['selected_long']), (second['selected_short'], second['selected_long']))
        self.assertNotEqual(first['test']['strategy_return_pct'], second['test']['strategy_return_pct'])
        self.assertLess(first['train_end'], first['test_start'])

    def test_common_warmup_and_fresh_test_account(self):
        result, grid, test = validate(self.prices, [2, 3], [5, 8], .6, 10000, 100)
        self.assertEqual(result['warmup_observations'], 8)
        self.assertEqual(len(grid), 4)
        self.assertEqual(result['test_start'], test[0]['date'])
        self.assertEqual(test[0]['action'], 'BUY')
        self.assertAlmostEqual(test[0]['equity'], 10000 / 1.01)
        self.assertAlmostEqual(test[0]['buy_and_hold'], 10000 / 1.01)
        self.assertEqual(result['training_observations'], 40)
        self.assertEqual(result['test_observations'], 32)

    def test_timing_is_not_using_current_close(self):
        before = backtest(self.prices, 2, 5, trade_start=20)
        changed = self.prices[:20] + [(self.prices[20][0], 9999)] + self.prices[21:]
        after = backtest(changed, 2, 5, trade_start=20)
        self.assertEqual(before[20]['action'], after[20]['action'])
        self.assertEqual(before[20]['short_average'], after[20]['short_average'])
        self.assertEqual(before[20]['long_average'], after[20]['long_average'])

    def test_invalid_validation_parameters(self):
        with self.assertRaises(ValueError): validate(self.prices, [20], [10])
        with self.assertRaises(ValueError): validate(self.prices, [2], [50], .5)
        with self.assertRaises(ValueError): validate(self.prices, [2], [5], 1)
        with self.assertRaises(ValueError): parse_windows('0,2')

if __name__ == '__main__':
    unittest.main()
