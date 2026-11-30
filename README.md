# Folio

[Explore the live website →](https://folio-quant-backtester.onrender.com/)


**A quantitative research desk for testing trading strategies against historical market data.**

Folio explores how a moving-average crossover strategy might have behaved through time. Enter a stock ticker, set the strategy and execution assumptions, and compare the results with a buy-and-hold benchmark. A fictional example is available without downloading market data.

## What it does

- Retrieves historical adjusted prices for supported tickers through Yahoo Finance using `yfinance`.
- Tests a grid of moving-average settings with rolling walk-forward selection, using prior data for each test period.
- Models transaction fees, bid-ask spread, and slippage; displays account value, return, and maximum drawdown.
- Groups daily results by the asset's prior trend and volatility.
- Creates a downloadable PDF with the test results, charts, assumptions, and data snapshot hash.

## Getting started

Requires Python 3.9 or newer. From the project directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python web_server.py
```

Open http://127.0.0.1:8765. Run the test suite with `python -m unittest -v`.

The `render.yaml` blueprint configures a free Render Python web service. Reports are temporary and expire after one hour or when the server restarts; download any report you wish to keep. Free Render instances may spin down when idle, so the first request after inactivity may take longer.

## Method and limitations

The strategy uses closing prices through the prior day to form its signal and simulates execution at the next adjusted close, adjusted further for modeled spread and slippage. Training selects the best candidate by historical return after costs; the same account carries cash and shares across test periods. Benchmark and strategy incur the same modeled costs. Open positions are marked to the final price, without a hypothetical liquidation fee.

Adjusted closes are synthetic, not executable prices. Fixed spreads and slippage are assumptions rather than observed quotes; the model does not include actual dividends as cash, taxes, partial fills, or variable liquidity. The regime labels describe the selected asset rather than the overall market. Historical results depend on data quality and design choices and do not establish future performance. This project is for education and research, not investment advice. Check the data provider's terms before commercial use.
