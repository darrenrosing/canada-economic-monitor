# Canada Economic Monitor 🍁

**Research question:** How is Canada's economy performing, and how do recent trends relate to the Canadian dollar?

Interactive Streamlit dashboard for an International Finance class. Live-data indicators use official primary/original publications and APIs. The project has no hardcoded latest economic values.

## Six indicators (2000+ for annual series, 2005+ for daily sources)

| Chart | Official publisher / API | Series ID | Unit / frequency |
|---|---|---|---|
| Real GDP growth | World Bank World Development Indicators | NY.GDP.MKTP.KD.ZG | Annual growth %, annual |
| CPI inflation | World Bank World Development Indicators | FP.CPI.TOTL.ZG | Annual growth %, annual |
| Unemployment | World Bank (ILO modeled estimate) | SL.UEM.TOTL.ZS | % labor force, annual |
| USD/CAD | Bank of Canada Valet | FXUSDCAD | Canadian dollars for 1 U.S. dollar, business daily |
| Overnight policy interest rate | Bank of Canada Valet | V39079 | Annual %, business daily |
| Canadian 10-year government bond yield | Bank of Canada Valet | BD.CDN.10YR.DQ.YLD | Annual %, business daily |

A rise in **USD/CAD** means a *weaker* Canadian dollar, because more CAD are required to buy USD 1. The charts use underlying sources' date stamps. Annual GDP and CPI growth are supplied as growth rates by WDI, not calculated here; no rebasing. Rates and the FX quote are shown as published. Annual employment and GDP observations must not be misrepresented as monthly.

## Running locally

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Run a scheduled-style refresh manually:

```bash
python app.py --refresh
```

This saves `data/*.csv`, `data/refresh_status.json` and reports errors. The app can also retrieve new readings in the browser automatically on visits (cached for one hour). Clicking **Refresh sources now** clears the cache and fetches again.

## Configuring real automatic refresh

The `.github/workflows/daily-refresh.yml` GitHub Actions workflow runs every day at 13:19 UTC (GitHub schedule is best-effort, not guaranteed to run at the precise minute). It runs `python app.py --refresh`, writes latest successfully downloaded series to `data/`, records each series' last successful refresh and latest observation date separately, preserves the previously good file if a fetch fails, commits any changes, and saves a `refresh-log.txt` artifact in the repo. It can also be triggered manually from **Actions → Refresh Canada economic data → Run workflow**. Make sure **Settings → Actions → General → Workflow permissions** allows **Read and write permissions** if commits receive HTTP 403. Some new repositories may require an initial workflow-activation or manual run. Streamlit Community Cloud automatically redeploys when committed data changes.

For verification, take a screenshot of a successful Actions run and copy part of its `refresh-log.txt`. A successful request does **not** require a new economic release.

## Data audit

The app includes each series' latest reported value, latest observation date, units, source URL, and scheduled-refresh timestamps in a downloadable audit table. Cross-check one observation **per each of the six series** with the corresponding official source page or API. The dashboard does not claim that annually reported numbers reflect current-month conditions.

## Reliability

If an API is temporarily unavailable, the app loads its latest successfully saved `data/*.csv` series, if available. If no live data and no saved data are available, it reports the series as unavailable rather than inventing values. All fetched date stamps are handled explicitly. The GitHub Action saves fresh snapshots independently of page views.

## AI creation prompt

> Build a polished Streamlit Canada Economic Monitor for an International Finance class. Include six indicators: World Bank WDI GDP growth (NY.GDP.MKTP.KD.ZG), CPI inflation (FP.CPI.TOTL.ZG), ILO-modeled unemployment (SL.UEM.TOTL.ZS); and Bank of Canada Valet daily USD/CAD (FXUSDCAD), overnight policy rate (V39079), and 10-year benchmark bond yield (BD.CDN.10YR.DQ.YLD). Show units, frequency, source links, latest observation dates, and explicit CAD per USD exchange quotation. Distinguish annual growth rates from levels. Display last successful data refresh separately from observation dates. Include refresh button, API caching, reliable fallback to saved snapshots, downloadable audit data, and an automated daily GitHub Actions scheduled data refresh with log. Never fabricate missing values; make errors visible. Deliver app.py, requirements.txt, README.md and a working GitHub Actions workflow.
