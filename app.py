"""Canada Economic Monitor: live official-source data + reproducible snapshots.
Run locally: streamlit run app.py
Refresh from command line (for GitHub Actions): python app.py --refresh
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / 'data'
DATA_DIR.mkdir(exist_ok=True)
UA = {'User-Agent': 'CanadaEconomicMonitor/1.0 (academic project; public-data-only)', 'Accept': 'application/json'}

INDICATORS = [
    {'key':'gdp', 'title':'Real GDP growth', 'source':'World Bank, World Development Indicators (national accounts)', 'code':'NY.GDP.MKTP.KD.ZG', 'unit':'Annual % change', 'frequency':'Annual', 'url':'https://data.worldbank.org/indicator/NY.GDP.MKTP.KD.ZG?locations=CA', 'description':'World Bank real GDP growth series (year-over-year percentage growth in constant-price GDP).'},
    {'key':'inflation','title':'Consumer price inflation', 'source':'World Bank, World Development Indicators (national CPI data)', 'code':'FP.CPI.TOTL.ZG', 'unit':'Annual % change', 'frequency':'Annual', 'url':'https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG?locations=CA', 'description':'Annual percentage change in the consumer price index as supplied by WDI; not monthly year-over-year CPI.'},
    {'key':'unemployment','title':'Unemployment rate', 'source':'World Bank, World Development Indicators (ILO modeled estimate)', 'code':'SL.UEM.TOTL.ZS', 'unit':'% of total labor force', 'frequency':'Annual', 'url':'https://data.worldbank.org/indicator/SL.UEM.TOTL.ZS?locations=CA', 'description':'Annual unemployment rate; ILO-modeled estimate may differ from the national monthly household survey.'},
    {'key':'fx','title':'USD/CAD exchange rate', 'source':'Bank of Canada (Valet API)', 'code':'FXUSDCAD', 'unit':'CAD per 1 USD', 'frequency':'Business daily', 'url':'https://www.bankofcanada.ca/rates/exchange/daily-exchange-rates/', 'description':'Quotation convention: Canadian dollars needed to buy one U.S. dollar. A higher number = weaker Canadian dollar. Bank of Canada daily indicative rate.'},
    {'key':'policy','title':'Bank of Canada policy rate', 'source':'Bank of Canada (Valet API)', 'code':'V39079', 'unit':'% per year', 'frequency':'Business daily (target level)', 'url':'https://www.bankofcanada.ca/core-functions/monetary-policy/key-interest-rate/', 'description':'Target for the overnight rate. Daily observations repeat between monetary-policy decisions.'},
    {'key':'bond','title':'Canadian 10-year government bond yield', 'source':'Bank of Canada (Valet API)', 'code':'BD.CDN.10YR.DQ.YLD', 'unit':'% per year', 'frequency':'Business daily', 'url':'https://www.bankofcanada.ca/rates/interest-rates/canadian-bonds/', 'description':'Benchmark Government of Canada 10-year bond yield, nominal annual rate.'},
]

def get_json(url: str):
    response = requests.get(url, timeout=35, headers=UA)
    response.raise_for_status()
    return response.json()

def fetch_one(spec: dict) -> pd.DataFrame:
    code = spec['code']
    if spec['key'] in {'gdp','inflation','unemployment'}:
        url = f'https://api.worldbank.org/v2/country/CAN/indicator/{code}?format=json&per_page=150&date=2000:2035'
        payload = get_json(url)
        if not isinstance(payload,list) or len(payload)<2 or not isinstance(payload[1],list):
            raise ValueError(f'World Bank returned unexpected shape for {code}: {str(payload)[:250]}')
        rows = [{'date':f"{entry['date']}-01-01", 'value':float(entry['value'])} for entry in payload[1] if entry.get('value') is not None and str(entry.get('date','')).isdigit()]
    else:
        url = f'https://www.bankofcanada.ca/valet/observations/{code}/json?start_date=2005-01-01'
        payload = get_json(url)
        rows = []
        for item in payload.get('observations',[]):
            value = item.get(code)
            if isinstance(value,dict) and value.get('v') not in (None,''):
                rows.append({'date':item['d'],'value':float(value['v'])})
    df = pd.DataFrame(rows,columns=['date','value'])
    if df.empty: raise ValueError(f'No observations returned for {code}')
    df['date'] = pd.to_datetime(df['date'],errors='raise')
    df['value'] = pd.to_numeric(df['value'],errors='raise')
    df = df.dropna().drop_duplicates('date',keep='last').sort_values('date')
    if df.empty: raise ValueError(f'No valid observations for {code}')
    return df

def read_snapshot(key: str):
    path = DATA_DIR / f'{key}.csv'
    if not path.exists(): return None
    df = pd.read_csv(path,parse_dates=['date'])
    if df.empty: return None
    return df.sort_values('date')

def load_meta() -> dict:
    path = DATA_DIR/'refresh_status.json'
    try: return json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError): return {}

def save_snapshot(key: str, df: pd.DataFrame):
    df.to_csv(DATA_DIR/f'{key}.csv',index=False,date_format='%Y-%m-%d',float_format='%.10f')

def refresh_all() -> dict:
    """Fetch each series independently; retain last successful snapshot on failures."""
    status = load_meta()
    series = status.get('series',{})
    errors = []
    updated = []
    now = datetime.now(timezone.utc).isoformat(timespec='seconds')
    for spec in INDICATORS:
        key = spec['key']
        try:
            df = fetch_one(spec)
            save_snapshot(key,df)
            series[key] = {'last_successful_refresh_utc':now,'latest_observation_date':df['date'].max().strftime('%Y-%m-%d'),'count':len(df),'source_url':spec['url']}
            updated.append(key)
        except Exception as exc:
            errors.append(f'{key}: {type(exc).__name__}: {str(exc)[:200]}')
    status.update({'last_attempt_utc':now,'last_attempt_errors':errors,'series':series,'success_count_last_attempt':len(updated)})
    if len(updated)==len(INDICATORS):
        status['last_full_success_utc']=now
    (DATA_DIR/'refresh_status.json').write_text(json.dumps(status,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    return status

if __name__=='__main__' and '--refresh' in sys.argv:
    result=refresh_all()
    print(json.dumps(result,indent=2))
    # Partial source outages should not erase previously saved values; still report failure to workflow.
    sys.exit(0 if result.get('success_count_last_attempt',0)==len(INDICATORS) else 1)

if __name__ != '__main__' or '--refresh' not in sys.argv:
    import streamlit as st
    import plotly.express as px
    st.set_page_config(page_title='Canada Economic Monitor',page_icon='🍁',layout='wide')
    st.markdown('''<style>
    .block-container {padding-top:1.6rem;max-width:1250px}
    h1,h2,h3 {letter-spacing:-.025em}
    div[data-testid="stMetric"] {border:1px solid #d5dae2;border-radius:14px;padding:12px 15px}
    </style>''',unsafe_allow_html=True)
    st.title('🍁 Canada Economic Monitor')
    st.caption('A data-driven view of Canadian growth, inflation, jobs, the Canadian dollar, and interest rates | World Bank + Bank of Canada')
    st.markdown('**Research question:** How is Canada’s economy performing, and how do recent trends relate to the Canadian dollar?')
    st.info('Three indicators are **annual** (GDP, inflation, unemployment); three are **business-daily** (USD/CAD, policy rate, 10-year bond yield). Different release schedules are normal. The dashboard does not forecast exchange rates.')

    @st.cache_data(ttl=3600,show_spinner=False)
    def cached_live(key: str):
        spec=next(x for x in INDICATORS if x['key']==key)
        return fetch_one(spec)

    with st.sidebar:
        st.header('Controls')
        start_year=st.slider('Start year',2000,2025,2014)
        live_enabled=st.toggle('Check live data on opening',value=True,help='On visits, check the sources once per hour. Scheduled GitHub Actions separately saves daily snapshots.')
        if st.button('↻ Refresh sources now',type='primary',use_container_width=True):
            cached_live.clear()
            st.session_state['force_live']=True
        st.markdown('**FX convention:** CAD per 1 USD. An increase means CAD depreciation.')
        st.markdown('**Source links:** [Bank of Canada](https://www.bankofcanada.ca/valet/docs) · [World Bank WDI](https://data.worldbank.org/country/canada)')
    meta=load_meta()
    last_full=meta.get('last_full_success_utc')
    left,right=st.columns(2)
    left.caption(f"Last successful **scheduled full refresh (UTC):** {last_full or 'No scheduled snapshot yet'}")
    right.caption(f"Last scheduled attempt (UTC): {meta.get('last_attempt_utc','Not yet attempted')}")
    if meta.get('last_attempt_errors'):
        with st.expander('Scheduled refresh warnings'):
            for err in meta['last_attempt_errors']: st.warning(err)

    loaded={}
    provenance={}
    for spec in INDICATORS:
        key=spec['key']
        df=None
        if live_enabled or st.session_state.get('force_live'):
            try:
                df=cached_live(key)
                provenance[key]='Live API response (hourly cache)'
            except Exception:
                pass
        if df is None:
            df=read_snapshot(key)
            provenance[key]='Saved scheduled snapshot' if df is not None else 'Unavailable'
        loaded[key]=df
    st.session_state['force_live']=False
    working=[s for s in INDICATORS if loaded[s['key']] is not None]
    if not working:
        st.error('No source data could be retrieved. Check network connectivity and see README instructions for scheduled refresh. No values have been fabricated.')
        st.stop()
    cols=st.columns(3)
    for i,spec in enumerate(INDICATORS):
        df=loaded[spec['key']]
        if df is None:continue
        last=df.iloc[-1]
        suffix=' CAD' if spec['key']=='fx' else '%' 
        cols[i%3].metric(spec['title'],f"{last['value']:,.3f}{suffix}",help=f"Latest observation {last['date'].date()}. {spec['unit']}.")
    st.divider()
    st.subheader('The six indicators')
    graphcols=st.columns(2)
    for idx,spec in enumerate(INDICATORS):
        with graphcols[idx%2]:
            st.markdown(f"#### {idx+1}. {spec['title']}")
            df=loaded[spec['key']]
            if df is None:
                st.warning(f"No data for {spec['title']} from the original source or saved snapshot.")
                continue
            sub=df[df['date'].dt.year>=start_year]
            if sub.empty:
                st.warning('No observations in selected period.')
                continue
            fig=px.line(sub,x='date',y='value',labels={'date':'Observation date','value':spec['unit']})
            fig.update_traces(line={'color':'#bc3548','width':2.5})
            fig.update_layout(margin=dict(l=6,r=6,t=10,b=10),height=295,showlegend=False,hovermode='x unified')
            st.plotly_chart(fig,use_container_width=True,config={'displaylogo':False})
            st.caption(f"**Latest observation:** {df['date'].max().date()} · **Unit:** {spec['unit']} · **Frequency:** {spec['frequency']} · **Source:** [{spec['source']}]({spec['url']}) · **Loaded from:** {provenance[spec['key']]}")
            with st.expander('Definition and transformation'):
                st.write(spec['description'])
                if spec['key'] in {'gdp','inflation'}: st.write('The provider supplies a calculated annual percentage growth rate. No additional growth-rate transformation is applied by this dashboard.')
                else: st.write('The series is displayed in the original units without rebasing or other transformation.')
    st.divider()
    st.subheader('Verify observations and download the data')
    st.write('Each series can be checked against its linked official source. The last successful refresh timestamp is separate from the most recent economic observation. A successful refresh can return unchanged data when no new releases have occurred.')
    audit=[]
    for spec in INDICATORS:
        df=loaded[spec['key']]
        if df is None:continue
        row=df.iloc[-1]
        saved=meta.get('series',{}).get(spec['key'],{})
        audit.append({'indicator':spec['title'],'code':spec['code'],'latest_observation_date':str(row['date'].date()),'latest_value':float(row['value']),'units':spec['unit'],'frequency':spec['frequency'],'source':spec['source'],'source_url':spec['url'],'loaded_from':provenance[spec['key']],'last_successful_scheduled_refresh_utc':saved.get('last_successful_refresh_utc','Not yet scheduled')})
    audit_df=pd.DataFrame(audit)
    st.dataframe(audit_df,use_container_width=True,hide_index=True)
    st.download_button('Download audit table (CSV)',audit_df.to_csv(index=False).encode('utf-8'),'canada_audit_table.csv','text/csv')
    dataset=[]
    for spec in INDICATORS:
        df=loaded[spec['key']]
        if df is None:continue
        t=df.copy();t['indicator']=spec['title'];t['code']=spec['code'];t['units']=spec['unit'];t['source_url']=spec['url'];dataset.append(t)
    if dataset:
        st.download_button('Download full historical dataset (CSV)',pd.concat(dataset,ignore_index=True).to_csv(index=False).encode('utf-8'),'canada_economic_history.csv','text/csv')
    st.caption('Source notes: World Bank WDI publishes annual macroeconomic indicators based on national and international statistics. Bank of Canada Valet supplies daily financial market and policy data. All reported observation dates are source dates rather than website-access dates.')
