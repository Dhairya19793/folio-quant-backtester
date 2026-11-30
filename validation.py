"""Chronological holdout validation and training-only parameter sensitivity."""
import argparse
import csv
import json
from datetime import date
from pathlib import Path
from backtest import backtest, max_drawdown, read_prices


def parse_windows(text):
    try:
        values = sorted({int(value.strip()) for value in text.split(',')})
    except ValueError as exc:
        raise ValueError('Windows must be comma-separated integers') from exc
    if not values or any(value < 1 for value in values):
        raise ValueError('Windows must be positive')
    return values


def metrics(rows, initial):
    equity = [initial] + [row['equity'] for row in rows]
    benchmark = [initial] + [row['buy_and_hold'] for row in rows]
    return {'strategy_return_pct': (equity[-1] / initial - 1) * 100,
            'benchmark_return_pct': (benchmark[-1] / initial - 1) * 100,
            'strategy_max_drawdown_pct': max_drawdown(equity) * 100,
            'benchmark_max_drawdown_pct': max_drawdown(benchmark) * 100,
            'trades': sum(row['action'] != 'HOLD' for row in rows),
            'fees': sum(row['trade_cost'] for row in rows),
            'spread_cost': sum(row['spread_cost'] for row in rows),
            'slippage_cost': sum(row['slippage_cost'] for row in rows),
            'benchmark_fee': sum(row['benchmark_fee'] for row in rows),
            'benchmark_spread_cost': sum(row['benchmark_spread_cost'] for row in rows),
            'benchmark_slippage_cost': sum(row['benchmark_slippage_cost'] for row in rows)}


def validate(prices, short_windows, long_windows, train_fraction=.7, cash=10000., fee_bps=10., spread_bps=0., slippage_bps=0.):
    if not 0 < train_fraction < 1:
        raise ValueError('Training fraction must be between 0 and 1')
    pairs = sorted({(s, l) for s in short_windows for l in long_windows if 0 < s < l})
    if not pairs:
        raise ValueError('At least one short window must be smaller than a long window')
    warmup = max(long for _, long in pairs)
    split = int(len(prices) * train_fraction)
    if split <= warmup or split >= len(prices):
        raise ValueError('Not enough rows for the longest warm-up and both periods; use more data or shorter windows')
    training = []
    for short, long in pairs:
        rows = backtest(prices[:split], short, long, cash, fee_bps, trade_start=warmup, spread_bps=spread_bps, slippage_bps=slippage_bps)
        training.append({'short': short, 'long': long, **metrics(rows[warmup:], cash)})
    # Rank solely on training return; ties resolve by smaller windows.
    best = min(training, key=lambda row: (-row['strategy_return_pct'], row['short'], row['long']))
    test_rows = backtest(prices, best['short'], best['long'], cash, fee_bps, trade_start=split, spread_bps=spread_bps, slippage_bps=slippage_bps)[split:]
    result = {'selection_method': 'highest training total return; ties: smallest short, then long',
              'train_start': prices[warmup][0].isoformat(), 'train_end': prices[split-1][0].isoformat(),
              'test_start': prices[split][0].isoformat(), 'test_end': prices[-1][0].isoformat(),
              'training_observations': split-warmup, 'test_observations': len(prices)-split,
              'warmup_observations': warmup, 'selected_short': best['short'], 'selected_long': best['long'],
              'initial_cash': cash, 'fee_bps': fee_bps, 'spread_bps': spread_bps, 'slippage_bps': slippage_bps,
              'training': metrics(backtest(prices[:split], best['short'], best['long'], cash, fee_bps, trade_start=warmup, spread_bps=spread_bps, slippage_bps=slippage_bps)[warmup:], cash),
              'test': metrics(test_rows, cash)}
    return result, training, test_rows


