"""Mac-ready Olist pipeline. Run from any directory. Raw CSVs are required unless --demo."""
import argparse
import hashlib
import html
import json
import sqlite3
from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs
ROOT=Path(__file__).resolve().parents[1]
TABLES=['customers','orders','order_items','order_payments','order_reviews','products','sellers','geolocation','category_translation']
ALIASES={'orders':{'order_purchase_timestamp':'purchase_ts','order_approved_at':'approved_ts','order_delivered_carrier_date':'carrier_ts','order_delivered_customer_date':'delivered_ts','order_estimated_delivery_date':'estimated_ts'},'order_reviews':{'review_creation_date':'review_creation_ts','review_answer_timestamp':'review_answer_ts'},'products':{'product_category_name':'category_pt','product_weight_g':'weight_g','product_length_cm':'length_cm','product_height_cm':'height_cm','product_width_cm':'width_cm','product_photos_qty':'photos_qty'}}
NUM={'order_items':['order_item_id','price','freight_value'],'order_payments':['payment_sequential','payment_installments','payment_value'],'order_reviews':['review_score'],'products':['weight_g','length_cm','height_cm','width_cm','photos_qty']}
DATE={'orders':['purchase_ts','approved_ts','carrier_ts','delivered_ts','estimated_ts'],'order_reviews':['review_creation_ts','review_answer_ts']}
def file_for(raw,t):
    return raw/('product_category_name_translation.csv' if t=='category_translation' else f'olist_{t}_dataset.csv')
def typed(f,t):
    f=f.rename(columns=ALIASES.get(t,{})).copy()
    for c in NUM.get(t,[]):
        f[c]=pd.to_numeric(f[c],errors='coerce')
    for c in DATE.get(t,[]):
        f[c]=pd.to_datetime(f[c],errors='coerce').dt.strftime('%Y-%m-%d %H:%M:%S')
    return f

