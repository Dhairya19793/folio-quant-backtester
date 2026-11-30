"""Save a chart of signals, portfolio equity and drawdowns."""
from datetime import date


def drawdowns(values):
    peak = values[0]
    result = []
    for value in values:
        peak = max(peak, value)
        result.append((value / peak - 1) * 100)
    return result


def save_chart(rows, path, label, short, long):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    dates = [date.fromisoformat(r['date']) for r in rows]
    price = [r['close'] for r in rows]
    equity = [r['equity'] for r in rows]
    benchmark = [r['buy_and_hold'] for r in rows]
    plt.style.use('dark_background')
    fig, axes = plt.subplots(3, 1, figsize=(13, 11), sharex=True, constrained_layout=True)
    fig.patch.set_facecolor('#101217')
    for ax in axes:
        ax.set_facecolor('#191c23')
        ax.grid(alpha=.18)
    axes[0].plot(dates, price, color='#cfd4df', linewidth=1.2, label='Adjusted close')
    axes[0].plot(dates, [r['short_average'] for r in rows], color='#e2bd70', label=f'{short}-day average (prior close)')
    axes[0].plot(dates, [r['long_average'] for r in rows], color='#7aa9e8', label=f'{long}-day average (prior close)')
    for action, color, marker in [('BUY', '#70d6ae', '^'), ('SELL', '#f28f87', 'v')]:
        indexes = [i for i, row in enumerate(rows) if row['action'] == action]
        axes[0].scatter([dates[i] for i in indexes], [price[i] for i in indexes], color=color, marker=marker, s=48, label=action.title(), zorder=3)
    axes[0].set_title(f'{label} | historical price and simulated trades', loc='left')
    axes[0].set_ylabel('Adjusted price ($)')
    axes[0].legend(fontsize=8, ncol=2)
    axes[1].plot(dates, equity, color='#e2bd70', label='Strategy')
    axes[1].plot(dates, benchmark, color='#7aa9e8', label='Buy and hold')
    axes[1].set_title('Portfolio value after execution costs', loc='left')
    axes[1].set_ylabel('Account value ($)')
    axes[1].legend()
    axes[2].fill_between(dates, drawdowns(equity), 0, color='#e68b82', alpha=.45, label='Strategy')
    axes[2].plot(dates, drawdowns(benchmark), color='#7aa9e8', alpha=.8, label='Buy and hold')
    axes[2].set_title('Drawdown from previous account peak', loc='left')
    axes[2].set_ylabel('Drawdown (%)')
    axes[2].legend()
    fig.savefig(path, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)