def save_validation_chart(rows, path, cash, label):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from charts import drawdowns
    dates = [date.fromisoformat(row['date']) for row in rows]
    strategy = [row['equity'] for row in rows]
    benchmark = [row['buy_and_hold'] for row in rows]
    plt.style.use('dark_background')
    fig, axes = plt.subplots(2, 1, sharex=True, figsize=(12, 8), constrained_layout=True)
    fig.patch.set_facecolor('#101217')
    for ax in axes:
        ax.set_facecolor('#191c23')
        ax.grid(alpha=.2)
    axes[0].plot(dates, strategy, color='#e2bd70', label='Selected strategy')
    axes[0].plot(dates, benchmark, color='#7aa9e8', label='Buy and hold')
    axes[0].axhline(cash, color='white', alpha=.4, linestyle='--', linewidth=.8, label='Starting cash')
    axes[0].set_title(f'{label}: held-out test period', loc='left')
    axes[0].set_ylabel('Account value ($)')
    axes[0].legend()
    axes[1].plot(dates, drawdowns([cash] + strategy)[1:], color='#e2bd70', label='Selected strategy')
    axes[1].plot(dates, drawdowns([cash] + benchmark)[1:], color='#7aa9e8', label='Buy and hold')
    axes[1].set_title('Drawdown during test period', loc='left')
    axes[1].set_ylabel('Drawdown (%)')
    axes[1].legend()
    fig.savefig(path, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('prices', nargs='?', default=str(Path(__file__).with_name('sample_prices.csv')))
    p.add_argument('--ticker')
    p.add_argument('--start', default='2020-01-01')
    p.add_argument('--end', help='Exclusive end date')
    p.add_argument('--short-windows', default='30,50,70')
    p.add_argument('--long-windows', default='150,200,250')
    p.add_argument('--train-fraction', type=float, default=.7)
    p.add_argument('--cash', type=float, default=10000.)
    p.add_argument('--fee-bps', type=float, default=10.)
    p.add_argument('--spread-bps', type=float, default=0.)
    p.add_argument('--slippage-bps', type=float, default=0.)
    p.add_argument('--prefix', default='validation')
    a = p.parse_args()
    try:
        if a.ticker:
            from market_data import download_prices
            start = date.fromisoformat(a.start)
            end = date.fromisoformat(a.end) if a.end else None
            if end and end <= start:
                raise ValueError('End date must be after start date')
            prices = download_prices(a.ticker, start.isoformat(), end.isoformat() if end else None)
        else:
            prices = read_prices(a.prices)
        result, training, test_rows = validate(prices, parse_windows(a.short_windows), parse_windows(a.long_windows), a.train_fraction, a.cash, a.fee_bps, a.spread_bps, a.slippage_bps)
        result['source'] = {'ticker': a.ticker.upper() if a.ticker else None, 'csv': None if a.ticker else a.prices, 'first_observation': prices[0][0].isoformat(), 'last_observation': prices[-1][0].isoformat(), 'price_basis': 'Yahoo adjusted close' if a.ticker else 'CSV close (as supplied)'}
        with open(a.prefix + '_report.json', 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, allow_nan=False)
        for suffix, data in [('_training_grid.csv', training), ('_test_results.csv', test_rows)]:
            with open(a.prefix + suffix, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=data[0].keys())
                writer.writeheader()
                writer.writerows(data)
        save_validation_chart(test_rows, a.prefix + '_test_chart.png', a.cash, a.ticker.upper() if a.ticker else 'CSV')
    except (ValueError, OSError, TypeError) as exc:
        p.error(str(exc))
    print(f"Training: {result['train_start']} to {result['train_end']} ({result['training_observations']} days)")
    print(f"Selected windows: {result['selected_short']}/{result['selected_long']} (highest training return)")
    print(f"Held-out test: {result['test_start']} to {result['test_end']} ({result['test_observations']} days)")
    for label, section in [('Training', result['training']), ('Test', result['test'])]:
        print(f"{label}: strategy {section['strategy_return_pct']:+.2f}%, buy-and-hold {section['benchmark_return_pct']:+.2f}%, strategy max drawdown {section['strategy_max_drawdown_pct']:.2f}%, {section['trades']} trades")
    print(f"Saved {a.prefix}_report.json, _training_grid.csv, _test_results.csv, and _test_chart.png")

if __name__ == '__main__':
    main()
