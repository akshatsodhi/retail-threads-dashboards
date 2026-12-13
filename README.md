# Retail Threads: Understanding Clothing Sales and Customer Behaviour

Interactive Streamlit dashboard and data-preparation pipeline for an MSc Data Science data visualisation project (Chennai Mathematical Institute).
Akshat Sodhi, MDS202605. This is the continuation of the Component 1 proposal and uses its colour palette.

## Dataset
Kaggle *Multiclass Clothing Sales Dataset*: 100,000 records, 20 columns (product, customer, price, sales, stock, rating and return fields).
There is no date, transaction ID, customer ID or currency, so the project contains no time series, unique-customer counts or currency units.
The original file is stored unchanged in `data/clothing_sales_raw.csv`.

## What the project found (short version)
- 500 extreme records create the strong raw correlations (price vs quantity r = 0.55, price vs cost 0.62, frequency vs quantity 0.68). Without them all are about 0.
- Category, brand, season, customer type, age group, payment method, discount, stock and rating do not separate sales or purchase behaviour.
- Total_Sales cannot be reproduced from price, quantity and discount; Sales_Category does not follow Total_Sales.
- Details: `reports/findings.md`, `reports/data_cleaning_report.md`.

## Folder structure
```
retail_threads/
├── app.py                    Streamlit dashboard (5 pages)
├── preprocess.py             Reproducible cleaning pipeline
├── data_cleaning.ipynb       Executed notebook: audit, decisions, EDA
├── data/
│   ├── clothing_sales_raw.csv        original, unchanged
│   ├── clothing_sales_cleaned.csv    cleaned analytical dataset (generated)
│   ├── cleaning_stats.json           numbers shown on the Data Quality page (generated)
│   └── cleaning_log.csv              one row per cleaning decision (generated)
├── utils/
│   ├── data_utils.py         loading, filters, statistics helpers
│   └── charts.py             Plotly figure builders
├── reports/                  data_cleaning_report.md, findings.md, video_script.md
├── .streamlit/config.toml    light theme with the project palette
├── requirements.txt
└── README.md
```

## Installation
Python 3.10 or newer is required (developed and tested on Python 3.12, Streamlit 1.68, Plotly 7.2, pandas 3).
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```
Dependencies: streamlit, pandas, numpy, plotly, scipy. matplotlib, seaborn, nbformat, nbconvert and ipykernel are needed only to re-run the notebook.

## Reproduce the cleaning
```bash
python preprocess.py
```
This reads `data/clothing_sales_raw.csv` and regenerates the three files marked "generated" above. To re-execute the notebook as well:
```bash
jupyter nbconvert --to notebook --execute --inplace data_cleaning.ipynb
```

## Run the dashboard
```bash
streamlit run app.py
```
Pages: Executive Overview, Pricing and Sales, Customer Behaviour, Inventory and Returns, Data Quality and Methodology.
Sidebar filters cover category, brand, season, gender, customer type, age, selling price and discount. "Observation set" switches between all valid records and typical records (flagged extremes excluded). "Reset filters" restores the defaults. Range filters apply only once narrowed, so records with a missing value are not dropped silently.

## Upload to GitHub
1. Create an empty repository on github.com (no README).
2. In the project folder:
```bash
git init
git add .
git commit -m "Retail Threads dashboard"
git branch -M main
git remote add origin https://github.com/<your-username>/<repo-name>.git
git push -u origin main
```
The cleaned CSV is about 37 MB and the raw CSV about 21 MB; both are under GitHub's 100 MB per-file limit (GitHub warns above 50 MB). If you would rather keep the repository small, delete `clothing_sales_cleaned.csv` and `cleaning_stats.json` from the commit and add a build step that runs `python preprocess.py` first; the app needs those files to exist.

## Deploy on Streamlit Community Cloud
1. Sign in at share.streamlit.io with GitHub.
2. Choose "Create app", pick the repository, branch `main` and main file `app.py`.
3. Click Deploy. Dependencies are installed from `requirements.txt`.

The dashboard has **not** been deployed by this project's author yet; no public URL exists until you complete the steps above.

## Testing performed
Executed in a Linux container with Streamlit's `AppTest` harness and a live server health check:
- `python preprocess.py` and the notebook run end to end without errors; the cleaned CSV, stats and log are regenerated.
- All five pages ran without exceptions under: default filters, typical-records mode, an empty selection (warning shown, Data Quality page still works), Reset filters, and a very small selection.
- KPI cards were compared with direct pandas calculations for the default view and a filtered view (match).
- Insight text was spot-checked against the data.

Not performed: browser-based visual review (no browser was available), clicking the download buttons, and a public deployment. Please look through each page in a browser before recording the video.

## Known limitations
- The dataset appears synthetic (uniform and independent variables, perfectly balanced categories, product names repeated across categories), so findings describe this file, not real retail behaviour.
- No time, customer or currency information. Records are not unique customers.
- Total_Sales and Sales_Category are not reconcilable with other columns; calculated sales values are estimates.
- The 500 extreme records are flagged, not judged to be errors.
- Associations only; nothing here shows causation.
