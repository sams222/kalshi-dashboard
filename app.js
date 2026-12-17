/* Who keeps the spread? — Static GitHub Pages port of streamlit_app.py */
(() => {
  "use strict";

  const REPO_URL = "https://github.com/sams222/Kalshi-Liquidity-Project";
  const DATA_URL = "https://github.com/sams222/kalshi-data/releases";

  const BLUE = "#235b70";
  const ORANGE = "#ae4c2c";
  const AQUA = "#71855b";
  const GREY = "#c6c9c8";
  const GREY_DARK = "#656b6b";
  const GOOD = BLUE;
  const BAD = ORANGE;
  const INK = "#20201e";
  const INK_2 = "#565956";
  const GRID = "#e6e6e2";
  const AXIS = "#a4a6a2";

  const STRATEGY_COLOURS = {
    "Naive (join best)": BLUE,
    "Avellaneda-Stoikov": ORANGE,
    "Model-guided": AQUA,
  };
  const HORIZONS = { "5 seconds": 5, "30 seconds": 30, "5 minutes": 300 };
  const WINDOW_ORDER = ["train", "holdout", "fresh"];
  const GROUP_ORDER = [
    "Crypto, 15-minute",
    "Commodities and FX",
    "Weather",
    "Crypto, long-dated",
    "Politics and companies",
    "Other",
  ];
  const STRATEGY_NAMES = [
    ["naive", "Match the best prices"],
    ["avellaneda_stoikov", "Adjust for inventory"],
    ["model_guided", "Follow the model"],
  ];
  const WINDOW_NAMES = {
    train: "Training, Oct 13 – Nov 6",
    holdout: "Validation + test, Nov 7–22",
    fresh: "New data, Nov 23 – Dec 2",
    full: "Oct 13 – Nov 22",
  };

  const TABS = ["research", "markets", "prediction", "simulation", "methods"];
  const renderedTabs = new Set();
  let D = null;

  // ------------------------------------------------------------------ helpers
  function esc(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function cents(v, digits = 2, sign = true) {
    const num = Number(v);
    const absStr = Math.abs(num).toFixed(digits);
    if (!sign) return (num < 0 ? "−" : "") + absStr + "¢";
    const prefix = num < 0 ? "−" : "+";
    return prefix + absStr + "¢";
  }

  function dollars(v) {
    const num = Number(v);
    const prefix = num < 0 ? "−$" : "+$";
    return prefix + Math.round(Math.abs(num)).toLocaleString("en-US");
  }

  function interval(lo, hi) {
    return `${cents(lo)} to ${cents(hi)}`;
  }

  function fmtInt(n) {
    return Math.round(Number(n)).toLocaleString("en-US");
  }

  function fmtNum(n, digits = 2) {
    return Number(n).toLocaleString("en-US", {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
  }

  function fmtDollarExact(n) {
    const num = Number(n);
    const abs = Math.abs(num).toLocaleString("en-US", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
    return (num < 0 ? "−$" : "$") + abs;
  }

  function parseCSV(text) {
    const rows = [];
    let row = [];
    let field = "";
    let inQuotes = false;
    for (let i = 0; i < text.length; i++) {
      const ch = text[i];
      if (inQuotes) {
        if (ch === '"') {
          if (text[i + 1] === '"') {
            field += '"';
            i++;
          } else {
            inQuotes = false;
          }
        } else {
          field += ch;
        }
      } else if (ch === '"') {
        inQuotes = true;
      } else if (ch === ",") {
        row.push(field);
        field = "";
      } else if (ch === "\n") {
        row.push(field);
        rows.push(row);
        row = [];
        field = "";
      } else if (ch !== "\r") {
        field += ch;
      }
    }
    if (field.length > 0 || row.length > 0) {
      row.push(field);
      rows.push(row);
    }
    if (!rows.length) return [];
    const header = rows[0];
    const out = [];
    for (let r = 1; r < rows.length; r++) {
      const vals = rows[r];
      if (vals.length === 1 && vals[0] === "") continue;
      const obj = {};
      for (let c = 0; c < header.length; c++) {
        const raw = vals[c] ?? "";
        if (raw === "True") obj[header[c]] = true;
        else if (raw === "False") obj[header[c]] = false;
        else if (raw !== "" && !Number.isNaN(Number(raw))) obj[header[c]] = Number(raw);
        else obj[header[c]] = raw;
      }
      out.push(obj);
    }
    return out;
  }

  async function fetchCSV(name) {
    const res = await fetch(`data/${name}.csv`);
    if (!res.ok) throw new Error(`Failed to load data/${name}.csv (${res.status})`);
    return parseCSV(await res.text());
  }

  async function fetchJSON(name) {
    const res = await fetch(`data/${name}.json`);
    if (!res.ok) throw new Error(`Failed to load data/${name}.json (${res.status})`);
    return res.json();
  }

  async function loadAllData() {
    const csvNames = [
      "periods",
      "markets",
      "daily",
      "model_curve",
      "model_rmse",
      "pin_tests",
      "pin_scatter",
      "backtest_scenarios",
      "backtest_per_market",
      "example_path",
    ];
    const jsonNames = [
      "meta",
      "model_summary",
      "pin_summary",
      "example_events",
      "example_trades_summary",
    ];
    const [csvs, jsons] = await Promise.all([
      Promise.all(csvNames.map(fetchCSV)),
      Promise.all(jsonNames.map(fetchJSON)),
    ]);
    const data = {};
    csvNames.forEach((n, i) => {
      data[n] = csvs[i];
    });
    jsonNames.forEach((n, i) => {
      data[n] = jsons[i];
    });
    return data;
  }

  // ------------------------------------------------------------------ Plotly helper
  function vlineShape(x, color = AXIS, dash = "solid") {
    return {
      type: "line",
      xref: "x",
      yref: "paper",
      x0: x,
      x1: x,
      y0: 0,
      y1: 1,
      layer: "below",
      line: { color, width: 1.5, dash },
    };
  }

  function hlineShape(y, color = AXIS, dash = "solid") {
    return {
      type: "line",
      xref: "paper",
      yref: "y",
      x0: 0,
      x1: 1,
      y0: y,
      y1: y,
      layer: "below",
      line: { color, width: 1.5, dash },
    };
  }

  function lineAnnotation(x, text, position = "top", color = INK_2) {
    const isTop = position.includes("top");
    const isRight = position.includes("right");
    return {
      x,
      y: isTop ? 1 : 0,
      xref: "x",
      yref: "paper",
      text,
      showarrow: false,
      xanchor: isRight ? "left" : "center",
      yanchor: isTop ? "bottom" : "top",
      xshift: isRight ? 4 : 0,
      font: { color, size: 12 },
    };
  }

  function renderPlot(container, traces, opts = {}) {
    const {
      height = 380,
      xtitle = null,
      ytitle = null,
      legend = false,
      xaxis = {},
      yaxis = {},
      layout = {},
    } = opts;

    const fullLayout = {
      height,
      margin: { l: 8, r: 12, t: 24, b: 8, ...(layout.margin || {}) },
      paper_bgcolor: "#ffffff",
      plot_bgcolor: "#ffffff",
      font: { family: "Arial, Helvetica, sans-serif", color: INK_2, size: 12 },
      showlegend: legend,
      legend: { orientation: "h", yanchor: "bottom", y: 1.04, x: 0, title: { text: "" } },
      hoverlabel: { bgcolor: "#ffffff", font: { color: INK }, bordercolor: GREY },
      xaxis: {
        title: xtitle ? { text: xtitle } : undefined,
        showgrid: false,
        zerolinecolor: AXIS,
        ticks: "",
        ticklabelstandoff: 6,
        automargin: true,
        ...xaxis,
      },
      yaxis: {
        title: ytitle ? { text: ytitle } : undefined,
        gridcolor: GRID,
        zerolinecolor: AXIS,
        ticks: "",
        ticklabelstandoff: 5,
        automargin: true,
        ...yaxis,
      },
      ...layout,
    };
    if (layout.margin) {
      fullLayout.margin = { l: 8, r: 12, t: 24, b: 8, ...layout.margin };
    }
    return Plotly.react(container, traces, fullLayout, {
      displayModeBar: false,
      responsive: true,
    });
  }

  function resizeChartsIn(root) {
    if (!window.Plotly) return;
    root.querySelectorAll(".js-plotly-plot").forEach((el) => {
      if (el.offsetParent !== null) {
        Plotly.Plots.resize(el);
      }
    });
  }

  // ------------------------------------------------------------------ UI builders
  function comparisonHTML(title, headings, rows) {
    const cols = headings.map((h) => `<th scope="col">${esc(h)}</th>`).join("");
    const body = rows
      .map(([name, ...vals]) => {
        const tds = vals.map((v) => `<td>${esc(v)}</td>`).join("");
        return `<tr><th scope="row">${esc(name)}</th>${tds}</tr>`;
      })
      .join("");
    return `<table class="comparison"><caption>${esc(title)}</caption><thead><tr>${cols}</tr></thead><tbody>${body}</tbody></table>`;
  }

  function showTestResultsHTML() {
    const ms = D.model_summary;
    const real = ms.real_makers_net_cw_c;
    const mainCase = new Map(
      D.backtest_scenarios
        .filter((r) => r.scenario_order === 1)
        .map((r) => [r.strategy_key, r])
    );
    const rows = [["Observed · Existing makers", cents(real), "Unknown"]];
    for (const [key, name] of STRATEGY_NAMES) {
      const row = mainCase.get(key);
      rows.push([`Simulated · ${name}`, cents(row.net_edge_c), dollars(row.net_pnl_usd)]);
    }
    return `
      ${comparisonHTML("Recorded and simulated trades, Nov. 15–22", ["Trades", "Per contract after 30s", "Eight-day total"], rows)}
      <p class="caption">
        Both measures include fees. The first compares each trade with the midpoint 30 seconds later,
        weighting larger trades more heavily. The dollar total values remaining contracts at settlement
        or at the last available midpoint. Public trades don’t reveal individual makers’ holdings or total profits.
      </p>
    `;
  }

  function createSegmentedControl(options, defaultVal, onChange) {
    const wrap = document.createElement("div");
    wrap.className = "segmented";
    wrap.setAttribute("role", "group");
    options.forEach((opt) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "seg-btn";
      btn.textContent = opt;
      btn.setAttribute("aria-pressed", opt === defaultVal ? "true" : "false");
      btn.addEventListener("click", () => {
        wrap.querySelectorAll(".seg-btn").forEach((b) => b.setAttribute("aria-pressed", "false"));
        btn.setAttribute("aria-pressed", "true");
        onChange(opt);
      });
      wrap.appendChild(btn);
    });
    return wrap;
  }

  function createMultiSelect(allOptions, selectedSet, onChange) {
    const root = document.createElement("div");
    root.className = "multiselect";

    const trigger = document.createElement("button");
    trigger.type = "button";
    trigger.className = "multiselect-trigger";
    trigger.setAttribute("aria-expanded", "false");

    const menu = document.createElement("div");
    menu.className = "multiselect-menu";
    menu.hidden = true;

    const actions = document.createElement("div");
    actions.className = "multiselect-actions";
    const selectAllBtn = document.createElement("button");
    selectAllBtn.type = "button";
    selectAllBtn.textContent = "Select all";
    const clearBtn = document.createElement("button");
    clearBtn.type = "button";
    clearBtn.textContent = "Clear";
    actions.append(selectAllBtn, clearBtn);
    menu.appendChild(actions);

    const checkboxes = new Map();
    allOptions.forEach((opt) => {
      const label = document.createElement("label");
      label.className = "multiselect-option";
      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.checked = selectedSet.has(opt);
      cb.addEventListener("change", () => {
        if (cb.checked) selectedSet.add(opt);
        else selectedSet.delete(opt);
        syncTrigger();
        onChange();
      });
      const span = document.createElement("span");
      span.textContent = opt;
      label.append(cb, span);
      menu.appendChild(label);
      checkboxes.set(opt, cb);
    });

    selectAllBtn.addEventListener("click", () => {
      allOptions.forEach((o) => {
        selectedSet.add(o);
        checkboxes.get(o).checked = true;
      });
      syncTrigger();
      onChange();
    });

    clearBtn.addEventListener("click", () => {
      selectedSet.clear();
      allOptions.forEach((o) => {
        checkboxes.get(o).checked = false;
      });
      syncTrigger();
      onChange();
    });

    function syncTrigger() {
      trigger.innerHTML = "";
      if (selectedSet.size === 0) {
        const ph = document.createElement("span");
        ph.className = "multiselect-placeholder";
        ph.textContent = "Choose market types…";
        trigger.appendChild(ph);
      } else {
        allOptions
          .filter((o) => selectedSet.has(o))
          .forEach((o) => {
            const chip = document.createElement("span");
            chip.className = "multiselect-chip";
            chip.textContent = o;
            trigger.appendChild(chip);
          });
      }
    }

    trigger.addEventListener("click", (e) => {
      e.stopPropagation();
      const willOpen = menu.hidden;
      menu.hidden = !willOpen;
      trigger.setAttribute("aria-expanded", String(willOpen));
    });

    menu.addEventListener("click", (e) => e.stopPropagation());
    document.addEventListener("click", () => {
      if (!menu.hidden) {
        menu.hidden = true;
        trigger.setAttribute("aria-expanded", "false");
      }
    });

    syncTrigger();
    root.append(trigger, menu);
    return root;
  }

  function renderSortableTable(container, columns, rows, initialSort = null) {
    let sortCol = initialSort ? initialSort.key : null;
    let sortDir = initialSort ? initialSort.dir : -1;

    function draw() {
      const sorted = [...rows];
      if (sortCol !== null) {
        sorted.sort((a, b) => {
          const av = a[sortCol];
          const bv = b[sortCol];
          if (typeof av === "number" && typeof bv === "number") return (av - bv) * sortDir;
          return String(av).localeCompare(String(bv)) * sortDir;
        });
      }

      const thead = columns
        .map((c) => {
          const arrow = sortCol === c.key ? (sortDir === 1 ? " ▲" : " ▼") : "";
          const cls = [c.num ? "num" : "", "sortable"].filter(Boolean).join(" ");
          return `<th scope="col" class="${cls}" data-key="${esc(c.key)}">${esc(c.label)}${arrow}</th>`;
        })
        .join("");

      const tbody = sorted
        .map((r) => {
          const tds = columns
            .map((c) => {
              const val = c.format ? c.format(r[c.key], r) : r[c.key];
              return `<td class="${c.num ? "num" : ""}">${esc(val)}</td>`;
            })
            .join("");
          return `<tr>${tds}</tr>`;
        })
        .join("");

      container.innerHTML = `<div class="table-scroll"><table class="data-table"><thead><tr>${thead}</tr></thead><tbody>${tbody}</tbody></table></div>`;
      container.querySelectorAll("th[data-key]").forEach((th) => {
        th.addEventListener("click", () => {
          const k = th.dataset.key;
          if (sortCol === k) sortDir = -sortDir;
          else {
            sortCol = k;
            const colDef = columns.find((c) => c.key === k);
            sortDir = colDef && colDef.num ? -1 : 1;
          }
          draw();
        });
      });
    }

    draw();
  }

  // ------------------------------------------------------------------ Tab 1: The research
  function renderResearchTab(panel) {
    const META = D.meta;
    const ex = D.example_events;
    const events = Object.fromEntries(ex.events.map((e) => [e.slug, e]));
    const after = events.picked;
    const calm = events.calm;
    const equivalent = Math.round(Math.abs(after.maker_kept_c / calm.maker_kept_c) / 10) * 10;
    const tsSummary = D.example_trades_summary;

    const ms = D.model_summary;
    const modelRule = ms.rules["Markout model"];
    const spreadRule = ms.rules["Widest spread first"];
    const real = ms.real_makers_net_cw_c;
    const naiveScen = new Map(
      D.backtest_scenarios
        .filter((r) => r.strategy_key === "naive")
        .map((r) => [r.scenario_order, r])
    );

    panel.innerHTML = `
      <div class="cols-opening">
        <article class="opening-copy">
          <h2>The two-cent spread</h2>
          <p>Will Bitcoin finish the next 15 minutes above a target price? On Kalshi, you can trade
          the answer. The winning contract pays $1. The other pays nothing.</p>
          <p>Imagine a market maker offers to buy a “yes” contract for <b>49¢</b> and sell it for
          <b>51¢</b>. If both orders trade, the maker earns the two-cent gap, or <em>spread</em>,
          before fees.</p>
          <p>But what if someone sells to the maker at 49¢ just as the price starts to fall?</p>
        </article>
        <figure class="photo-figure">
          <img src="assets/kalshi-bitcoin.jpg" alt="Screenshot of a 15-minute Bitcoin market on Kalshi showing Up at 98.4 cents and Down at 1.7 cents.">
          <figcaption>A 15-minute Bitcoin market on Kalshi. With three minutes left, “Up” cost 98.4¢ and “Down” cost 1.7¢. Screenshot from Kalshi, Dec. 11, 2026, at 11:27 a.m. ET.</figcaption>
        </figure>
      </div>

      <h2 class="chapter">A half-cent gain, then a 56-cent loss</h2>
      <div class="prose">
        <p>In a different Bitcoin market on November 3, a buyer paid 56¢ at 11:33 a.m. The midpoint between
        the best buy and sell prices was 55.5¢. Thirty seconds later it was back at 55.5¢. The maker kept half a cent.
        Less than ten minutes later, sellers filled every buy order at 64¢. Within 30 seconds,
        the midpoint had fallen to just over 8¢.</p>
      </div>

      <div class="chart-block">
        <div class="figure-title">The midpoint fell from 64.5¢ to 8.35¢ in 30 seconds</div>
        <div class="chart-canvas" id="chart-example-path"></div>
        <p class="caption">
          Nov. 3, 2026 · The line tracks the midpoint of the “yes” contract. The shaded band spans the best bid and ask.
          We recorded ${fmtInt(ex.trades)} trades in this market, ${esc(ex.ticker)}. All times Eastern.
        </p>
      </div>

      <div class="prose">
        <p>The maker who bought at 64¢ was down <b>${Math.abs(after.maker_kept_c).toFixed(2)}¢ per contract</b>.
        One loss that size cancels out roughly <b>${fmtInt(equivalent)} half-cent gains</b>.
        That’s the risk of <em>adverse selection</em>. Someone eager to sell at your price may have spotted
        a change you haven’t seen yet.</p>
      </div>

      <details class="expander" id="exp-trade-detail">
        <summary>How we calculated the gain and loss on each trade</summary>
        <div class="expander-body">
          <div class="prose" style="margin-bottom: 0.9rem;">
            <p>The <b>order book</b> lists waiting offers to buy (bids) and sell (asks).
            Compare the trade price with the midpoint 30 seconds later to see what the maker kept before fees.</p>
          </div>
          <div class="control-group" style="max-width: 440px;">
            <span class="control-label">Look inside the order book at</span>
            <div id="ctrl-moment"></div>
          </div>
          <div class="cols-3-2">
            <div>
              <div class="figure-title">The five best bids and asks before the trade</div>
              <div class="chart-canvas" id="chart-order-book"></div>
            </div>
            <div id="trade-ledger-panel"></div>
          </div>
          <div class="prose" style="margin-top: 1rem;">
            <p>Of the ${fmtInt(tsSummary.n_trades)} trades we could follow for 30 seconds,
            ${Math.round(tsSummary.negative_share * 100)}% went against the maker. Giving each trade equal weight,
            the average result was ${cents(tsSummary.mean_maker_kept_c)} per contract before fees.</p>
          </div>
        </div>
      </details>

      <h2 class="chapter">What did makers keep across all markets?</h2>
      <div class="prose">
        <p>To see how often that happened, we recorded <b>${(META.trades / 1e6).toFixed(2)} million trades over
        ${META.daily_files} days</b>. We rebuilt the list of buy and sell orders one update at a time.
        Our best prices matched Kalshi’s own quotes in ${(META.feed_matches / META.feed_checks * 100).toFixed(1)}% of checks.</p>
        <p>We measured the change in the midpoint after each trade, called the <em>markout</em>.
        Subtracting the move against the maker and the estimated fee from the spread captured gives us
        the <em>net edge</em>. We averaged that amount across contracts, so a 100-contract trade counted
        ten times as much as a 10-contract trade.</p>
      </div>

      <div class="chart-block">
        <div class="figure-title">The estimated gain changed sign twice</div>
        <div class="chart-canvas" id="chart-period-estimates"></div>
        <p class="caption">
          Recorded trades · Estimated cents per contract after 30 seconds and fees.
          Each line shows a 95% confidence interval. All three cross zero, so each period is consistent with a gain or a loss.
        </p>
      </div>

      <h2 class="chapter">Could we spot the costly trades in advance?</h2>
      <div class="prose">
        <p>Markets that appeared to have more informed traders initially showed smaller losses to price moves.
        That pattern reversed on later data. We also tested a more direct approach. Could a model use the
        buy and sell orders visible at the time to pick trades more successfully than a simple rule?</p>
        <p>Each approach picked <b>${fmtInt(ms.trades_kept)} trades</b> from November 15–22.
        The model’s picks averaged <b>${cents(modelRule.edge_c)}</b> per trade before fees. Taking the widest spreads
        averaged <b>${cents(spreadRule.edge_c)}</b>. The difference was too small to distinguish reliably
        with eight days of data.</p>
      </div>

      <h2 class="chapter">A promising trade can go to someone else</h2>
      <div class="prose">
        <p>A list of past trades tells us what prices people accepted. It can’t tell us whether they would
        have traded with us. An order already waiting at the same price usually goes first.
        That place in line is called <em>queue position</em>.</p>
        <p>We replayed the same eight days with our own orders joining the line after a tenth of a second.
        We tried matching the best prices, adjusting them as our holdings changed, and letting the model
        decide when to quote. All three approaches lost money.</p>
      </div>

      ${showTestResultsHTML()}

      <div class="prose" style="margin-top: 1rem;">
        <p>On recorded trades, makers kept an estimated <b>${cents(real)}</b> per contract after 30 seconds.
        Matching the best prices in the simulation gave us <b>${cents(naiveScen.get(1).net_edge_c)}</b>.
        Both estimates cover the same dates, but our simulated orders caught a different mix of trades.</p>
        <p>Changing only our assumption about the queue moved that strategy’s eight-day result
        from <b>${dollars(naiveScen.get(0).net_pnl_usd)}</b> when we were last in line to
        <b>${dollars(naiveScen.get(2).net_pnl_usd)}</b> when every trade at our price reached us.
        The public data can’t tell us exactly where our orders would have stood.</p>
      </div>

      <h2 class="chapter">What the spread leaves out</h2>
      <div class="prose">
        <p>A wide spread helped us find trades that looked profitable afterward. Earning it required getting
        those particular trades. A small order could be gone before it reached us, while a wave of selling
        could reach us just as the price fell. In this test, none of our strategies overcame that problem
        under our main assumptions. A longer test on new weeks would show how often the result holds.</p>
      </div>
    `;

    // Path chart
    const path = D.example_path;
    const pathTraces = [
      {
        x: path.map((r) => r.second),
        y: path.map((r) => r.ask * 100),
        mode: "lines",
        line: { width: 0 },
        hoverinfo: "skip",
        showlegend: false,
      },
      {
        x: path.map((r) => r.second),
        y: path.map((r) => r.bid * 100),
        mode: "lines",
        line: { width: 0 },
        fill: "tonexty",
        fillcolor: "rgba(35,91,112,.19)",
        hoverinfo: "skip",
        showlegend: false,
      },
      {
        x: path.map((r) => r.second),
        y: path.map((r) => r.mid * 100),
        customdata: path.map((r) => r.time_et),
        mode: "lines",
        line: { color: BLUE, width: 2 },
        name: "Midpoint",
        hovertemplate: "%{customdata} ET<br>Midpoint %{y:.1f}¢<extra></extra>",
      },
    ];
    const annotations = [];
    for (const [slug, colour, label] of [
      ["calm", INK, "Calm trade"],
      ["picked", ORANGE, "Sell-off"],
    ]) {
      const ev = events[slug];
      const y = ev.price * 100;
      pathTraces.push({
        x: [ev.second],
        y: [y],
        mode: "markers",
        marker: { size: 11, color: colour, line: { color: "white", width: 1.5 } },
        hovertemplate: `${label}, ${ev.time_et} ET<br>Price ${y.toFixed(0)}¢<extra></extra>`,
      });
      annotations.push({
        x: ev.second,
        y,
        text: `<b>${label}</b><br>${ev.time_et}`,
        showarrow: true,
        ax: 0,
        ay: -72,
        arrowhead: 0,
        arrowcolor: colour,
        font: { color: colour, size: 12 },
        bgcolor: "white",
        borderpad: 3,
      });
    }
    pathTraces.push({
      x: [after.second, after.second + 30],
      y: [after.price * 100, after.mid_30s * 100],
      mode: "lines+markers",
      line: { color: ORANGE, dash: "dot", width: 2 },
      marker: { size: [0, 8], color: ORANGE },
      hovertemplate: [
        "Trade price: %{y:.0f}¢<extra></extra>",
        "Midpoint after 30 seconds: %{y:.2f}¢<extra></extra>",
      ],
    });
    renderPlot(panel.querySelector("#chart-example-path"), pathTraces, {
      height: 350,
      xaxis: {
        range: [0, 900],
        tickvals: [0, 300, 600, 900],
        ticktext: ["11:30 a.m.", "11:35", "11:40", "11:45"],
      },
      yaxis: { range: [0, 100], dtick: 20, ticksuffix: "¢" },
      layout: { annotations, margin: { r: 26 } },
    });

    // Order book interactive inside expander
    let currentMoment = "Calm trade, 11:33:39";
    function drawTradeDetail() {
      const e = currentMoment.startsWith("Calm") ? events.calm : events.picked;
      const bids = e.depth.bids.slice(0, 5);
      const asks = e.depth.asks.slice(0, 5);
      const order = [...bids.map((b) => b[0]), ...asks.map((a) => a[0])]
        .sort((a, b) => a - b)
        .map((p) => `${(p * 100).toFixed(0)}¢`);

      renderPlot(
        panel.querySelector("#chart-order-book"),
        [
          {
            y: asks.map((a) => `${(a[0] * 100).toFixed(0)}¢`),
            x: asks.map((a) => a[1]),
            orientation: "h",
            type: "bar",
            marker: { color: ORANGE },
            name: "Asks: offers to sell YES",
            hovertemplate: "ask %{y}: %{x:,.0f} contracts<extra></extra>",
          },
          {
            y: bids.map((b) => `${(b[0] * 100).toFixed(0)}¢`),
            x: bids.map((b) => b[1]),
            orientation: "h",
            type: "bar",
            marker: { color: BLUE },
            name: "Bids: offers to buy YES",
            hovertemplate: "bid %{y}: %{x:,.0f} contracts<extra></extra>",
          },
        ],
        {
          height: 340,
          xtitle: "Contracts at each price",
          legend: true,
          yaxis: { categoryorder: "array", categoryarray: order },
        }
      );

      const sweep = e.same_millisecond
        .map((s) => `${fmtInt(s.count)} contracts at ${(s.price * 100).toFixed(0)}¢`)
        .join(" and ");
      const action = e.taker_buys_yes ? "A buyer took" : "Traders sold";
      const adverseStr = e.adverse_move_c ? cents(-e.adverse_move_c) : "0.00¢";
      panel.querySelector("#trade-ledger-panel").innerHTML = `
        <div class="figure-title">The trade at ${esc(e.time_et)} ET</div>
        <div class="prose" style="margin-top: 0.45rem;">
          <p style="font-size: 16px;">${action} <b>${esc(sweep)}</b>. The calculation follows the maker at <b>${(e.price * 100).toFixed(0)}¢</b>.</p>
        </div>
        <table class="ledger">
          <tbody>
            <tr><th>Midpoint before the trade</th><td>${(e.mid_before * 100).toFixed(2)}¢</td></tr>
            <tr><th>Midpoint 30 seconds later</th><td>${(e.mid_30s * 100).toFixed(2)}¢</td></tr>
            <tr><th>Spread captured</th><td>${esc(cents(e.spread_captured_c))}</td></tr>
            <tr><th>Effect of the price move</th><td>${esc(adverseStr)}</td></tr>
          </tbody>
          <tfoot>
            <tr><th>Maker’s return per contract, before fees</th><td>${esc(cents(e.maker_kept_c))}</td></tr>
          </tfoot>
        </table>
      `;
    }

    panel.querySelector("#ctrl-moment").appendChild(
      createSegmentedControl(
        ["Calm trade, 11:33:39", "Picked-off trade, 11:43:01"],
        currentMoment,
        (val) => {
          currentMoment = val;
          drawTradeDetail();
        }
      )
    );
    const expTrade = panel.querySelector("#exp-trade-detail");
    expTrade.addEventListener("toggle", () => {
      if (expTrade.open) {
        drawTradeDetail();
        resizeChartsIn(expTrade);
      }
    });

    // Period estimates chart
    const p30Map = new Map(
      D.periods.filter((r) => r.horizon_s === 30).map((r) => [r.window, r])
    );
    const pRows = WINDOW_ORDER.map((w) => p30Map.get(w));
    const pLabels = pRows.map((r) => r.window_dates.replace(" - ", "–"));
    renderPlot(
      panel.querySelector("#chart-period-estimates"),
      [
        {
          x: pRows.map((r) => r.net_edge),
          y: pLabels,
          mode: "markers+text",
          marker: { color: BLUE, size: 11 },
          text: pRows.map((r) => cents(r.net_edge)),
          textposition: "top center",
          textfont: { color: INK, size: 14 },
          error_x: {
            type: "data",
            symmetric: false,
            array: pRows.map((r) => r.net_hi - r.net_edge),
            arrayminus: pRows.map((r) => r.net_edge - r.net_lo),
            color: BLUE,
            thickness: 2,
            width: 4,
          },
          customdata: pRows.map((r) => [r.net_lo, r.net_hi]),
          hovertemplate:
            "%{y}<br>Estimate %{x:.2f}¢<br>95% interval %{customdata[0]:.2f}¢ to %{customdata[1]:.2f}¢<extra></extra>",
        },
      ],
      {
        height: 245,
        xaxis: { ticksuffix: "¢", zeroline: false, nticks: 5 },
        yaxis: { range: [2.45, -0.65], showgrid: false },
        layout: { shapes: [vlineShape(0, AXIS, "dot")] },
      }
    );
  }

  // ------------------------------------------------------------------ Tab 2: The markets
  function renderMarketsTab(panel) {
    const groups = [...new Set(D.markets.map((r) => r.group))].sort();
    const selectedGroups = new Set(groups);
    let overviewPeriod = "train";
    let overviewHzLabel = "30 seconds";

    // Build market options for explorer
    const presentMap = new Map();
    D.markets
      .filter((r) => r.horizon_s === 30)
      .forEach((r) => {
        if (!presentMap.has(r.code)) {
          presentMap.set(r.code, { code: r.code, name: r.name, group: r.group });
        }
      });
    const opts = [...presentMap.values()].sort((a, b) => {
      const ga = GROUP_ORDER.includes(a.group) ? GROUP_ORDER.indexOf(a.group) : GROUP_ORDER.length;
      const gb = GROUP_ORDER.includes(b.group) ? GROUP_ORDER.indexOf(b.group) : GROUP_ORDER.length;
      if (ga !== gb) return ga - gb;
      return a.name.localeCompare(b.name);
    });
    let explorerCode = opts.some((o) => o.code === "KXBTC15M") ? "KXBTC15M" : opts[0].code;
    let explorerHzLabel = "30 seconds";

    panel.innerHTML = `
      <h3 class="section-heading">Where did makers keep the spread?</h3>
      <div class="prose">
        <p>We grouped related markets into series. For example, each 15-minute Bitcoin question has its own
        deadline, but all belong to the same series. Each dot below estimates what makers kept per contract
        after price changes and fees. We include series with at least 500 usable trades over five or more days.</p>
      </div>

      <div class="cols-3" style="margin-top: 1rem;">
        <div class="control-group">
          <label class="control-label" for="sel-overview-period">Period</label>
          <select class="select-input" id="sel-overview-period">
            ${Object.entries(WINDOW_NAMES)
              .map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`)
              .join("")}
          </select>
        </div>
        <div class="control-group">
          <span class="control-label">Measured after</span>
          <div id="ctrl-hz-overview"></div>
        </div>
        <div class="control-group">
          <span class="control-label">Market types</span>
          <div id="ctrl-groups"></div>
        </div>
      </div>

      <div id="overview-body"></div>

      <h2 class="chapter">How did one series change over time?</h2>
      <div class="prose">
        <p>Compare a single series with the market as a whole in three successive periods.
        The dots show the series and the vertical ticks show all markets. This comparison uses its own time setting.</p>
      </div>

      <div class="cols-2-wide" style="margin-top: 1rem;">
        <div class="control-group">
          <label class="control-label" for="sel-explorer-market">Market</label>
          <select class="select-input" id="sel-explorer-market">
            ${opts
              .map(
                (o) =>
                  `<option value="${esc(o.code)}"${o.code === explorerCode ? " selected" : ""}>${esc(o.name)} · ${esc(o.group)}</option>`
              )
              .join("")}
          </select>
        </div>
        <div class="control-group">
          <span class="control-label">Measured after</span>
          <div id="ctrl-hz-explorer"></div>
        </div>
      </div>

      <div id="explorer-body"></div>
    `;

    function updateOverview() {
      const hz = HORIZONS[overviewHzLabel];
      const df = D.markets
        .filter((r) => r.window === overviewPeriod && r.horizon_s === hz && selectedGroups.has(r.group))
        .sort((a, b) => a.net_edge - b.net_edge);
      const allrow = D.periods.find((r) => r.window === overviewPeriod && r.horizon_s === hz);
      const body = panel.querySelector("#overview-body");

      if (!df.length) {
        body.innerHTML = `<p class="caption">Choose a market type with qualifying trades to see the comparison.</p>`;
        return;
      }

      const nPos = df.filter((r) => r.net_edge > 0).length;
      const nClearUp = df.filter((r) => r.net_lo > 0).length;
      const nClearDown = df.filter((r) => r.net_hi < 0).length;

      body.innerHTML = `
        <div class="prose">
          <p><b>${nPos} of ${df.length}</b> selected series had a positive estimate. The 95% interval fell entirely
          below zero for <b>${nClearDown}</b>. Across all market types, the estimated net edge was
          <b>${cents(allrow.net_edge)}</b> per contract (95% interval ${interval(allrow.net_lo, allrow.net_hi)}).</p>
        </div>
        <p class="caption">Each line spans a 95% interval. Blue marks gains, rust marks losses and gray means the interval
        includes zero. The dashed line shows the overall estimate across all types, even when you filter the list.</p>
        <div class="chart-block">
          <div class="figure-title">${nClearUp} of ${df.length} estimates have a 95% interval entirely above zero</div>
          <div class="chart-canvas" id="chart-market-overview"></div>
        </div>
        <details class="expander">
          <summary>Compare trade counts, fees and price movements in the full table</summary>
          <div class="expander-body" id="overview-table"></div>
        </details>
      `;

      const colours = df.map((r) => (r.net_lo > 0 ? BLUE : r.net_hi < 0 ? BAD : GREY_DARK));
      renderPlot(
        body.querySelector("#chart-market-overview"),
        [
          {
            x: df.map((r) => r.net_edge),
            y: df.map((r) => r.name),
            mode: "markers",
            marker: { size: 10, color: colours },
            error_x: {
              type: "data",
              symmetric: false,
              array: df.map((r) => r.net_hi - r.net_edge),
              arrayminus: df.map((r) => r.net_edge - r.net_lo),
              color: GREY,
              thickness: 1.5,
              width: 0,
            },
            customdata: df.map((r) => [r.code, r.group, r.n_trades, r.net_lo, r.net_hi]),
            hovertemplate:
              "<b>%{y}</b> (%{customdata[0]})<br>%{customdata[1]}<br>net edge %{x:.2f}¢, interval %{customdata[3]:.2f} to %{customdata[4]:.2f}<br>%{customdata[2]:,} trades<extra></extra>",
          },
        ],
        {
          height: Math.max(360, 24 * df.length + 120),
          xtitle: "Cents per contract",
          layout: {
            shapes: [vlineShape(0, AXIS, "solid"), vlineShape(allrow.net_edge, GREY_DARK, "dash")],
            annotations: [lineAnnotation(allrow.net_edge, `all markets ${cents(allrow.net_edge)}`, "top", INK_2)],
          },
        }
      );

      renderSortableTable(
        body.querySelector("#overview-table"),
        [
          { key: "name", label: "Market" },
          { key: "code", label: "Kalshi code" },
          { key: "group", label: "Type" },
          { key: "n_trades", label: "Trades", num: true, format: (v) => fmtInt(v) },
          { key: "n_days", label: "Days", num: true, format: (v) => fmtInt(v) },
          { key: "spread_captured", label: "Spread captured (¢)", num: true, format: (v) => Number(v).toFixed(2) },
          { key: "adverse_move", label: "Lost to price moves (¢)", num: true, format: (v) => Number(v).toFixed(2) },
          { key: "maker_fee", label: "Fee (¢)", num: true, format: (v) => Number(v).toFixed(2) },
          { key: "net_edge", label: "Net edge (¢)", num: true, format: (v) => Number(v).toFixed(2) },
          { key: "net_lo", label: "Interval low", num: true, format: (v) => Number(v).toFixed(2) },
          { key: "net_hi", label: "Interval high", num: true, format: (v) => Number(v).toFixed(2) },
        ],
        [...df].sort((a, b) => b.net_edge - a.net_edge),
        { key: "net_edge", dir: -1 }
      );
    }

    function updateExplorer() {
      const hz = HORIZONS[explorerHzLabel];
      const opt = opts.find((o) => o.code === explorerCode);
      const nm = opt ? opt.name : explorerCode;
      const rows = D.markets
        .filter((r) => r.code === explorerCode && r.horizon_s === hz && WINDOW_ORDER.includes(r.window))
        .sort((a, b) => WINDOW_ORDER.indexOf(a.window) - WINDOW_ORDER.indexOf(b.window));
      const rowWindows = new Set(rows.map((r) => r.window));
      const pooled = D.periods
        .filter((r) => r.horizon_s === hz && rowWindows.has(r.window))
        .sort((a, b) => WINDOW_ORDER.indexOf(a.window) - WINDOW_ORDER.indexOf(b.window));

      const body = panel.querySelector("#explorer-body");
      if (!rows.length) {
        body.innerHTML = `
          <p class="caption">${esc(nm)} · Kalshi code ${esc(explorerCode)}</p>
          <div class="warning-box">Not enough clean trades in this market at this horizon (we require 500 trades over 5 or more days).</div>
        `;
        return;
      }

      const metricsHTML = rows
        .map(
          (r) => `
          <div class="metric-card">
            <div class="metric-label">
              <span>${esc(r.window_dates)}</span>
              <span class="metric-help" title="${fmtInt(r.n_trades)} trades over ${r.n_days} days">?</span>
            </div>
            <div class="metric-value">${esc(cents(r.net_edge))}</div>
            <div class="metric-sub">95% interval ${esc(interval(r.net_lo, r.net_hi))}</div>
          </div>
        `
        )
        .join("");

      const mine = D.backtest_per_market
        .filter((r) => r.code === explorerCode)
        .sort((a, b) => Object.keys(STRATEGY_COLOURS).indexOf(a.strategy) - Object.keys(STRATEGY_COLOURS).indexOf(b.strategy));

      body.innerHTML = `
        <p class="caption">${esc(nm)} · Kalshi code ${esc(explorerCode)}</p>
        <div class="metrics-row">${metricsHTML}</div>
        <div class="chart-block">
          <div class="figure-title">How this series compared with all markets after ${esc(explorerHzLabel)}</div>
          <div class="chart-canvas" id="chart-explorer-compare"></div>
        </div>
        <div class="chart-block">
          <div class="figure-title">How much of the spread survived price moves and fees?</div>
          <div class="chart-canvas" id="chart-explorer-parts"></div>
          <p class="caption">
            Net edge = spread captured − lost to price moves − fee (+ incentives, counted as zero).
            Contract-weighted averages; intervals resample whole day-and-market blocks.
          </p>
        </div>
        ${
          mine.length
            ? `
            <p class="subhead-bold">Simulated results for this series, November 15–22</p>
            <p class="caption">Base case only. The net edge uses 30 seconds regardless of the time selected above.</p>
            <div id="explorer-backtest-table"></div>
          `
            : ""
        }
      `;

      const ylab = rows.map((r) => `${r.window_label}<br>${r.window_dates}`);
      const pooledY = pooled.map((r) => `${r.window_label}<br>${r.window_dates}`);
      const colours = rows.map((r) => (r.net_lo > 0 ? BLUE : r.net_hi < 0 ? BAD : GREY_DARK));

      renderPlot(
        body.querySelector("#chart-explorer-compare"),
        [
          {
            x: pooled.map((r) => r.net_edge),
            y: pooledY,
            mode: "markers",
            marker: { symbol: "line-ns", size: 18, line: { color: GREY_DARK, width: 3 } },
            name: "All markets",
            hovertemplate: "All markets: %{x:.2f}¢<extra></extra>",
          },
          {
            x: rows.map((r) => r.net_edge),
            y: ylab,
            mode: "markers",
            name: nm,
            error_x: {
              type: "data",
              symmetric: false,
              array: rows.map((r) => r.net_hi - r.net_edge),
              arrayminus: rows.map((r) => r.net_edge - r.net_lo),
              color: GREY_DARK,
              thickness: 2,
              width: 0,
            },
            marker: { size: 13, color: colours },
            customdata: rows.map((r) => [r.net_lo, r.net_hi, r.n_trades]),
            hovertemplate:
              "%{x:.2f}¢ per contract<br>95% interval %{customdata[0]:.2f} to %{customdata[1]:.2f}¢<br>%{customdata[2]:,} trades<extra></extra>",
          },
        ],
        {
          height: 320,
          xtitle: "cents per contract",
          legend: true,
          yaxis: { autorange: "reversed" },
          layout: { shapes: [vlineShape(0, AXIS, "solid")] },
        }
      );

      renderPlot(
        body.querySelector("#chart-explorer-parts"),
        [
          ["spread_captured", "Spread captured", BLUE],
          ["adverse_move", "Lost to price moves", ORANGE],
          ["maker_fee", "Kalshi maker fee", GREY_DARK],
        ].map(([col, label, colour]) => ({
          x: ylab,
          y: rows.map((r) => r[col]),
          type: "bar",
          name: label,
          marker: { color: colour },
          hovertemplate: `${label}: %{y:.2f}¢<extra></extra>`,
        })),
        {
          height: 320,
          ytitle: "cents per contract",
          legend: true,
          layout: { barmode: "group", bargap: 0.35 },
        }
      );

      if (mine.length) {
        renderSortableTable(
          body.querySelector("#explorer-backtest-table"),
          [
            { key: "strategy", label: "Strategy" },
            { key: "net_pnl_usd", label: "Net P&L ($)", num: true, format: (v) => fmtDollarExact(v) },
            { key: "n_fills", label: "Fills", num: true, format: (v) => fmtInt(v) },
            { key: "contracts", label: "Contracts", num: true, format: (v) => fmtInt(v) },
            { key: "net_edge_c", label: "Net edge (¢ per contract)", num: true, format: (v) => Number(v).toFixed(2) },
          ],
          mine
        );
      }
    }

    panel.querySelector("#sel-overview-period").addEventListener("change", (e) => {
      overviewPeriod = e.target.value;
      updateOverview();
    });
    panel.querySelector("#ctrl-hz-overview").appendChild(
      createSegmentedControl(Object.keys(HORIZONS), overviewHzLabel, (val) => {
        overviewHzLabel = val;
        updateOverview();
      })
    );
    panel.querySelector("#ctrl-groups").appendChild(
      createMultiSelect(groups, selectedGroups, updateOverview)
    );

    panel.querySelector("#sel-explorer-market").addEventListener("change", (e) => {
      explorerCode = e.target.value;
      updateExplorer();
    });
    panel.querySelector("#ctrl-hz-explorer").appendChild(
      createSegmentedControl(Object.keys(HORIZONS), explorerHzLabel, (val) => {
        explorerHzLabel = val;
        updateExplorer();
      })
    );

    updateOverview();
    updateExplorer();
  }

  // ------------------------------------------------------------------ Tab 3: Predicting losses
  function renderPredictionTab(panel) {
    const ps = D.pin_summary;
    const sc = D.pin_scatter;
    const tests = D.pin_tests;
    const testMap = new Map(tests.map((r) => [r.test, r]));
    const keyRows = [
      { ...testMap.get("in-sample 30s, all series: Spearman"), label: "Training, all series" },
      { ...testMap.get("in-sample 30s, excluding weather: Spearman"), label: "Training, excluding weather" },
      {
        ...testMap.get("PRIMARY fresh holdout Nov 23-Dec 2, 30s: Spearman (one-sided, negative)"),
        label: "New data, Nov. 23–Dec. 2",
      },
    ];
    const o = ps.outcome;
    const ms = D.model_summary;
    const diff = ms.model_minus["Widest spread first"];

    panel.innerHTML = `
      <h3 class="section-heading">Could trading patterns warn us of losses?</h3>
      <div class="prose">
        <p>If traders with better information act first, the price may move against a maker just after a trade.
        We tested whether the mix of buys and sells could flag markets where that risk was highest.
        The <b>probability of informed trading</b>, or PIN, estimates the share of trades made by people
        with an information advantage. A burst of activity can also push the estimate up.</p>
      </div>

      <div class="chart-block">
        <div class="figure-title">In the training period, higher PIN tended to coincide with smaller losses</div>
        <div class="chart-canvas" id="chart-pin-scatter"></div>
        <p class="caption">
          The chart shows ${sc.length} series with a PIN estimate and enough trades for the market explorer.
          The full training test below included ${fmtInt(keyRows[0].n_series)} series.
        </p>
      </div>

      <div class="prose">
        <p>The relationship weakened when we removed weather markets. On November 23–December 2,
        it reversed. We left PIN out of our quoting decisions.</p>
      </div>

      <div id="pin-key-table"></div>
      <p class="caption">
        A negative correlation means higher PIN went with smaller losses to price moves.
        The later test checked the negative relationship we had specified in advance.
      </p>

      <details class="expander">
        <summary>All ${ps.n_tests} tests and the settlement check</summary>
        <div class="expander-body">
          <div class="prose" style="margin-bottom: 0.75rem;">
            <p>We also checked whether the signal helped predict how ${o.markets} markets settled.
            Adding it to the opening price changed the Brier score from ${o.brier_open_price.toFixed(4)}
            to ${o.brier_open_price_plus_news.toFixed(4)}. A lower score means a more accurate forecast.</p>
          </div>
          <div id="pin-all-table"></div>
        </div>
      </details>

      <h2 class="chapter">A simple spread rule kept pace with the model</h2>
      <div class="prose">
        <p>We next looked at individual trades. We trained a gradient-boosting model to predict the <em>markout</em>,
        the price move after a trade. It used only information available then, including the spread,
        orders waiting on each side, recent trades and price swings.</p>
        <p>We set the cutoff before testing. The model kept trades with a predicted gain above
        ${ms.threshold_c.toFixed(1)}¢, or <b>${fmtInt(ms.trades_kept)} of ${fmtInt(ms.test_trades)}</b> trades on November 15–22.
        We let each competing rule pick the same number of trades. These are historical trades,
        and each counts equally, regardless of size.</p>
      </div>

      ${comparisonHTML(
        "Estimated gain before fees at 30 seconds",
        ["Selection rule", "Per trade", "95% interval"],
        Object.entries(ms.rules).map(([rule, v]) => [rule, cents(v.edge_c), interval(v.ci_low, v.ci_high)])
      )}

      <div class="prose" style="margin-top: 0.85rem;">
        <p>Keeping every trade would have averaged <b>${cents(ms.keep_all_edge_c)}</b>. The difference
        between the model and the widest-spread rule was <b>${cents(diff.diff_c)}</b>. Its 95% interval ran from
        ${interval(diff.ci_low, diff.ci_high)}, so either rule could have come out ahead.</p>
      </div>

      <div class="chart-block">
        <div class="figure-title">The model and the widest spreads both beat random selection at the chosen cutoff</div>
        <div class="chart-canvas" id="chart-model-curve"></div>
      </div>

      <details class="expander">
        <summary>How accurately did the model predict individual price moves?</summary>
        <div class="expander-body">
          <div class="prose" style="margin-bottom: 0.75rem;">
            <p>The model’s typical error was close to that of predicting each series’ average.
            Root mean squared error (RMSE) gives extra weight to large misses. Lower is better for both measures.</p>
          </div>
          <div id="model-rmse-table"></div>
        </div>
      </details>

      <div class="prose">
        <p>Selecting trades from a recording leaves one question open. If we had placed orders at those
        prices, which trades would actually have reached us?</p>
      </div>
    `;

    renderPlot(
      panel.querySelector("#chart-pin-scatter"),
      [
        {
          x: sc.map((r) => r.pin),
          y: sc.map((r) => r.adverse_move),
          mode: "markers",
          marker: { size: 11, color: GREY_DARK, line: { color: "white", width: 1 } },
          customdata: sc.map((r) => [r.name, r.code, r.n_trades]),
          hovertemplate:
            "<b>%{customdata[0]}</b> (%{customdata[1]})<br>PIN %{x:.2f}<br>lost to price moves %{y:.2f}¢<extra></extra>",
        },
      ],
      {
        height: 420,
        xtitle: "PIN (estimated share of informed order flow)",
        ytitle: "price move against makers after 30 s (¢)",
        layout: { shapes: [hlineShape(0, AXIS, "solid")] },
      }
    );

    renderSortableTable(
      panel.querySelector("#pin-key-table"),
      [
        { key: "label", label: "Test" },
        { key: "n_series", label: "Series", num: true, format: (v) => fmtInt(v) },
        { key: "estimate", label: "Correlation (Spearman)", num: true, format: (v) => Number(v).toFixed(2) },
        { key: "p", label: "p-value", num: true, format: (v) => Number(v).toFixed(3) },
        {
          key: "p_holm",
          label: "p-value after correcting for all tests",
          num: true,
          format: (v) => Number(v).toFixed(2),
        },
      ],
      keyRows
    );

    renderSortableTable(
      panel.querySelector("#pin-all-table"),
      [
        { key: "test", label: "Test" },
        { key: "n_series", label: "Series", num: true, format: (v) => fmtInt(v) },
        { key: "estimate", label: "Estimate", num: true, format: (v) => Number(v).toFixed(4) },
        { key: "p", label: "p-value", num: true, format: (v) => Number(v).toFixed(4) },
        { key: "p_holm", label: "Holm-adjusted p", num: true, format: (v) => Number(v).toFixed(4) },
      ],
      tests
    );

    const curve = D.model_curve;
    const styles = {
      "Markout model": [BLUE, "solid"],
      "Widest spread first": [ORANGE, "solid"],
      "Most lopsided book first": [AQUA, "solid"],
      Random: [GREY_DARK, "dash"],
    };
    const curveTraces = Object.entries(styles).map(([rule, [colour, dash]]) => {
      const c = curve.filter((r) => r.rule === rule).sort((a, b) => a.share_kept - b.share_kept);
      return {
        x: c.map((r) => r.share_kept * 100),
        y: c.map((r) => r.edge_c),
        mode: "lines+markers",
        name: rule,
        line: { color: colour, dash, width: 2 },
        marker: { size: 7 },
        hovertemplate: `${rule}<br>keep %{x:.0f}% of trades: %{y:.2f}¢ per trade<extra></extra>`,
      };
    });
    const cutoffX = ms.share_kept * 100;
    renderPlot(panel.querySelector("#chart-model-curve"), curveTraces, {
      height: 420,
      xtitle: "share of trades kept (%)",
      ytitle: "cents per trade",
      legend: true,
      yaxis: { rangemode: "tozero" },
      layout: {
        shapes: [vlineShape(cutoffX, AXIS, "dot")],
        annotations: [
          lineAnnotation(cutoffX, `Selected share ${(ms.share_kept * 100).toFixed(1)}%`, "top right", INK_2),
        ],
      },
    });

    renderSortableTable(
      panel.querySelector("#model-rmse-table"),
      [
        { key: "model", label: "Model" },
        { key: "rmse_c", label: "RMSE (¢)", num: true, format: (v) => Number(v).toFixed(3) },
        { key: "mae_c", label: "Mean absolute error (¢)", num: true, format: (v) => Number(v).toFixed(3) },
      ],
      D.model_rmse
    );
  }

  // ------------------------------------------------------------------ Tab 4: The simulation
  function renderSimulationTab(panel) {
    const ms = D.model_summary;
    const real = ms.real_makers_net_cw_c;
    const base = D.backtest_scenarios;
    const nb = base.find((r) => r.scenario_order === 1 && r.strategy_key === "naive");

    const scenMap = new Map();
    [...base]
      .sort((a, b) => a.scenario_order - b.scenario_order)
      .forEach((r) => {
        if (!scenMap.has(r.scenario)) scenMap.set(r.scenario, r.scenario_order);
      });
    const scenNames = [...scenMap.keys()];
    let currentScen = scenNames[1];
    const stratNames = Object.keys(STRATEGY_COLOURS);
    let currentStrat = stratNames[0];

    panel.innerHTML = `
      <h3 class="section-heading">Would our orders have earned the spread?</h3>
      <div class="prose">
        <p>We replayed November 15–22 with orders for ten contracts at a time. Our orders took 100 milliseconds
        to reach the market and joined the queue behind earlier orders at the same price.
        When orders disappeared, we assumed cancellations were spread proportionally through the line.</p>
        <p><b>Naive</b> matched the best bid and ask. <b>Avellaneda–Stoikov</b> adjusted prices for the contracts
        we held and for volatility. <b>Model-guided</b> used our forecasts of price moves to choose when to quote.</p>
      </div>

      ${showTestResultsHTML()}

      <div class="prose" style="margin-top: 0.9rem;">
        <p>Existing makers’ estimated edge was <b>${cents(real)}</b> per contract. Our simulated orders matching
        the best prices averaged <b>${cents(nb.net_edge_c)}</b>. In <b>${Math.round(nb.sweep_fill_share * 100)}%</b> of those fills,
        traders went straight through our price, taking orders at worse prices too.
        That can happen when the market is already moving against the maker.</p>
      </div>
      <p class="caption">
        The recorded and simulated trades cover the same dates, but the orders that filled differ.
        This comparison cannot isolate the effect of queue position.
      </p>

      <h2 class="chapter">What if we were closer to the front?</h2>
      <div class="prose">
        <p>We can see how much was waiting at a price, but we can’t reconstruct every order’s place in line.
        We varied that assumption and the delay separately. The outlined bars show the selected scenario.</p>
      </div>

      <div class="control-group" style="margin-top: 1rem;">
        <span class="control-label">Queue and delay assumption</span>
        <div id="ctrl-scenario"></div>
      </div>

      <div id="sim-scenario-body"></div>

      <h2 class="chapter">Which markets contributed to the result?</h2>
      <p class="caption">This breakdown uses the base case regardless of the scenario selected above.</p>
      <div class="control-group" style="max-width: 340px;">
        <label class="control-label" for="sel-sim-strategy">Strategy</label>
        <select class="select-input" id="sel-sim-strategy">
          ${stratNames.map((s) => `<option value="${esc(s)}">${esc(s)}</option>`).join("")}
        </select>
      </div>
      <div class="chart-block">
        <div class="figure-title" id="sim-market-title"></div>
        <div class="chart-canvas" id="chart-sim-per-market"></div>
      </div>
    `;

    function updateScenario() {
      const sel = base.filter((r) => r.scenario === currentScen);
      const selected = sel.find((r) => r.strategy_key === "naive");
      const cap = sel
        .map((r) => `${r.strategy} took ${fmtInt(r.fills)} fills covering ${fmtInt(r.contracts)} contracts in ${r.markets} markets`)
        .join(" · ");

      const body = panel.querySelector("#sim-scenario-body");
      body.innerHTML = `
        ${comparisonHTML(
          "Simulated profit or loss under the selected assumption",
          ["Strategy", "Eight days", "Daily mean", "95% interval for daily mean"],
          sel.map((r) => [
            r.strategy,
            dollars(r.net_pnl_usd),
            dollars(r.daily_mean_usd),
            `${dollars(r.daily_ci_low)} to ${dollars(r.daily_ci_high)}`,
          ])
        )}
        <p class="caption">${esc(cap)}</p>
        <div class="chart-block">
          <div class="figure-title">The queue assumption changed the outcome for matching the best prices</div>
          <div class="chart-canvas" id="chart-sim-scenarios"></div>
        </div>
        <div class="prose">
          <p>Under this assumption, matching the best prices produced a 30-second edge of
          <b>${cents(selected.net_edge_c)}</b> per contract. Trades went through our price on
          <b>${Math.round(selected.sweep_fill_share * 100)}%</b> of fills.</p>
        </div>
      `;

      const traces = Object.entries(STRATEGY_COLOURS).map(([strat, colour]) => {
        const s = base.filter((r) => r.strategy === strat).sort((a, b) => a.scenario_order - b.scenario_order);
        return {
          x: s.map((r) => r.scenario),
          y: s.map((r) => r.net_pnl_usd),
          type: "bar",
          name: strat,
          marker: {
            color: colour,
            line: {
              color: s.map((r) => (r.scenario === currentScen ? INK : colour)),
              width: s.map((r) => (r.scenario === currentScen ? 2 : 0)),
            },
          },
          hovertemplate: `${strat}<br>%{x}: %{y:$,.0f}<extra></extra>`,
        };
      });
      renderPlot(body.querySelector("#chart-sim-scenarios"), traces, {
        height: 420,
        ytitle: "dollars",
        legend: true,
        layout: { barmode: "group", bargap: 0.25, shapes: [hlineShape(0, AXIS, "solid")] },
      });
    }

    function updatePerMarket() {
      const ps_ = D.backtest_per_market
        .filter((r) => r.strategy === currentStrat)
        .sort((a, b) => a.net_pnl_usd - b.net_pnl_usd);

      panel.querySelector("#sim-market-title").textContent = `${currentStrat}, base case, test week Nov 15–22`;
      renderPlot(
        panel.querySelector("#chart-sim-per-market"),
        [
          {
            x: ps_.map((r) => r.net_pnl_usd),
            y: ps_.map((r) => r.name),
            type: "bar",
            orientation: "h",
            marker: {
              color: ps_.map((r) => (r.net_pnl_usd > 0 ? GOOD : BAD)),
              opacity: 0.6,
            },
            customdata: ps_.map((r) => [r.code, r.n_fills, r.net_edge_c]),
            hovertemplate:
              "<b>%{y}</b> (%{customdata[0]})<br>%{x:$,.2f}, %{customdata[1]:,} fills, %{customdata[2]:.2f}¢ per contract<extra></extra>",
          },
        ],
        {
          height: Math.max(360, 22 * ps_.length + 100),
          xtitle: "net P&L ($)",
        }
      );
    }

    panel.querySelector("#ctrl-scenario").appendChild(
      createSegmentedControl(scenNames, currentScen, (val) => {
        currentScen = val;
        updateScenario();
      })
    );
    panel.querySelector("#sel-sim-strategy").addEventListener("change", (e) => {
      currentStrat = e.target.value;
      updatePerMarket();
    });

    updateScenario();
    updatePerMarket();
  }

  // ------------------------------------------------------------------ Tab 5: Data & methodology
  function renderMethodsTab(panel) {
    const META = D.meta;
    const days = D.daily;
    const study = days.filter((r) => !r.pilot);
    const rate = META.feed_matches / META.feed_checks;

    panel.innerHTML = `
      <h3 class="section-heading">How we rebuilt the order book</h3>
      <div class="prose">
        <p>We recorded a pilot on October 3 and followed the study markets from October 13 through December 2.
        The totals include the pilot. The charts below cover the 51 study days.</p>
      </div>

      <div class="metrics-row">
        <div class="metric-card">
          <div class="metric-label">
            <span>Daily recordings</span>
            <span class="metric-help" title="One pilot day (Oct 3) and 51 study days (Oct 13 – Dec 2); every SHA-256 checksum verified">?</span>
          </div>
          <div class="metric-value">${META.daily_files}</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">
            <span>Raw messages replayed</span>
            <span class="metric-help" title="including ${(META.book_updates / 1e6).toFixed(1)} million book updates; ${(META.raw_bytes / 1e9).toFixed(2)} GB compressed">?</span>
          </div>
          <div class="metric-value">${Math.round(META.raw_messages / 1e6)} million</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">
            <span>Public trades</span>
            <span class="metric-help" title="${fmtInt(META.trades_valid_30s)} with a valid 30-second label">?</span>
          </div>
          <div class="metric-value">${(META.trades / 1e6).toFixed(2)} million</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">
            <span>Match with Kalshi's quote feed</span>
            <span class="metric-help" title="${fmtInt(META.feed_checks)} checks; ${META.sequence_gaps} sequence gaps">?</span>
          </div>
          <div class="metric-value">${(rate * 100).toFixed(1)}%</div>
        </div>
      </div>

      <div class="prose">
        <p>We saved each market’s starting order book, every update, the trades and Kalshi’s own quotes.
        We published the recordings in daily files with checksums so others could verify their copies.</p>
        <p>We replayed the updates and compared our best prices with Kalshi’s quotes. For each trade,
        we checked the midpoint again after 5 seconds, 30 seconds and 5 minutes. The daily tables
        pair those price changes, called <em>markouts</em>, with the trades and quotes behind them.</p>
      </div>

      <div class="chart-block">
        <div class="figure-title">How many trades could we follow for 30 seconds?</div>
        <div class="chart-canvas" id="chart-daily-trades"></div>
      </div>

      <div class="chart-block">
        <div class="figure-title">How closely did the reconstructed prices match Kalshi’s feed?</div>
        <div class="chart-canvas" id="chart-daily-match"></div>
      </div>

      <div class="prose" style="margin-top: 0.75rem;">
        <p><b>Which trades qualified?</b></p>
        <ol>
          <li>Replay messages in the order our server received them, never by Kalshi's timestamps, so no feature can see the future.</li>
          <li>Treat a book as unknown after any reconnect or refresh until a fresh snapshot arrives.</li>
          <li>Count a trade's markout only if the book stayed valid from the trade to the horizon.</li>
        </ol>
      </div>

      <details class="expander">
        <summary>Daily table</summary>
        <div class="expander-body" id="daily-table"></div>
      </details>

      <h2 class="chapter">What eight days of testing can tell us</h2>
      <div class="prose">
        <p>We used the first 25 study days to fit the model, eight to choose settings and eight to test them.
        The final ten days supplied a separate check on the market averages and informed trading.
        For the market estimates, we resampled whole blocks of trades by day and market.
        For the model comparison we resampled days, keeping the rules paired on each day.</p>
      </div>

      <div class="chart-block">
        <div class="figure-title">How we divided the study period</div>
        <div class="chart-canvas" id="chart-study-split"></div>
      </div>

      <div class="prose">
        <p><b>We tested the strategies on one stretch of eight days.</b> We looked at the validation and test weeks more than once while
        fixing the pipeline, and the pooled edge changed sign between periods. The next step is <b>walk-forward evaluation</b>:
        refit each week on all earlier weeks, test on the week that follows, and report the average and spread across weeks.</p>
      </div>

      <div class="chart-block">
        <div class="figure-title">Proposed weekly tests with training in gray and testing in blue</div>
        <div class="chart-canvas" id="chart-walk-forward"></div>
      </div>

      <div class="prose" style="margin-top: 0.85rem;">
        <p><b>Other limits</b></p>
        <ul>
          <li>Payments from Kalshi's Liquidity Incentive Program count as zero, and public prints do not show each order's exact fee rounding.</li>
          <li>The simulator cannot see real queue position, so we bound it with optimistic and pessimistic cases; it also ignores how our own orders would move prices.</li>
          <li>Our collector follows about 150 markets and refreshes its list hourly, so short-lived markets like 15-minute Bitcoin are only partly covered.</li>
          <li>Event timing (data releases, weather reports, game ends) is not joined yet, so we cannot say whether makers lose most right after news.</li>
        </ul>
        <p>The evidence supports a narrow conclusion. In this eight-day replay, identifying attractive
        trades was easier than earning the spread on orders that reached us.</p>
        <p>Code and results: <a href="${REPO_URL}" target="_blank" rel="noopener">${esc(REPO_URL.split("github.com/")[1])}</a>
        · raw daily recordings: <a href="${DATA_URL}" target="_blank" rel="noopener">kalshi-data releases</a></p>
      </div>
    `;

    renderPlot(
      panel.querySelector("#chart-daily-trades"),
      [
        {
          x: study.map((r) => r.date),
          y: study.map((r) => r.trades_valid_30s),
          type: "bar",
          name: "with a valid 30-s label",
          marker: { color: GREY_DARK },
          hovertemplate: "%{x}: %{y:,} labelled<extra></extra>",
        },
        {
          x: study.map((r) => r.date),
          y: study.map((r) => r.trades - r.trades_valid_30s),
          type: "bar",
          name: "no valid label (book broke or market closed)",
          marker: { color: GREY },
          hovertemplate: "%{x}: %{y:,} without a label<extra></extra>",
        },
      ],
      {
        height: 340,
        ytitle: "trades",
        legend: true,
        layout: { barmode: "stack", bargap: 0.15 },
      }
    );

    renderPlot(
      panel.querySelector("#chart-daily-match"),
      [
        {
          x: study.map((r) => r.date),
          y: study.map((r) => r.match_rate * 100),
          mode: "lines+markers",
          line: { color: BLUE, width: 2 },
          marker: { size: 6 },
          customdata: study.map((r) => [r.feed_checks]),
          hovertemplate: "%{x}: %{y:.1f}% of %{customdata[0]:,} checks<extra></extra>",
        },
      ],
      {
        height: 320,
        ytitle: "% matched",
        yaxis: { range: [95, 100] },
        layout: {
          shapes: [hlineShape(rate * 100, GREY_DARK, "dash")],
          annotations: [
            {
              x: 0.02,
              y: rate * 100,
              xref: "paper",
              yref: "y",
              text: `all days ${(rate * 100).toFixed(1)}%`,
              showarrow: false,
              xanchor: "left",
              yanchor: "bottom",
              font: { color: INK_2, size: 12 },
            },
          ],
        },
      }
    );

    renderSortableTable(
      panel.querySelector("#daily-table"),
      [
        { key: "date", label: "date" },
        { key: "pilot", label: "pilot" },
        { key: "raw_messages", label: "raw_messages", num: true, format: (v) => fmtInt(v) },
        { key: "book_updates", label: "book_updates", num: true, format: (v) => fmtInt(v) },
        { key: "snapshots", label: "snapshots", num: true, format: (v) => fmtInt(v) },
        { key: "sequence_gaps", label: "sequence_gaps", num: true, format: (v) => fmtInt(v) },
        { key: "trades", label: "trades", num: true, format: (v) => fmtInt(v) },
        { key: "trades_valid_30s", label: "trades_valid_30s", num: true, format: (v) => fmtInt(v) },
        { key: "feed_checks", label: "feed_checks", num: true, format: (v) => fmtInt(v) },
        { key: "feed_matches", label: "feed_matches", num: true, format: (v) => fmtInt(v) },
        { key: "match_rate", label: "match_rate", num: true, format: (v) => Number(v).toFixed(5) },
        { key: "valid_share", label: "valid_share", num: true, format: (v) => Number(v).toFixed(5) },
      ],
      days
    );

    const MS_DAY = 86400000;
    const split = [
      ["Training: fit models", "2026-10-13", "2026-11-07", "Oct 13 to Nov 6: fit models, build cost tables", GREY_DARK],
      ["Validation: choose, then freeze", "2026-11-07", "2026-11-15", "Nov 7 to 14: choose the model and its cutoff, then freeze them", GREY],
      ["Test: score once frozen", "2026-11-15", "2026-11-23", "Nov 15 to 22: score the frozen model and the strategies", BLUE],
      ["New data: pre-registered checks", "2026-11-23", "2026-12-03", "Nov 23 to Dec 2: checks written down in advance (PIN, pooled edge)", AQUA],
    ];
    renderPlot(
      panel.querySelector("#chart-study-split"),
      split.map(([part, start, end, use, colour]) => ({
        y: [part],
        x: [Date.parse(end) - Date.parse(start)],
        base: [start],
        type: "bar",
        orientation: "h",
        marker: { color: colour },
        hovertemplate: `${use}<extra></extra>`,
        showlegend: false,
      })),
      {
        height: 260,
        xaxis: { type: "date" },
        yaxis: { autorange: "reversed" },
      }
    );

    const baseDate = Date.parse("2026-10-13T00:00:00Z");
    const fmtDateISO = (ms) => new Date(ms).toISOString().slice(0, 10);
    const fmtShortDate = (ms) =>
      new Date(ms).toLocaleDateString("en-US", { month: "short", day: "2-digit", timeZone: "UTC" });
    const folds = [];
    for (let i = 3; i < 7; i++) {
      const step = `Step ${i - 2}`;
      const trainEnd = baseDate + i * 7 * MS_DAY;
      const testEnd = baseDate + (i + 1) * 7 * MS_DAY;
      folds.push([step, baseDate, trainEnd, "train"]);
      folds.push([step, trainEnd, testEnd, "test"]);
    }
    renderPlot(
      panel.querySelector("#chart-walk-forward"),
      folds.map(([name_, startMs, endMs, kind]) => ({
        y: [name_],
        x: [endMs - startMs],
        base: [fmtDateISO(startMs)],
        type: "bar",
        orientation: "h",
        marker: { color: kind === "train" ? GREY : BLUE },
        hovertemplate: `${kind}: ${fmtShortDate(startMs)} to ${fmtShortDate(endMs)}<extra></extra>`,
        showlegend: false,
      })),
      {
        height: 240,
        xaxis: { type: "date" },
        yaxis: { autorange: "reversed" },
        layout: { barmode: "overlay" },
      }
    );
  }

  // ------------------------------------------------------------------ Tab routing & init
  const tabRenderers = {
    research: renderResearchTab,
    markets: renderMarketsTab,
    prediction: renderPredictionTab,
    simulation: renderSimulationTab,
    methods: renderMethodsTab,
  };

  function activateTab(tabId, updateHash = true) {
    if (!TABS.includes(tabId)) tabId = "research";
    document.querySelectorAll(".tab").forEach((btn) => {
      const active = btn.dataset.tab === tabId;
      btn.setAttribute("aria-selected", String(active));
    });
    document.querySelectorAll(".tab-panel").forEach((panel) => {
      const active = panel.id === `panel-${tabId}`;
      panel.hidden = !active;
      if (active) {
        if (!renderedTabs.has(tabId)) {
          tabRenderers[tabId](panel);
          renderedTabs.add(tabId);
        }
        requestAnimationFrame(() => resizeChartsIn(panel));
      }
    });
    if (updateHash) {
      history.replaceState(null, "", `#${tabId}`);
    }
  }

  async function init() {
    document.querySelectorAll(".tab").forEach((btn) => {
      btn.addEventListener("click", () => activateTab(btn.dataset.tab, true));
    });
    window.addEventListener("hashchange", () => {
      const h = location.hash.replace(/^#/, "");
      if (TABS.includes(h)) activateTab(h, false);
    });
    window.addEventListener("resize", () => {
      const active = document.querySelector(".tab-panel:not([hidden])");
      if (active) resizeChartsIn(active);
    });

    try {
      D = await loadAllData();
      const META = D.meta;
      document.getElementById("standfirst").textContent =
        `We replayed ${(META.trades / 1e6).toFixed(2)} million trades to see what market makers earn. ` +
        `All three strategies we tested lost money in our main simulation.`;
      document.getElementById("footer-meta").textContent =
        `Results regenerated ${META.results_regenerated_utc.slice(0, 10)} (commit ${META.commit}) · historical research, not trading advice.`;

      const initialHash = location.hash.replace(/^#/, "");
      activateTab(TABS.includes(initialHash) ? initialHash : "research", false);
    } catch (err) {
      const box = document.getElementById("load-error");
      box.hidden = false;
      box.textContent =
        `Could not load the research data (${err.message}). If opening locally, serve this directory over HTTP (e.g. python3 -m http.server).`;
      document.getElementById("footer-meta").textContent = "historical research, not trading advice.";
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
