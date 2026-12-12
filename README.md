# Who keeps the spread? Dashboard

An interactive tour of our Kalshi market-making research (Team Bad Fills Only,
CUNY Tech Prep). It introduces the spread through a Kalshi screenshot and a pair of trades
from a 15-minute Bitcoin market we recorded.

**Live app:** _add the streamlit.app link here after deploying_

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
├── streamlit_app.py      the app (Streamlit + Plotly)
├── prepare_data.py       results/  ->  data/*.csv, *.json   (run after results change)
├── build_example.py      one raw daily file  ->  the Bitcoin example
├── market_names.py       Kalshi code -> readable name and market type
├── data/                 prepared research data (about 4 MB)
├── assets/               editorial.css and the Kalshi market screenshot
├── requirements.txt
└── .streamlit/config.toml
```

The app loads its data from `data/` and its styling and screenshot from `assets/`. It never needs the raw
recordings. Every number traces back to a file in `results/`.

## Run it locally

```sh
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run streamlit_app.py
```

## Refresh the numbers

The prepared data is included; no API keys or raw recordings are needed to run
the app. To refresh it, regenerate `results/` in the research repository, then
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

## Deploy on Streamlit Community Cloud (free)

1. Push this repository to GitHub.
2. Go to [share.streamlit.io](https://share.streamlit.io), sign in with GitHub, and choose **Create app → Deploy a public app from GitHub**.
3. Pick `sams222/kalshi-dashboard`, branch `main`, and set **Main file path** to `streamlit_app.py`.
4. Under **Advanced settings**, choose Python 3.12 or 3.13.
5. Optional: pick a custom subdomain, such as `kalshi-spread`, so the link reads `https://kalshi-spread.streamlit.app`.
6. Click **Deploy**. The first build takes a few minutes; later pushes redeploy automatically.

Community Cloud installs the root `requirements.txt`. The root
`.streamlit/config.toml` supplies the theme. No app secrets are required.

Then put the live link at the top of this README.
