"""Classify asset regimes using only prices available before each return."""
import math
import statistics
from datetime import date


def analyze_regimes(prices, rows, initial_cash, trend_window=126, vol_window=21, vol_threshold=.25):
    if not isinstance(trend_window, int) or trend_window < 1 or not isinstance(vol_window, int) or vol_window < 2:
        raise ValueError('Regime trend window must be positive and volatility window at least 2')
    if not math.isfinite(vol_threshold) or vol_threshold < 0:
        raise ValueError('Regime volatility threshold must be finite and nonnegative')
    if not math.isfinite(initial_cash) or initial_cash <= 0 or not rows:
        raise ValueError('Regime analysis needs positive initial cash and test rows')
    positions = {day.isoformat(): i for i, (day, _) in enumerate(prices)}
    if len(positions) != len(prices):
        raise ValueError('Prices must have unique dates')
    prev_strategy = prev_benchmark = initial_cash
    daily = []
    prev_index = None
    for row in rows:
        idx = positions.get(row['date'])
        if idx is None or (prev_index is not None and idx != prev_index + 1):
            raise ValueError('Test rows must match consecutive dates in price history')
        prev_index = idx
        momentum = None if idx < trend_window + 1 else prices[idx-1][1] / prices[idx-trend_window-1][1] - 1
        volatility = None
        if idx >= vol_window + 1:
            returns = [prices[k][1] / prices[k-1][1] - 1 for k in range(idx-vol_window, idx)]
            volatility = statistics.stdev(returns) * math.sqrt(252)
        trend = 'unknown' if momentum is None else ('uptrend' if momentum >= 0 else 'downtrend')
        vol = 'unknown' if volatility is None else ('high volatility' if volatility >= vol_threshold else 'low volatility')
        strategy_return = row['equity'] / prev_strategy - 1
        benchmark_return = row['buy_and_hold'] / prev_benchmark - 1
        daily.append({'date': row['date'], 'fold': row['fold'], 'trend': trend, 'volatility_regime': vol,
                      'trailing_return': momentum, 'annualized_volatility': volatility,
                      'strategy_daily_return': strategy_return, 'benchmark_daily_return': benchmark_return,
                      'strategy_equity': row['equity'], 'benchmark_equity': row['buy_and_hold'],
                      'action': row['action'], 'trade_cost': row['trade_cost'],
                      'spread_cost': row['spread_cost'], 'slippage_cost': row['slippage_cost']})
        prev_strategy, prev_benchmark = row['equity'], row['buy_and_hold']
    groups = []
    for dimension, key in [('trend', 'trend'), ('volatility', 'volatility_regime')]:
        for label in sorted({row[key] for row in daily}):
            subset = [row for row in daily if row[key] == label]
            sr = [row['strategy_daily_return'] for row in subset]
            br = [row['benchmark_daily_return'] for row in subset]
            groups.append({'dimension': dimension, 'regime': label, 'days': len(subset),
                           'strategy_mean_daily_pct': statistics.mean(sr) * 100,
                           'benchmark_mean_daily_pct': statistics.mean(br) * 100,
                           'strategy_log_contribution_pct': sum(math.log1p(r) for r in sr) * 100,
                           'benchmark_log_contribution_pct': sum(math.log1p(r) for r in br) * 100,
                           'trades': sum(row['action'] != 'HOLD' for row in subset)})
    return daily, groups


def save_regime_chart(groups, path, label):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.style.use('dark_background')
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), constrained_layout=True)
    fig.patch.set_facecolor('#101217')
    for ax, dimension in zip(axes, ['trend', 'volatility']):
        subset = [r for r in groups if r['dimension'] == dimension]
        pos = list(range(len(subset)))
        ax.set_facecolor('#191c23')
        ax.bar([x-.18 for x in pos], [r['strategy_mean_daily_pct'] for r in subset], .36, color='#e2bd70', label='Strategy')
        ax.bar([x+.18 for x in pos], [r['benchmark_mean_daily_pct'] for r in subset], .36, color='#7aa9e8', label='Buy and hold')
        ax.set_xticks(pos, [r['regime'].replace(' ', '\n') + f"\n(n={r['days']})" for r in subset])
        ax.set_ylabel('Average daily return (%)')
        ax.set_title(dimension.capitalize() + ' regime')
        ax.axhline(0, color='white', linewidth=.7, alpha=.5)
        ax.grid(axis='y', alpha=.18)
        ax.legend(fontsize=8)
    fig.suptitle(f'{label}: walk-forward returns by asset regime', fontsize=14)
    fig.savefig(path, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)
