"""Web interface for the backtesting research engine."""
import argparse
import csv
import hashlib
import json
import math
import os
import shutil
import time
import re
import tempfile
import threading
import uuid
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from market_data import download_prices
from walk_forward import walk_forward
from validation import parse_windows, save_validation_chart
from regimes import analyze_regimes, save_regime_chart
from research_report import make_report

ROOT = Path(__file__).resolve().parent
WEB = ROOT / 'web'
STORE = tempfile.TemporaryDirectory(prefix='folio-backtests-')
RENDER_LOCK = threading.Lock()
RUN_SLOTS = threading.BoundedSemaphore(2)
REPORT_TTL = 3600


def remove_expired_reports():
    now = time.time()
    for folder in Path(STORE.name).iterdir():
        if folder.is_dir() and now - folder.stat().st_mtime > REPORT_TTL:
            shutil.rmtree(folder, ignore_errors=True)


def fictional_prices():
    """Synthetic data for interface exploration; not a market price history."""
    prices = []
    day = date(2018, 1, 1)
    while day < date(2025, 1, 1):
        if day.weekday() < 5:
            i = len(prices)
            price = 100 * math.exp(0.00025 * i + 0.18 * math.sin(i / 110) + 0.035 * math.sin(i / 13))
            prices.append((day, price))
        day += timedelta(days=1)
    return prices


def validate_request(data):
    if not isinstance(data, dict): raise ValueError('Please provide the backtest settings.')
    ticker = str(data.get('ticker', '')).strip().upper()
    if not re.fullmatch(r'[A-Z0-9][A-Z0-9.\-^=]{0,14}', ticker):
        raise ValueError('Enter a valid ticker using letters, numbers, dots or hyphens.')
    try:
        start, end = date.fromisoformat(data.get('start', '')), date.fromisoformat(data.get('end', ''))
    except (TypeError, ValueError): raise ValueError('Enter valid start and end dates.')
    if end <= start or (end-start).days > 7305:
        raise ValueError('The end must follow the start, with a date range of at most 20 years.')
    short, long = parse_windows(str(data.get('short', ''))), parse_windows(str(data.get('long', '')))
    if len(short) > 5 or len(long) > 5 or max(short+long) > 500 or max(short) >= min(long):
        raise ValueError('Use up to five positive windows per field, at most 500 days; every short window must be smaller than every long window.')
    def number(name, low, high, integer=False):
        try: val = float(data[name])
        except (KeyError, ValueError, TypeError): raise ValueError(f'Enter a valid {name} value.')
        if not math.isfinite(val) or not low <= val <= high or (integer and not val.is_integer()):
            raise ValueError(f'{name.capitalize()} must be between {low} and {high}' + (' and be a whole number.' if integer else '.'))
        return int(val) if integer else val
    train, test = number('train', 30, 2000, True), number('test', 5, 500, True)
    return {'ticker': ticker, 'start': start.isoformat(), 'end': end.isoformat(), 'short': short, 'long': long,
            'train': train, 'test': test, 'cash': number('cash', 100, 100000000),
            'fee': number('fee', 0, 500), 'spread': number('spread', 0, 500), 'slippage': number('slippage', 0, 500),
            'demo': data.get('demo') is True}


def save_csv(path, rows):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)