def run(raw,out,demo=False):
    missing=[file_for(raw,t).name for t in TABLES if not file_for(raw,t).is_file()]
    if missing:
        raise SystemExit('Missing CSVs: '+', '.join(missing)+'\nPlace all nine CSVs in data/raw/ or run --demo.')
    out.mkdir(parents=True,exist_ok=True)
    db=out/'olist.sqlite'
    tmp=out/'olist.build.sqlite'
    tmp.unlink(missing_ok=True)
    con=sqlite3.connect(tmp)
    frames={}
    inventory=[]
    for t in TABLES:
        p=file_for(raw,t)
        f=pd.read_csv(p,dtype=str,keep_default_na=False).replace(r'^\s*$',None,regex=True)
        f.to_sql('stg_'+t,con,index=False,if_exists='replace',chunksize=10000)
        inventory.append({'table':t,'rows':len(f),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
        if t in set(ALIASES)|set(NUM):
            v=typed(f,t)
            v.to_sql('stg_v_'+t,con,index=False,if_exists='replace',chunksize=10000)
            frames[t]=v
        elif t!='geolocation':
            frames[t]=f
    for tab,key in [('v_orders','order_id'),('v_order_items','order_id'),('v_order_items','product_id'),('v_order_payments','order_id'),('v_order_reviews','order_id'),('v_products','product_id'),('customers','customer_id'),('sellers','seller_id'),('category_translation','product_category_name')]:
        con.execute(f'CREATE INDEX idx_{tab}_{key} ON stg_{tab}({key})')
    checks=json.loads((ROOT/'mac/sql/checks.json').read_text())
    dq=[]
    for c in checks:
        n=con.execute(c['query']).fetchone()[0]
        den=con.execute(c['denominator']).fetchone()[0]
        dq.append({**{k:v for k,v in c.items() if k not in ('query','denominator')},'issues':n,'rows_checked':den,'issue_pct':100*n/den if den else None,'status':('NOT_APPLICABLE' if not den else 'FAIL' if n else 'PASS')})
    dq=pd.DataFrame(dq)
    dq.to_sql('dq_issues',con,index=False)
    dq.to_csv(out/'data_quality.csv',index=False)
    con.executescript((ROOT/'mac/sql/model.sql').read_text())
    q=lambda s:pd.read_sql_query(s,con)
    reports={n:q('SELECT * FROM '+n) for n in ['monthly_sales','category_performance','delivery_vs_review','delivery_by_state','delivery_stages','customer_rfm','retention_cohort']}
    for n,f in reports.items():
        f.to_csv(out/(n+'.csv'),index=False)
    k=q('SELECT SUM(CASE WHEN is_valid_sale=1 THEN revenue_cents ELSE 0 END) cents,SUM(is_valid_sale) orders,COUNT(is_late) assessed,100.0*(1-AVG(is_late)) on_time,AVG(review_score) avg_review FROM fact_orders').iloc[0]
    r=q('SELECT COUNT(*) customers,SUM(frequency>1) repeat_customers FROM customer_rfm').iloc[0]
    cents=int(k.cents)
    count=int(k.orders)
    aov=cents/100/count if count else None
    # Independent pandas calculation from typed raw CSV data, not the reporting views.
    o=frames['orders'].dropna(subset=['order_id','purchase_ts']).sort_values('purchase_ts',kind='stable').drop_duplicates('order_id')
    i=frames['order_items'].drop_duplicates(['order_id','order_item_id'])
    i=i[i.order_item_id.notna() & (i.price>0) & (i.freight_value>=0)]
    x=i.merge(o[['order_id','order_status']],on='order_id')
    x=x[x.order_status.notna() & ~x.order_status.isin(['canceled','unavailable'])]
    pc=int((x.price*100).round().sum())
    pn=x.order_id.nunique()
    mc=round(reports['monthly_sales'].revenue.sum()*100)
    mn=int(reports['monthly_sales'].orders.sum())
    reconcile=pd.DataFrame([['Revenue (BRL)',cents/100,pc/100,mc/100,cents==pc==mc],['Orders',count,pn,mn,count==pn==mn],['AOV',aov,pc/100/pn if pn else None,mc/100/mn if mn else None,cents==pc==mc and count==pn==mn]],columns=['metric','sql','pandas_raw','monthly_export','pass'])
    reconcile.to_csv(out/'reconciliation.csv',index=False)
    assert reconcile['pass'].all(), 'Reconciliation failed; inspect reconciliation.csv'
    metrics={'source':'SYNTHETIC DEMO' if demo else 'Olist public dataset','revenue_brl':cents/100,'orders':count,'aov_brl':aov,'assessed_deliveries':int(k.assessed),'on_time_pct':None if pd.isna(k.on_time) else float(k.on_time),'avg_review':None if pd.isna(k.avg_review) else float(k.avg_review),'customers':int(r.customers),'repeat_customer_pct':float(100*r.repeat_customers/r.customers) if r.customers else None,'dq_failed':int((dq.status=='FAIL').sum()),'dq_checks':len(dq),'reconciliation_pass':True}
    (out/'key_numbers.json').write_text(json.dumps(metrics,indent=2))
    pd.DataFrame(inventory).to_csv(out/'source_inventory.csv',index=False)
    dashboard(out,reports,dq,metrics,reconcile)
    insights(out,reports,dq,metrics)
    con.close()
    tmp.replace(db)
    print('Completed:',out,metrics)

def dashboard(out,r,dq,k,rec):
    def plot(f):
        f.update_layout(template='plotly_white',height=350,margin=dict(l=45,r=25,t=55,b=45),font=dict(family='Arial',size=12,color='#333333'),paper_bgcolor='white',plot_bgcolor='white',colorway=['#42658a','#8a959f','#b7c0c8','#525b64'],title_font=dict(size=15,color='#222222'),legend=dict(orientation='h',y=-0.25))
        for idx, trace in enumerate(f.data):
            color = ['#42658a','#8a959f','#b7c0c8','#525b64'][idx % 4]
            if trace.type == 'bar':
                trace.update(marker_color=color)
            elif trace.type == 'scatter':
                trace.update(line_color=color,marker_color=color)
        f.update_xaxes(showgrid=False,showline=True,linecolor='#c9cdd1',automargin=True)
        f.update_yaxes(gridcolor='#e7e9eb',zeroline=False,automargin=True)
        return f.to_html(full_html=False,include_plotlyjs=False,config={'displaylogo':False,'responsive':True,'modeBarButtonsToRemove':['lasso2d','select2d']})
    def fmt(x):
        return 'N/A' if x is None else f'{x:,.2f}' if isinstance(x,float) else f'{x:,}'
    def cards(keys):
        return '<div class="metrics">'+''.join(f'<div class="metric"><small>{html.escape(label)}</small><b>{fmt(k[key])}</b></div>' for label,key in keys)+'</div>'
    m=r['monthly_sales']
    c=r['category_performance'].sort_values('revenue',ascending=False).head(10).copy()
    c['category']=c['category'].str.replace('_',' ').str.title()
    d=r['delivery_vs_review']
    st=r['delivery_by_state'].sort_values('delivered_orders',ascending=False).head(15)
    rf=r['customer_rfm'].groupby('segment',as_index=False).agg(customers=('customer_key','count'),revenue=('monetary','sum'))
    co=r['retention_cohort'].pivot(index='cohort',columns='months_since_first',values='retention_pct')
    sections=[cards([('Revenue · BRL','revenue_brl'),('Valid orders','orders'),('AOV · BRL','aov_brl'),('On-time %','on_time_pct')])+plot(px.line(m,x='year_month',y='revenue',markers=True,title='Monthly sales'))+plot(px.bar(c,x='revenue',y='category',orientation='h',title='Top categories by revenue').update_yaxes(autorange='reversed'))+m.round(2).to_html(index=False),cards([('Assessable deliveries','assessed_deliveries'),('On-time %','on_time_pct'),('Mean review','avg_review')])+plot(px.bar(d,x='delivery',y='avg_review',title='Review score by delivery performance',range_y=[0,5]))+plot(px.bar(st,x='state',y='late_pct',title='Late delivery % by state',hover_data=['delivered_orders']))+plot(px.bar(c,x='category',y='bad_review_pct',title='Low-review share: top revenue categories',hover_data=['reviewed_orders']))+r['delivery_stages'].round(2).to_html(index=False),cards([('Known customers','customers'),('Repeat customer %','repeat_customer_pct')])+plot(go.Figure(go.Heatmap(z=co.values,x=co.columns,y=co.index,zmin=0,zmax=100,colorscale=[[0,'#f4f5f6'],[1,'#42658a']],hoverongaps=False)).update_layout(title='Cohort retention · %'))+plot(px.bar(rf,x='segment',y='customers',title='RFM segment sizes')),cards([('Checks','dq_checks'),('Failed checks','dq_failed')])+plot(px.bar(dq[dq.issues>0],x='id',y='issues',color='severity',title='Checks with issues'))+rec.to_html(index=False)+dq[['id','name','severity','issues','rows_checked','status','action']].to_html(index=False)]
    titles=['Executive summary','Delivery & satisfaction','Customer analysis','Data quality']
    tabs=''.join(f'<button onclick="show({i})">{t}</button>' for i,t in enumerate(titles))
    body=''.join(f'<section id="p{i}" style="display:{"block" if i==0 else "none"}"><h2>{t}</h2>{s}</section>' for i,(t,s) in enumerate(zip(titles,sections)))
    (out/'dashboard.html').write_text(f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Olist | BI dashboard</title><style>body{{font:14px Arial,sans-serif;color:#252525;background:white;margin:0;line-height:1.55}}header,main{{max-width:1050px;margin:auto;padding:0 28px}}header{{padding-top:32px;padding-bottom:16px}}h1{{font-size:25px;font-weight:600;letter-spacing:-.4px;margin:0 0 7px}}header p{{margin:0;color:#666;font-size:13px}}nav{{display:flex;flex-wrap:wrap;border-bottom:1px solid #d5d8db;gap:24px;margin-bottom:24px}}button{{padding:10px 0;border:0;border-bottom:2px solid transparent;background:none;color:#555;font:inherit;cursor:pointer}}button.active{{border-bottom-color:#42658a;color:#243f60;font-weight:bold}}button:focus-visible{{outline:2px solid #42658a;outline-offset:3px}}h2{{font-size:19px;font-weight:600;margin:0 0 16px}}.metrics{{display:flex;flex-wrap:wrap;gap:24px 44px;padding:12px 0 18px;border-top:1px solid #d5d8db;border-bottom:1px solid #d5d8db;margin-bottom:20px}}.metric{{min-width:145px}}small{{display:block;color:#666;font-size:12px}}b{{display:block;font-size:23px;font-weight:600;margin-top:3px;font-variant-numeric:tabular-nums}}.plotly-graph-div{{margin:12px 0 24px}}table{{border-collapse:collapse;width:100%;font-size:12px;margin:16px 0 24px}}th,td{{padding:8px;text-align:left;border-bottom:1px solid #ddd;vertical-align:top}}th{{background:#f2f3f4;font-weight:600}}section{{overflow-x:auto}}main>p{{color:#666;font-size:12px;border-top:1px solid #ddd;padding:12px 0 24px}}@media(max-width:600px){{header,main{{padding-left:16px;padding-right:16px}}nav{{gap:12px}}.metrics{{gap:12px 22px}}}}</style><script>{get_plotlyjs()}</script><header><h1>Olist: Sales and Delivery Analysis</h1><p>Source: {html.escape(k['source'])} | Amounts in BRL</p></header><main><nav>{tabs}</nav>{body}<p>Revenue excludes freight. Reviews are associations, not causal evidence. Last months may be incomplete.</p></main><script>function show(i){{document.querySelectorAll('nav button').forEach((b,j)=>{{b.classList.toggle('active',i===j);b.setAttribute('aria-pressed',String(i===j));}});document.querySelectorAll('section').forEach((s,j)=>s.style.display=i===j?'block':'none');document.querySelectorAll('#p'+i+' .plotly-graph-div').forEach(e=>Plotly.Plots.resize(e));}} show(0);</script></html>''',encoding='utf-8')

def fmt_metric(value):
    return 'N/A' if value is None else f'{value:,.2f}'

def insights(out,r,dq,k):
    d=r['delivery_vs_review']
    c=r['category_performance'].sort_values('revenue',ascending=False)
    top=c.iloc[0] if len(c) else None
    lines=[f"# Insights and recommendations — {k['source']}",f"Revenue: {k['revenue_brl']:,.2f} BRL; valid orders: {k['orders']:,}; AOV: {fmt_metric(k['aov_brl'])}; on-time delivery: {fmt_metric(k['on_time_pct'])}%; repeat customer rate: {fmt_metric(k['repeat_customer_pct'])}%.","## Findings and proposed follow-ups"]
    if top is not None:
        lines.append(f"- Top category: {top.category} ({top.revenue:,.2f} BRL). Compare customer satisfaction and contribution before allocating promotional resources.")
    for row in d.itertuples():
        lines.append(f"- {row.delivery}: {row.orders} assessed orders; mean review {row.avg_review:.2f}; low-review share {row.bad_review_pct:.2f}%. Compare delivery stages and seller mix; association is not causation.")
    lines.extend([f"- {k['dq_failed']} of {k['dq_checks']} checks found issues. Prioritize high-severity issues and investigate the underlying records.","- Review repeat-purchase cohorts after allowing equal observation windows. No returns table exists; low review scores are not a return rate.","- SQL, independently computed pandas totals and monthly exports reconciled. Power BI/Excel are not part of this automated reconciliation."])
    if 'DEMO' in k['source']:
        lines.append('\n**Synthetic test only. Do not report these numbers as real Olist findings.**')
    (out/'insights.md').write_text('\n\n'.join(lines))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--demo',action='store_true')
    p.add_argument('--raw',type=Path)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    run(a.raw or (ROOT/'mac/demo/raw' if a.demo else ROOT/'data/raw'),a.out or (ROOT/'mac/demo/results' if a.demo else ROOT/'results'),a.demo)
