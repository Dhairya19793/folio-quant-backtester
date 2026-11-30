"""Educational moving-average crossover backtest."""
import argparse
import csv
import math
from datetime import date
from pathlib import Path
from execution import check_costs, execute


def read_prices(path):
    with open(path, newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or not {'date', 'close'}.issubset(reader.fieldnames):
            raise ValueError('CSV needs date and close columns')
        return [(date.fromisoformat(row['date']), float(row['close'])) for row in reader]


def backtest(prices, short=3, long=5, cash=10000.0, fee_bps=10.0, trade_start=None, spread_bps=0.0, slippage_bps=0.0):
    if not (isinstance(short, int) and isinstance(long, int) and 0 < short < long):
        raise ValueError('Windows must be integers with 0 < short < long')
    if not math.isfinite(cash) or cash <= 0:
        raise ValueError('Cash must be finite and positive')
    check_costs(fee_bps, spread_bps, slippage_bps)
    if len(prices) <= long:
        raise ValueError('Need at least long-window + 1 rows')
    for i, (day, price) in enumerate(prices):
        if not isinstance(day, date) or not math.isfinite(price) or price <= 0 or (i and day <= prices[i-1][0]):
            raise ValueError('Prices must be positive and finite with unique increasing dates')
    trade_start = long if trade_start is None else trade_start
    if not isinstance(trade_start, int) or trade_start < long or trade_start >= len(prices):
        raise ValueError('trade_start must be at least the long window and before the final row')
    initial, shares, benchmark_shares = cash, 0.0, 0.0
    rows = []
    for i, (day, close) in enumerate(prices):
        action, cost, short_avg, long_avg = 'HOLD', 0.0, None, None
        fill, quantity, spread_cost, slip_cost = None, 0., 0., 0.
        benchmark_fee, benchmark_spread, benchmark_slip = 0., 0., 0.
        if i >= trade_start:
            short_avg = sum(p for _, p in prices[i-short:i]) / short
            long_avg = sum(p for _, p in prices[i-long:i]) / long
            if i == trade_start:
                benchmark = execute('BUY', initial, 0., close, fee_bps, spread_bps, slippage_bps)
                benchmark_shares = benchmark['shares']
                benchmark_fee, benchmark_spread, benchmark_slip = benchmark['fee'], benchmark['spread_cost'], benchmark['slippage_cost']
            if short_avg > long_avg and shares == 0:
                action = 'BUY'
            elif short_avg < long_avg and shares > 0:
                action = 'SELL'
            if action != 'HOLD':
                trade = execute(action, cash, shares, close, fee_bps, spread_bps, slippage_bps)
                cash, shares, cost = trade['cash'], trade['shares'], trade['fee']
                fill, quantity = trade['fill_price'], trade['quantity']
                spread_cost, slip_cost = trade['spread_cost'], trade['slippage_cost']
        rows.append({'date': day.isoformat(), 'close': close, 'short_average': short_avg,
                     'long_average': long_avg, 'action': action, 'quantity': quantity, 'fill_price': fill,
                     'trade_cost': cost, 'spread_cost': spread_cost, 'slippage_cost': slip_cost,
                     'benchmark_fee': benchmark_fee, 'benchmark_spread_cost': benchmark_spread, 'benchmark_slippage_cost': benchmark_slip,
                     'cash': cash, 'shares': shares, 'equity': cash + shares * close,
                     'buy_and_hold': benchmark_shares * close if i >= trade_start else initial})
    return rows


def max_drawdown(values):
    peak, worst = values[0], 0.0
    for value in values:
        peak = max(peak, value)
        worst = max(worst, 1 - value / peak)
    return worst


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('prices', nargs='?', default=str(Path(__file__).with_name('sample_prices.csv')))
    p.add_argument('--ticker', help='Download historical prices for this ticker instead of the CSV')
    p.add_argument('--start', default='2020-01-01', help='First date for downloads (YYYY-MM-DD)')
    p.add_argument('--end', help='Exclusive end date for downloads (YYYY-MM-DD); default is latest available')
    p.add_argument('--chart', default='backtest_chart.png', help='Output chart path')
    p.add_argument('--short', type=int, default=3)
    p.add_argument('--long', type=int, default=5)
    p.add_argument('--cash', type=float, default=10000)
    p.add_argument('--fee-bps', type=float, default=10)
    p.add_argument('--spread-bps', type=float, default=0., help='Full bid-ask spread in basis points')
    p.add_argument('--slippage-bps', type=float, default=0., help='Adverse slippage per trade in basis points')
    p.add_argument('--output', default='results.csv')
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
        rows = backtest(prices, a.short, a.long, a.cash, a.fee_bps, spread_bps=a.spread_bps, slippage_bps=a.slippage_bps)
        from charts import save_chart
        save_chart(rows, a.chart, a.ticker.upper() if a.ticker else 'CSV sample', a.short, a.long)
        with open(a.output, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
    except (ValueError, OSError, TypeError) as exc:
        p.error(str(exc))
    final = rows[-1]
    print(f'Strategy final equity: ${final["equity"]:,.2f} ({(final["equity"]/a.cash-1)*100:+.2f}%)')
    print(f'Buy-and-hold equity:   ${final["buy_and_hold"]:,.2f} ({(final["buy_and_hold"]/a.cash-1)*100:+.2f}%)')
    print(f'Maximum drawdown:      {max_drawdown([r["equity"] for r in rows])*100:.2f}%')
    print(f'Trades: {sum(r["action"] != "HOLD" for r in rows)} | Fees: ${sum(r["trade_cost"] for r in rows):,.2f}')
    print(f"Spread impact: ${sum(r['spread_cost'] for r in rows):,.2f} | Slippage: ${sum(r['slippage_cost'] for r in rows):,.2f}")
    print(f'Data: {rows[0]["date"]} to {rows[-1]["date"]} | {len(rows)} observations')
    print(f'Daily results: {a.output} | Chart: {a.chart}')


if __name__ == '__main__':
    main()
