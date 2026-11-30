'use strict';
const $ = id => document.getElementById(id);
const form = $('run-form');
const today = new Date();
const localDate = d => [d.getFullYear(), String(d.getMonth()+1).padStart(2,'0'), String(d.getDate()).padStart(2,'0')].join('-');
const beginning = new Date(today); beginning.setFullYear(beginning.getFullYear()-7);
const exclusiveEnd = new Date(today); exclusiveEnd.setDate(exclusiveEnd.getDate()+1);
$('start').value=localDate(beginning); $('end').value=localDate(exclusiveEnd);
const fields = ['ticker','start','end','short','long','train','test','cash','fee','spread','slippage'];
const pct = (value, digits=2) => `${value >= 0 ? '+' : ''}${Number(value).toFixed(digits)}%`;
const money = value => new Intl.NumberFormat('en-US', {style:'currency', currency:'USD',maximumFractionDigits:0}).format(value);
function setBusy(busy) {
  $('run').disabled = busy; $('demo').disabled = busy;
  $('run').setAttribute('aria-busy', String(busy));
  $('run').querySelector('.button-label').textContent = busy ? 'Running backtest…' : 'Run backtest';
}
function fieldError(name, message) {
  fields.forEach(id => $(id).removeAttribute('aria-invalid'));
  const node=$(name); node.setAttribute('aria-invalid','true');
  $('form-error').textContent=message; $('form-error').hidden=false;
  if (node.closest('details')) node.closest('details').open=true;
  node.focus();
}
function values() { return Object.fromEntries(fields.map(id => [id,$(id).value.trim()])); }
function check(v) {
  if (!/^[A-Za-z0-9][A-Za-z0-9.\-^=]{0,14}$/.test(v.ticker)) return ['ticker','Enter a valid ticker, such as AAPL.'];
  if (!v.start) return ['start','Choose a start date.'];
  if (!v.end || v.start >= v.end) return ['end','Choose an end date after the start date.'];
  for (const k of ['short','long']) if (!/^\d+(\s*,\s*\d+)*$/.test(v[k])) return [k,'Enter positive whole numbers separated by commas.'];
  const a=v.short.split(',').map(Number), b=v.long.split(',').map(Number);
  if (a.length>5 || b.length>5 || Math.min(...a,...b)<1 || Math.max(...a,...b)>500 || Math.max(...a)>=Math.min(...b)) return ['short','Use up to five windows per field, between 1 and 500 days. All short windows must be smaller than the long windows.'];
  for (const [k,low,high,integer] of [['train',30,2000,true],['test',5,500,true],['cash',100,100000000,false],['fee',0,500,false],['spread',0,500,false],['slippage',0,500,false]]) {
    const n=Number(v[k]); if (!v[k] || !Number.isFinite(n) || n<low || n>high || (integer && !Number.isInteger(n))) return [k,`Enter ${integer?'a whole number':'a number'} from ${low} to ${high}.`];
  }
  return null;
}
function svgElement(name, attributes, text) { const node=document.createElementNS('http://www.w3.org/2000/svg',name); for (const [k,v] of Object.entries(attributes)) node.setAttribute(k,v); if(text!==undefined) node.textContent=text; return node; }
function renderChart(rows, initial) {
  const svg=$('chart'); svg.replaceChildren(svgElement('title',{id:'chart-title'},'Portfolio value over time'),svgElement('desc',{id:'chart-description'},`Walk-forward strategy ${money(rows.at(-1).equity)}, buy and hold ${money(rows.at(-1).benchmark)} at the end of the test.`));
  const w=800,h=260,left=68,right=8,top=15,bottom=15;
  const all=rows.flatMap(r=>[r.equity,r.benchmark]).concat(initial); let lo=Math.min(...all),hi=Math.max(...all),pad=(hi-lo)*.08 || initial*.05; lo-=pad;hi+=pad;
  const x=i=>left+(w-left-right)*(rows.length===1?0:i/(rows.length-1));
  const y=v=>top+(h-top-bottom)*(hi-v)/(hi-lo);
  for(let i=0;i<=4;i++){let value=hi-(hi-lo)*i/4, yy=y(value);svg.append(svgElement('line',{x1:left,y1:yy,x2:w-right,y2:yy,stroke:'#35504d','stroke-width':'1'}),svgElement('text',{x:left-10,y:yy+4,'text-anchor':'end',fill:'#adc2b8','font-size':'11','font-family':'monospace'},money(value)));}
  for(let i=0;i<=4;i++){let xx=left+(w-left-right)*i/4;svg.append(svgElement('line',{x1:xx,y1:top,x2:xx,y2:h-bottom,stroke:'#243b3b','stroke-width':'1'}));}
  for (const [key,color] of [['benchmark','#91cbd0'],['equity','#dcbf8b']]) {
    let points=rows.map((r,i)=>`${x(i).toFixed(1)},${y(r[key]).toFixed(1)}`).join(' ');
    svg.append(svgElement('polyline',{points,fill:'none',stroke:color,'stroke-width':'2.2','stroke-linejoin':'round'}));
  }
}
function addCell(row,text) { const cell=document.createElement('td');cell.textContent=text;row.append(cell); }
function render(data) {
  const s=data.summary, a=s.aggregate, rows=data.chart;
  $('asset-name').textContent=data.ticker;
  $('asset-pill').textContent=data.demo?'FICTIONAL EXAMPLE':'STOCK';
  $('run-period').textContent=`${s.out_of_sample_start} to ${s.out_of_sample_end} · ${rows.length} trading days · ${s.fold_count} test periods`;
  $('strategy-return').textContent=pct(a.strategy_return_pct); $('benchmark-return').textContent=pct(a.benchmark_return_pct); $('drawdown').textContent=Number(a.strategy_max_drawdown_pct).toFixed(2)+'%';
  $('download').href=`/api/report/${data.id}`;
  document.querySelector('.chart-heading h3').textContent=`Growth of ${money(s.initial_cash)}`;
  $('chart-note').textContent='Continuous account value after modeled trading costs.';
  $('chart-start').textContent=rows[0].date; $('chart-end').textContent=rows.at(-1).date;
  renderChart(rows,s.initial_cash);
  $('fold-explainer').textContent=`Every ${s.test_observations_per_fold} trading days, select a strategy using the prior ${s.train_observations_per_fold} trading days.`;
  const tbody=$('folds');tbody.replaceChildren();
  data.folds.forEach(f=>{const tr=document.createElement('tr');addCell(tr,`${f.test_start} – ${f.test_end}${f.partial_test?' *':''}`);addCell(tr,`${f.selected_short} / ${f.selected_long}`);addCell(tr,pct(f.strategy_return_pct));tbody.append(tr)});
  if(data.folds.some(f=>f.partial_test)) $('fold-explainer').textContent+=' * Final period is shorter.';
  const container=$('regimes');container.replaceChildren();
  const key=document.createElement('div');key.className='regime-key';key.textContent='Strategy / Buy & hold';container.append(key);
  s.regime_analysis.groups.forEach(g=>{const item=document.createElement('div');item.className='regime-row';const label=document.createElement('span');label.textContent=`${g.regime} · ${g.days} days`;const one=document.createElement('span');one.className='values';one.textContent=pct(g.strategy_mean_daily_pct,3);const two=document.createElement('span');two.className='benchmark';two.textContent=pct(g.benchmark_mean_daily_pct,3);item.append(label,one,two);container.append(item)});
  $('empty').hidden=true; $('output').hidden=false; $('run-badge').textContent='BACKTEST COMPLETE';
}
async function submit(demo=false) {
  const v=values();
  if (demo) Object.assign(v,{ticker:'AAPL',start:'2021-01-04',end:'2025-01-01'});
  const error=check(v);if(error){fieldError(...error);return;}
  fields.forEach(id=>$(id).removeAttribute('aria-invalid'));$('form-error').hidden=true;
  setBusy(true);$('notice').classList.remove('error-notice');$('notice').textContent=demo?'Loading fictional example prices and preparing the report…':'Loading historical prices, testing strategies, and preparing the report…';
  const controller=new AbortController(), timer=setTimeout(()=>controller.abort(),90000);
  try {
    const response=await fetch('/api/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...v,demo}),signal:controller.signal});
    const data=await response.json();if(!response.ok)throw new Error(data.error || 'The backtest could not be completed.');
    render(data);$('notice').textContent=demo?'Showing a fictional example, not real market prices. Results include modeled trading costs.':'Backtest complete. Results include modeled trading costs.';
  } catch(error) {
    $('notice').classList.add('error-notice');$('notice').textContent=error.name==='AbortError'?'The request timed out. Try a shorter period or try again.':error.message==='Failed to fetch'?'Could not connect to the research server. Check that it is running and try again.':error.message;
  } finally { clearTimeout(timer);setBusy(false); }
}
form.addEventListener('submit',event=>{event.preventDefault();if(!$('run').disabled)submit(event.submitter?.id === 'demo')});
form.addEventListener('input',()=>{if (!$('output').hidden && !$('run').disabled) $('notice').textContent='Settings changed. Results and report show the last completed backtest.';});
