"""Create a shareable PDF from a completed walk-forward run."""
import argparse
import csv
import hashlib
import html
import json
import math
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak, KeepTogether


def read_csv(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def verify_run(base):
    base = Path(base)
    def path(suffix): return Path(str(base) + suffix)
    with open(path('_report.json'), encoding='utf-8') as f: report = json.load(f)
    folds, daily = read_csv(path('_folds.csv')), read_csv(path('_daily.csv'))
    grid, groups = read_csv(path('_training_grid.csv')), read_csv(path('_regimes.csv'))
    snapshot = path('_prices.csv')
    actual = hashlib.sha256(snapshot.read_bytes()).hexdigest()
    if report.get('price_snapshot', {}).get('sha256') != actual:
        raise ValueError('Price snapshot hash does not match the report; regenerate the walk-forward run')
    if not daily or not folds or not grid or not groups:
        raise ValueError('Walk-forward result files must not be empty')
    if daily[0]['date'] != report['out_of_sample_start'] or daily[-1]['date'] != report['out_of_sample_end'] or len(folds) != report['fold_count']:
        raise ValueError('Result dates or fold count do not match the report')
    cash = report['initial_cash']
    for field, key in [('equity','strategy_return_pct'), ('buy_and_hold','benchmark_return_pct')]:
        calculated = (float(daily[-1][field]) / cash - 1) * 100
        if not math.isclose(calculated, report['aggregate'][key], abs_tol=1e-8):
            raise ValueError('Daily account values do not match reported returns')
    for dimension in ('trend', 'volatility'):
        if sum(int(g['days']) for g in groups if g['dimension'] == dimension) != len(daily):
            raise ValueError('Regime counts do not match daily observations')
    for suffix in ('_chart.png', '_regimes.png'):
        if not path(suffix).is_file(): raise ValueError(f'Missing chart {path(suffix)}')
    return report, folds, daily, grid, groups


def make_report(prefix, output, label=None):
    report, folds, daily, grid, groups = verify_run(prefix)
    source, agg, regimes = report['source'], report['aggregate'], report['regime_analysis']
    source_label = source.get('ticker') or Path(source.get('csv') or 'not specified').name
    raw_label = label or source.get('ticker') or Path(source.get('csv') or 'Asset').name
    asset = html.escape(raw_label)
    style = getSampleStyleSheet()
    style.add(ParagraphStyle(name='Kicker', fontName='Helvetica-Bold', fontSize=9, leading=12, textColor=colors.HexColor('#997536'), spaceAfter=8))
    style.add(ParagraphStyle(name='ReportTitle', fontName='Helvetica-Bold', fontSize=23, leading=27, textColor=colors.HexColor('#142333'), spaceAfter=8))
    style.add(ParagraphStyle(name='Subtitle2', fontName='Helvetica', fontSize=10, leading=15, textColor=colors.HexColor('#566477'), spaceAfter=12))
    style.add(ParagraphStyle(name='Section2', fontName='Helvetica-Bold', fontSize=13, leading=17, textColor=colors.HexColor('#142333'), spaceBefore=10, spaceAfter=7))
    style.add(ParagraphStyle(name='Body2', fontName='Helvetica', fontSize=9.2, leading=14, textColor=colors.HexColor('#27384b'), spaceAfter=8))
    style.add(ParagraphStyle(name='Small2', fontName='Helvetica', fontSize=8, leading=11, textColor=colors.HexColor('#526174'), spaceAfter=6, wordWrap='CJK'))
    style.add(ParagraphStyle(name='Cell2', fontName='Helvetica', fontSize=8, leading=11, textColor=colors.HexColor('#27384b')))
    style.add(ParagraphStyle(name='HeaderCell2', fontName='Helvetica-Bold', fontSize=8, leading=11, textColor=colors.white))
    P=lambda text: Paragraph(text, style['Body2'])
    S=lambda text: Paragraph(text, style['Section2'])
    def table(data, widths):
        formatted = [[Paragraph(html.escape(str(v)), style['HeaderCell2'] if i == 0 else style['Cell2']) for v in row] for i, row in enumerate(data)]
        t = Table(formatted, colWidths=widths, repeatRows=1, hAlign='LEFT')
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#24374c')),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.HexColor('#f2f5f8'), colors.white]),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6),('LINEBELOW',(0,0),(-1,0),.5,colors.HexColor('#66788b'))]))
        return t
    pct=lambda x: f'{float(x):+.2f}%'
    dr=lambda x: f'{float(x):.2f}%'
    cost=lambda x: f'${float(x):,.2f}'
    def figure(suffix, width, height):
        return Image(str(prefix) + suffix, width=width, height=height, kind='proportional', hAlign='CENTER')
    story=[Paragraph('QUANTITATIVE RESEARCH / WALK-FORWARD',style['Kicker']),
           Paragraph(f'{asset}: strategy research',style['ReportTitle']),
           Paragraph(f"Out-of-sample {report['out_of_sample_start']} to {report['out_of_sample_end']} | {len(daily)} observations | {report['fold_count']} folds",style['Subtitle2']),
           P('This report evaluates a moving-average crossover selected repeatedly on past data, with a continuous simulated account and a buy-and-hold comparison.'),
           table([['OUT-OF-SAMPLE METRIC','STRATEGY','BUY AND HOLD'],
                  ['Total return',pct(agg['strategy_return_pct']),pct(agg['benchmark_return_pct'])],
                  ['Maximum drawdown',dr(agg['strategy_max_drawdown_pct']),dr(agg['benchmark_max_drawdown_pct'])],
                  ['Transaction fees',cost(agg['fees']),cost(agg['benchmark_fee'])],
                  ['Spread / slippage',cost(agg['spread_cost'])+' / '+cost(agg['slippage_cost']),cost(agg['benchmark_spread_cost'])+' / '+cost(agg['benchmark_slippage_cost'])]], [220,138,138]),
           Spacer(1,10),figure('_chart.png', 496, 320),
           Paragraph('Figure 1. Continuous out-of-sample account value and drawdown. Costs are already included.',style['Small2']),
           PageBreak(),Paragraph('VALIDATION / REGIMES',style['Kicker']),S('How the strategy was evaluated'),
           P(f"Each fold ranks a fixed candidate grid using the previous {report['train_observations_per_fold']} trading observations, then applies the winner for up to {report['test_observations_per_fold']} observations. Selection uses highest training total return; ties favor smaller windows. Earlier test observations may enter later training. The account carries cash and shares across folds."),
           table([['TEST PERIOD','SELECTED','STRATEGY','BUY & HOLD','DAYS']]+[[f"{f['test_start']} to {f['test_end']}",f"{f['selected_short']} / {f['selected_long']}",pct(f['strategy_return_pct']),pct(f['benchmark_return_pct']),f['test_observations']+(' *' if f['partial_test']=='True' else '')] for f in folds],[180,78,85,87,66]),
           Paragraph('* Partial final test block. Fold returns are based on prior closing equity and compound to the overall return.',style['Small2']),
           KeepTogether([S('Results by asset regime'),figure('_regimes.png',496,207),
           Paragraph('Figure 2. Mean daily returns for the same out-of-sample days, grouped by the selected asset\'s prior trend and volatility. Counts appear below each category.',style['Small2']),
           P('Regime groups can contain nonconsecutive days. The two classifications describe the same days; they are not separate strategies or independent tests.')]),
           PageBreak(),Paragraph('METHOD / REPRODUCIBILITY',style['Kicker']),S('Strategy and execution'),
           P(f"The short and long simple moving averages use closes through the previous day. The strategy holds the asset when the short average exceeds the long average, holds cash when it is lower, and retains its position when equal. Fractional shares, all-in sizing and no leverage are assumed. Initial cash: {cost(report['initial_cash'])}."),
           P(f"Candidate short windows: {html.escape(', '.join(map(str,report['candidate_short_windows'])))} days. Candidate long windows: {html.escape(', '.join(map(str,report['candidate_long_windows'])))} days. A common {report['warmup_observations']}-observation warm-up precedes the first training period. The benchmark buys at the first test close and holds; neither account is charged a hypothetical final liquidation fee."),
           P(f"Fee: {report['fee_bps']:g} bps per trade; full spread: {report['spread_bps']:g} bps; adverse slippage: {report['slippage_bps']:g} bps per trade. The fill is the reference close plus (buy) or minus (sell) half the spread and slippage. Fees are charged on executed value."),
           S('Regime definitions'),
           P(f"Trend uses the preceding {regimes['trend_window']}-day asset return: nonnegative is uptrend, negative is downtrend. Volatility uses the sample standard deviation of {regimes['vol_window']} prior daily returns, annualized by sqrt(252); values at or above {regimes['vol_threshold_annualized']*100:g}% are high volatility. These labels are descriptive and do not change trades."),
           S('Data and important limitations'),
           P(f"Data source in this run: {html.escape(source_label)}; price basis: {html.escape(source['price_basis'])}. Input covers {source['first_observation']} to {source['last_observation']}. CSV provenance and adjustment are as supplied; this report does not independently verify the provider."),
           P('Adjusted closes are synthetic, not executable midpoints. Fixed spreads and slippage are illustrative; the model omits variable liquidity, market impact beyond fixed slippage, taxes, actual dividend cash flows and partial fills. Parameter selection, historical regime labels and results are sensitive to design choices. Past performance does not establish future results; this is research, not investment advice.'),
           S('Run record'),
           Paragraph(f"Price snapshot: {html.escape(report['price_snapshot']['file'])}<br/>SHA-256: {report['price_snapshot']['sha256']}<br/>Report generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",style['Small2'])]
    def footer(canvas, doc):
        canvas.saveState(); canvas.setStrokeColor(colors.HexColor('#d6dce4')); canvas.line(58,45,554,45)
        canvas.setFont('Helvetica',8);canvas.setFillColor(colors.HexColor('#667486'))
        canvas.drawString(58,31,'EDUCATIONAL RESEARCH  |  HISTORICAL SIMULATION')
        canvas.drawRightString(554,31,str(doc.page));canvas.restoreState()
    doc=SimpleDocTemplate(str(output), pagesize=(612,792), leftMargin=58, rightMargin=58, topMargin=48, bottomMargin=58, title=f'{raw_label} Strategy Research')
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('prefix', help='Prefix of completed walk-forward artifacts')
    p.add_argument('--output', default='research_report.pdf')
    p.add_argument('--label', help='Optional descriptive asset label')
    a=p.parse_args()
    try:
        make_report(a.prefix, a.output, a.label)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        p.error(str(exc))
    print(f'Research report saved: {a.output}')

if __name__ == '__main__': main()
