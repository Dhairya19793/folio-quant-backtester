"""Download and normalize historical prices for a single ticker."""
import math


def download_prices(ticker, start, end=None):
    if not ticker or not ticker.strip():
        raise ValueError('Ticker cannot be empty')
    try:
        import yfinance as yf
    except ImportError as exc:
        raise ValueError('Install dependencies with pip install -r requirements.txt') from exc
    try:
        data = yf.Ticker(ticker.strip().upper()).history(
            start=start, end=end, auto_adjust=False, actions=False, timeout=15,
            raise_errors=True)
    except Exception as exc:
        raise ValueError(f'Could not download {ticker}: {exc}') from exc
    if data.empty or 'Adj Close' not in data.columns:
        raise ValueError(f'No adjusted historical prices found for {ticker}; check ticker, dates, or data availability')
    result = []
    for timestamp, value in data['Adj Close'].items():
        value = float(value)
        if not math.isfinite(value) or value <= 0:
            raise ValueError('Provider returned a missing or invalid adjusted close')
        result.append((timestamp.date(), value))
    return result
