# Who keeps the spread? Dashboard

An interactive tour of our Kalshi market-making research (Team Bad Fills Only,
CUNY Tech Prep). It introduces the spread through a Kalshi screenshot and a pair of trades
from a 15-minute Bitcoin market we recorded.

**Live site:** [kalshi.samst.xyz](https://kalshi.samst.xyz) (hosted via GitHub Pages)

| Tab | What it shows |
|---|---|
| The research | A complete account of the Bitcoin example, the study and what the trading simulation showed |
| The markets | Compare estimated gains across series, then inspect one series over time and see how fees and price changes affected it |
| Predicting losses | Why the informed-trading signal fell short and how the model compared with simpler rules |
| The simulation | Recorded and simulated trades compared over eight days, with alternative queue positions and delays |
| Data & methodology | Collection, quote checks, the chronological split, limits and proposed weekly tests |

Markets are shown by readable name (`market_names.py`); each market's Kalshi
code is kept next to it so anyone can look it up.

## Files

```
kalshi-dashboard/
├── index.html            static GitHub Pages entry point
├── style.css             editorial stylesheet
├── app.js                client-side data loader & interactive Plotly.js charts
├── CNAME                 custom domain for GitHub Pages (kalshi.samst.xyz)
├── .nojekyll             serve static files directly on GitHub Pages
├── data/                 prepared research data (CSV & JSON)
├── assets/               editorial.css (for Streamlit) and the Kalshi screenshot
├── streamlit_app.py      original Streamlit + Plotly version
├── prepare_data.py       results/  ->  data/*.csv, *.json   (run after results change)
├── build_example.py      one raw daily file  ->  the Bitcoin example
├── market_names.py       Kalshi code -> readable name and market type
└── requirements.txt
```

The static site loads its data directly from `data/` and its screenshot from `assets/`.
It never needs a Python server or raw recordings. Every number traces back to a file in `results/`.

## Run it locally

Serve the repository over any static HTTP server (needed so browser `fetch()` can read `data/`):

```sh
python3 -m http.server 8000
```

Then open [http://localhost:8000](http://localhost:8000).

## Deploy on GitHub Pages

1. Push this repository to GitHub (`sams222/kalshi-dashboard`).
2. In the repository's **Settings → Pages**, set **Source** to **Deploy from a branch**, select **`main`**, and set the folder to **`/ (root)`**.
3. The root `CNAME` (`kalshi.samst.xyz`) and `.nojekyll` files are already included.

## Refresh the numbers

The prepared data is included; no API keys or raw recordings are needed to run
the site. To refresh it, regenerate `results/` in the research repository, then
pass that directory explicitly:

```sh
python prepare_data.py --results /path/to/Kalshi-Liquidity-Project/results
```

To rebuild the Bitcoin example (needs the Nov 3 raw file from the
[kalshi-data releases](https://github.com/sams222/kalshi-data/releases)):

```sh
gh release download data-2026-11-03 --repo sams222/kalshi-data --pattern "*.jsonl.zst"
pip install zstandard
python build_example.py 2026-11-03.jsonl.zst
```
