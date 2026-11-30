"""Rolling walk-forward selection with a continuous out-of-sample account."""
import argparse
import csv
import json
import hashlib
import math
from datetime import date
from pathlib import Path
from backtest import backtest, max_drawdown, read_prices
from validation import metrics, parse_windows, save_validation_chart
from execution import check_costs, execute


def walk_forward(prices, short_windows, long_windows, train_size=504, test_size=63, cash=10000., fee_bps=10., spread_bps=0., slippage_bps=0.):
    if not isinstance(train_size, int) or train_size < 1 or not isinstance(test_size, int) or test_size < 1:
        raise ValueError('Training and test sizes must be positive integers')
    pairs = sorted({(s, l) for s in short_windows for l in long_windows if isinstance(s, int) and isinstance(l, int) and 0 < s < l})
    if not pairs:
        raise ValueError('At least one valid short/long window pair is required')
    if not math.isfinite(cash) or cash <= 0:
        raise ValueError('Cash must be finite and positive')
    check_costs(fee_bps, spread_bps, slippage_bps)
    for i, (day, value) in enumerate(prices):
        if not isinstance(day, date) or not math.isfinite(value) or value <= 0 or (i and day <= prices[i-1][0]):
            raise ValueError('Prices must be positive and finite with unique increasing dates')
    warmup = max(long for _, long in pairs)
    first_test = warmup + train_size
    if first_test >= len(prices):
        raise ValueError('Need more observations than longest warm-up plus training size')
    initial, balance, shares = cash, cash, 0.
    benchmark = execute('BUY', initial, 0., prices[first_test][1], fee_bps, spread_bps, slippage_bps)
    benchmark_shares = benchmark['shares']
    all_rows, folds, grid = [], [], []
    for fold_number, start in enumerate(range(first_test, len(prices), test_size), 1):
        end = min(start + test_size, len(prices))
        train_start = start - train_size
        training_prices = prices[train_start-warmup:start]
        candidates = []
        for short, long in pairs:
            candidate_rows = backtest(training_prices, short, long, initial, fee_bps, trade_start=warmup, spread_bps=spread_bps, slippage_bps=slippage_bps)
            score = metrics(candidate_rows[warmup:], initial)
            candidate = {'fold': fold_number, 'short': short, 'long': long, **score}
            candidates.append(candidate)
        winner = min(candidates, key=lambda r: (-r['strategy_return_pct'], r['short'], r['long']))
        grid.extend(candidates)
        short, long = winner['short'], winner['long']
        starting_equity = initial if not all_rows else all_rows[-1]['equity']
        starting_benchmark = initial if not all_rows else all_rows[-1]['buy_and_hold']
        fold_rows = []
        for i in range(start, end):
            day, close = prices[i]
            short_avg = sum(p for _, p in prices[i-short:i]) / short
            long_avg = sum(p for _, p in prices[i-long:i]) / long
            action, cost, fill, quantity, spread_cost, slip_cost = 'HOLD', 0., None, 0., 0., 0.
            if short_avg > long_avg and shares == 0:
                action = 'BUY'
            elif short_avg < long_avg and shares > 0:
                action = 'SELL'
            if action != 'HOLD':
                trade = execute(action, balance, shares, close, fee_bps, spread_bps, slippage_bps)
                balance, shares, cost = trade['cash'], trade['shares'], trade['fee']
                fill, quantity = trade['fill_price'], trade['quantity']
                spread_cost, slip_cost = trade['spread_cost'], trade['slippage_cost']
            row = {'date': day.isoformat(), 'close': close, 'fold': fold_number,
                   'short_window': short, 'long_window': long, 'short_average': short_avg,
                   'long_average': long_avg, 'action': action, 'quantity': quantity, 'fill_price': fill,
                   'trade_cost': cost, 'spread_cost': spread_cost, 'slippage_cost': slip_cost,
                   'benchmark_fee': benchmark['fee'] if i == first_test else 0.,
                   'benchmark_spread_cost': benchmark['spread_cost'] if i == first_test else 0.,
                   'benchmark_slippage_cost': benchmark['slippage_cost'] if i == first_test else 0.,
                   'cash': balance, 'shares': shares, 'equity': balance + shares * close,
                   'buy_and_hold': benchmark_shares * close}
            fold_rows.append(row)
        fold_metrics = {'strategy_return_pct': (fold_rows[-1]['equity'] / starting_equity - 1) * 100,
                        'benchmark_return_pct': (fold_rows[-1]['buy_and_hold'] / starting_benchmark - 1) * 100,
                        'strategy_max_drawdown_pct': max_drawdown([starting_equity] + [r['equity'] for r in fold_rows]) * 100,
                        'trades': sum(r['action'] != 'HOLD' for r in fold_rows),
                        'fees': sum(r['trade_cost'] for r in fold_rows),
                        'spread_cost': sum(r['spread_cost'] for r in fold_rows),
                        'slippage_cost': sum(r['slippage_cost'] for r in fold_rows)}
        folds.append({'fold': fold_number, 'train_start': prices[train_start][0].isoformat(),
                      'train_end': prices[start-1][0].isoformat(), 'test_start': prices[start][0].isoformat(),
                      'test_end': prices[end-1][0].isoformat(), 'test_observations': end-start,
                      'partial_test': end-start < test_size, 'selected_short': short, 'selected_long': long,
                      'training_return_pct': winner['strategy_return_pct'], **fold_metrics})
        all_rows.extend(fold_rows)
    summary = {'method': 'rolling training; highest training total return; ties favor smaller windows',
               'warmup_observations': warmup, 'train_observations_per_fold': train_size,
               'test_observations_per_fold': test_size, 'initial_cash': initial, 'fee_bps': fee_bps,
               'spread_bps': spread_bps, 'slippage_bps': slippage_bps,
               'out_of_sample_start': all_rows[0]['date'], 'out_of_sample_end': all_rows[-1]['date'],
               'fold_count': len(folds), 'aggregate': metrics(all_rows, initial)}
    return summary, folds, grid, all_rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prices', nargs='?', default=str(Path(__file__).with_name('sample_prices.csv')))
    parser.add_argument('--ticker')
    parser.add_argument('--start', default='2020-01-01')
    parser.add_argument('--end', help='Exclusive end date')
    parser.add_argument('--short-windows', default='30,50,70')
    parser.add_argument('--long-windows', default='150,200,250')
    parser.add_argument('--train-size', type=int, default=504, help='Trading observations per rolling training period')
    parser.add_argument('--test-size', type=int, default=63, help='Trading observations per test period')
    parser.add_argument('--cash', type=float, default=10000.)
    parser.add_argument('--fee-bps', type=float, default=10.)
    parser.add_argument('--spread-bps', type=float, default=0.)
    parser.add_argument('--slippage-bps', type=float, default=0.)
    parser.add_argument('--regime-trend-window', type=int, default=126, help='Past observations for trend classification')
    parser.add_argument('--regime-vol-window', type=int, default=21, help='Past daily returns for volatility')
    parser.add_argument('--regime-vol-threshold', type=float, default=.25, help='Annualized volatility threshold (decimal)')
    parser.add_argument('--prefix', default='walk_forward')
    a = parser.parse_args()
    try:
        if a.ticker:
            from market_data import download_prices
            start, end = date.fromisoformat(a.start), date.fromisoformat(a.end) if a.end else None
            if end and end <= start:
                raise ValueError('End date must be after start date')
            prices = download_prices(a.ticker, start.isoformat(), end.isoformat() if end else None)
        else:
            prices = read_prices(a.prices)
        summary, folds, grid, rows = walk_forward(prices, parse_windows(a.short_windows), parse_windows(a.long_windows), a.train_size, a.test_size, a.cash, a.fee_bps, a.spread_bps, a.slippage_bps)
        from regimes import analyze_regimes, save_regime_chart
        regime_daily, regime_groups = analyze_regimes(prices, rows, a.cash, a.regime_trend_window, a.regime_vol_window, a.regime_vol_threshold)
        summary['regime_analysis'] = {'basis': 'selected asset adjusted close' if a.ticker else 'selected asset CSV close', 'trend_window': a.regime_trend_window, 'vol_window': a.regime_vol_window, 'vol_threshold_annualized': a.regime_vol_threshold, 'groups': regime_groups}
        snapshot_path = a.prefix + '_prices.csv'
        with open(snapshot_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['date', 'close'])
            writer.writerows((day.isoformat(), price) for day, price in prices)
        with open(snapshot_path, 'rb') as f:
            snapshot_hash = hashlib.sha256(f.read()).hexdigest()
        summary['candidate_short_windows'] = parse_windows(a.short_windows)
        summary['candidate_long_windows'] = parse_windows(a.long_windows)
        summary['price_snapshot'] = {'file': Path(snapshot_path).name, 'sha256': snapshot_hash}
        summary['source'] = {'ticker': a.ticker.upper() if a.ticker else None, 'csv': None if a.ticker else a.prices,
                             'first_observation': prices[0][0].isoformat(), 'last_observation': prices[-1][0].isoformat(),
                             'price_basis': 'Yahoo adjusted close' if a.ticker else 'CSV close (as supplied)'}
        with open(a.prefix + '_report.json', 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, allow_nan=False)
        for suffix, data in [('_folds.csv', folds), ('_training_grid.csv', grid), ('_daily.csv', rows), ('_regime_daily.csv', regime_daily), ('_regimes.csv', regime_groups)]:
            with open(a.prefix + suffix, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=data[0].keys())
                writer.writeheader()
                writer.writerows(data)
        save_regime_chart(regime_groups, a.prefix + '_regimes.png', a.ticker.upper() if a.ticker else 'Selected asset')
        save_validation_chart(rows, a.prefix + '_chart.png', a.cash, (a.ticker.upper() if a.ticker else 'CSV') + ' walk-forward')
    except (ValueError, OSError, TypeError) as exc:
        parser.error(str(exc))
    aggregate = summary['aggregate']
    print(f"Out-of-sample: {summary['out_of_sample_start']} to {summary['out_of_sample_end']} | {len(folds)} folds")
    print(f"Strategy: {aggregate['strategy_return_pct']:+.2f}% | Buy-and-hold: {aggregate['benchmark_return_pct']:+.2f}%")
    print(f"Strategy maximum drawdown: {aggregate['strategy_max_drawdown_pct']:.2f}% | Trades: {aggregate['trades']} | Fees: ${aggregate['fees']:.2f}")
    print(f"Spread impact: ${aggregate['spread_cost']:.2f} | Slippage: ${aggregate['slippage_cost']:.2f}")
    print(f"Saved {a.prefix}_report.json, _folds.csv, _training_grid.csv, _daily.csv, _chart.png, _regime_daily.csv, _regimes.csv, _regimes.png, and _prices.csv")

if __name__ == '__main__':
    main()
