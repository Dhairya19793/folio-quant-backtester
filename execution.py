"""Simple deterministic execution against a reference price."""
import math


def check_costs(fee_bps, spread_bps, slippage_bps):
    for name, value in [('fee', fee_bps), ('spread', spread_bps), ('slippage', slippage_bps)]:
        if not math.isfinite(value) or value < 0:
            raise ValueError(f'{name} must be finite and nonnegative')
    if fee_bps >= 10000 or spread_bps / 2 + slippage_bps >= 10000:
        raise ValueError('Fee and combined one-sided price impact must each be below 10,000 bps')


def execute(side, cash, shares, reference, fee_bps=0., spread_bps=0., slippage_bps=0.):
    """Fill the entire position; price costs are measured against the reference."""
    check_costs(fee_bps, spread_bps, slippage_bps)
    if side not in ('BUY', 'SELL') or not math.isfinite(reference) or reference <= 0:
        raise ValueError('Invalid trade side or reference price')
    if not math.isfinite(cash) or not math.isfinite(shares) or cash < 0 or shares < 0:
        raise ValueError('Cash and shares must be finite and nonnegative')
    half_spread = spread_bps / 20000
    slip = slippage_bps / 10000
    fee_rate = fee_bps / 10000
    fill = reference * (1 + (half_spread + slip) * (1 if side == 'BUY' else -1))
    quantity = cash / (fill * (1 + fee_rate)) if side == 'BUY' else shares
    notional = quantity * fill
    fee = notional * fee_rate
    spread_cost, slippage_cost = quantity * reference * half_spread, quantity * reference * slip
    return {'cash': 0. if side == 'BUY' else cash + notional - fee,
            'shares': shares + quantity if side == 'BUY' else 0.,
            'quantity': quantity, 'fill_price': fill, 'fee': fee,
            'spread_cost': spread_cost, 'slippage_cost': slippage_cost}