def run_research(raw):
    settings = validate_request(raw)
    if settings['demo']:
        prices = fictional_prices()
        settings.update(ticker='EXAMPLE', start='2018-01-01', end='2025-01-01')
        source = {'ticker': None, 'csv': 'Fictional example', 'first_observation': prices[0][0].isoformat(), 'last_observation': prices[-1][0].isoformat(), 'price_basis': 'synthetic prices; not market data'}
    else:
        prices = download_prices(settings['ticker'], settings['start'], settings['end'])
        source = {'ticker': settings['ticker'], 'csv': None, 'first_observation': prices[0][0].isoformat(), 'last_observation': prices[-1][0].isoformat(), 'price_basis': 'Yahoo adjusted close'}
    if len(prices) > 5200: raise ValueError('The selected date range has too many observations.')
    available = len(prices) - max(settings['long']) - settings['train']
    folds = math.ceil(max(0, available) / settings['test'])
    if folds > 60 or folds * len(settings['short']) * len(settings['long']) > 600:
        raise ValueError('This configuration has too many test periods or parameter combinations. Increase test days or reduce the date range or windows.')
    summary, folds, grid, rows = walk_forward(prices, settings['short'], settings['long'], settings['train'], settings['test'], settings['cash'], settings['fee'], settings['spread'], settings['slippage'])
    regime_daily, groups = analyze_regimes(prices, rows, settings['cash'])
    identifier = uuid.uuid4().hex
    remove_expired_reports()
    folder = Path(STORE.name) / identifier
    folder.mkdir()
    prefix = folder / 'run'
    try:
        snapshot = Path(str(prefix) + '_prices.csv')
        with snapshot.open('w', newline='', encoding='utf-8') as f:
            w = csv.writer(f); w.writerow(['date','close']); w.writerows((d.isoformat(), p) for d,p in prices)
        summary.update(source=source, candidate_short_windows=settings['short'], candidate_long_windows=settings['long'],
                       price_snapshot={'file':snapshot.name, 'sha256':hashlib.sha256(snapshot.read_bytes()).hexdigest()},
                       regime_analysis={'basis':'synthetic example prices' if settings['demo'] else 'selected asset adjusted close', 'trend_window':126,'vol_window':21,'vol_threshold_annualized':.25,'groups':groups})
        Path(str(prefix) + '_report.json').write_text(json.dumps(summary, indent=2, allow_nan=False), encoding='utf-8')
        for suffix, data in [('_folds.csv', folds), ('_training_grid.csv', grid), ('_daily.csv',rows), ('_regime_daily.csv',regime_daily), ('_regimes.csv',groups)]: save_csv(Path(str(prefix) + suffix), data)
        # Matplotlib has process-global state; serialize figure creation across requests.
        with RENDER_LOCK:
            save_validation_chart(rows, str(prefix)+'_chart.png', settings['cash'], settings['ticker']+' walk-forward')
            save_regime_chart(groups, str(prefix)+'_regimes.png', settings['ticker'])
            make_report(prefix, folder / 'research.pdf', settings['ticker'] + (' (saved example)' if settings['demo'] else ''))
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return {'id':identifier, 'ticker':settings['ticker'], 'demo':settings['demo'], 'summary':summary, 'folds':folds,
            'chart':[{'date':r['date'],'equity':r['equity'],'benchmark':r['buy_and_hold']} for r in rows]}


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, content, content_type, extra=None):
        self.send_response(status); self.send_header('Content-Type',content_type); self.send_header('Content-Length',str(len(content)))
        self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Cache-Control','no-store')
        if extra:
            for key,value in extra.items(): self.send_header(key,value)
        self.end_headers(); self.wfile.write(content)
    def json(self, status, obj): self.respond(status, json.dumps(obj, allow_nan=False).encode(), 'application/json; charset=utf-8')
    def do_GET(self):
        path=urlparse(self.path).path
        files={'/':('index.html','text/html; charset=utf-8'), '/style.css':('style.css','text/css; charset=utf-8'), '/app.js':('app.js','application/javascript; charset=utf-8')}
        if path in files:
            name, content_type = files[path]; self.respond(200,(WEB/name).read_bytes(),content_type); return
        match=re.fullmatch(r'/api/report/([0-9a-f]{32})',path)
        if match:
            remove_expired_reports()
            file=Path(STORE.name)/match.group(1)/'research.pdf'
            if file.is_file(): self.respond(200,file.read_bytes(),'application/pdf',{'Content-Disposition':'attachment; filename="folio-research-report.pdf"'}); return
        self.json(404,{'error':'This report is unavailable. Run the backtest again.'})
    def do_POST(self):
        if self.path != '/api/run': self.json(404,{'error':'Not found.'}); return
        origin=self.headers.get('Origin')
        if origin and urlparse(origin).netloc != self.headers.get('Host'):
            self.json(403,{'error':'Request origin is not allowed.'}); return
        if not RUN_SLOTS.acquire(blocking=False):
            self.json(503,{'error':'The research desk is busy. Please try again shortly.'}); return
        try:
            length=int(self.headers.get('Content-Length','0'))
            if length <= 0 or length > 10000: raise ValueError('Invalid request size.')
            data=json.loads(self.rfile.read(length))
            result=run_research(data)
            self.json(200,result)
        except (ValueError, json.JSONDecodeError) as exc:
            self.json(400,{'error':str(exc)})
        except Exception:
            self.json(500,{'error':'The backtest could not be completed. Check the data and try again.'})
        finally:
            RUN_SLOTS.release()


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--port',type=int,default=int(os.environ.get('PORT', '8765'))); parser.add_argument('--host',default=os.environ.get('HOST', '127.0.0.1')); a=parser.parse_args()
    server=ThreadingHTTPServer((a.host,a.port),Handler)
    print(f'Folio is running on {a.host}:{a.port}', flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close(); STORE.cleanup()

if __name__ == '__main__': main()
