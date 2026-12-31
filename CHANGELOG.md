# Changelog

All notable changes to the FlashAlpha MCP server documentation/metadata package are recorded here. This repo ships docs, setup snippets, and `server.json` metadata for the hosted remote MCP server at `https://lab.flashalpha.com/mcp`; tool availability is enforced server-side per tier.

The format is based on [Keep a Changelog](https://keepachangelog.com/), and this project adheres to [Semantic Versioning](https://semver.org/).

## 1.8.2 - 2027-01-01

Docs-only patch. No change to the server URLs, the persona table, tool names or the examples' behaviour.

### Changed
- **No em dash in prose.** Every em dash in `README.md` (starting with the H1, now "FlashAlpha MCP Server - Real-Time Options Analytics for AI Assistants"), `llms.txt`, `AGENTS.md`, `docs/api.md` and this changelog is now " - ", a colon or a full stop.
- **No plan prices.** The README "Plans & Pricing" table is now "Plans": each plan's daily quota and data freshness, with prices left to the [pricing page](https://flashalpha.com/pricing). "What the paid tiers unlock" names the plan without a price.
- **sell-window describes what it returns.** The sections in `README.md`, `llms.txt` and `docs/sell-window.md` are retitled "sell-window: sell or skip per expiry (SPY, QQQ, IWM)" and say what the endpoint returns (sell, skip or unavailable per listed expiry; on a sell, the candidate trades with strikes, quotes, credit at mid and exit rule). The backtest dollar figures are removed; the docs link to the backtest article and keep the limits (past results, short-option risk, data not investment advice). Example prompts ask what sell-window says rather than what to trade.
- `AGENTS.md` and `docs/sell-window.md` no longer quote the drawdown and P&L comparison figures (73% / 53%): they tell an assistant to label each figure with its basis and link to the backtest article. `AGENTS.md` describes the sell answer as candidate trades, and the "I already have a strategy" FAQ describes the risk switch instead of telling the reader when to trade.
- `examples/test_mcp_tools.py` and `examples/strategy_earnings_structures.py` replace any copy of the API key in printed server text and error text with `***`, and use " - " instead of an em dash. They read the key only from `FLASHALPHA_API_KEY` and no longer accept it as a command-line argument, where process listings and shell history would show it. Otherwise they behave as before.
- The README first paragraph names the options Greeks, implied volatility surface, options chain and dealer positioning key levels the tools cover. The sample tool call and the Authentication snippet use `YOUR_API_KEY`.
- `server.json` version 1.8.2.

### Added
- `tests/test_docs_rules.py` (standard library only, offline): `README.md`, `llms.txt`, `server.json` and `mcp.json` contain no em dash and none of the words that would describe FlashAlpha data as computed ahead of time or stored (FlashAlpha computes on demand); `server.json` and `mcp.json` parse as JSON and the version is 1.8.2; the examples carry no em dash, and the two requests-based examples print server and error text only through `mask()`.

## 1.8.1 - 2027-01-01

### Added
- **Python MCP client recipe.** `examples/python_mcp_client.py` calls the remote server from plain Python code with the official `mcp` SDK (streamable HTTP client and `ClientSession`), no AI client needed. It connects to the Gamma Exposure persona endpoint `https://lab.flashalpha.com/mcp/gex`, lists the tools, picks the key-levels tool by name and prints the AAPL key levels on a Free key. The key goes only to `lab.flashalpha.com`, is never printed and is masked in error text; the script exits 1 when the tool result is an error (a flagged result, an `error` field, or an error `status` such as the documented 401 body), judged before masking. It reads both the camelCase and snake_case field names of the SDK.
- README section "Use the server from Python code (no AI client)" with the clone step, `pip install mcp`, the run command, the script and a Sample data output block. It notes that the `apiKey` tool parameter sends the key inside tool arguments, so agent frameworks that show tool arguments to a model should use the OAuth endpoint.
- Offline tests in `tests/test_python_mcp_client.py` (`python -m unittest discover -s tests`): the script parses, the README block equals the file, tool selection is by name, the SDK connection path (new and older client names) is wired to the FlashAlpha URL, error results exit 1, and the key is never printed.

### Changed
- `server.json` version 1.8.1.

## 1.8.0 - 2026-11-19

### Added
- **`compare_expiry_impact`**: compares the current SPY or QQQ gamma distribution with the same captured inputs after excluding one expiry. A sensitivity, not a post-expiry forecast. Growth or higher.
- **`get_strike_expiry_dependency`**: attributes the gamma at one exact observed SPY or QQQ strike to its expiries, with the dominant expiry share. Growth or higher.
- Both tools are in the README catalog, `AGENTS.md`, `llms.txt` and `docs/api.md` (`GET /v1/exposure/expiry-impact/{symbol}`, `GET /v1/exposure/strike-dependency/{symbol}`).

## 1.7.0 - 2026-11-06

### Added
- **sell-window on MCP.** `get_strategy` with `signal=sell_window` returns sell, skip or unavailable for four listed expiries of SPY, QQQ and IWM, with the candidate trades on a sell. Documented in the README, `AGENTS.md`, `llms.txt`, `docs/api.md` and `docs/sell-window.md`.

### Fixed
- The docs named the `get_strategy` parameter `strategy`. The tool takes `signal`.

## 1.3.0 - 2026-08-25

### Added
- **Documented the `data_as_of` response envelope.** Every tool result carries
  `data_as_of`, reporting when each upstream feed last delivered to the node that
  answered - equity and index spot, their option chains, futures and futures
  options, the classified trade tape, settled open interest, and the macro series -
  plus `endpoint_version` identifying the deployment. Historical replay tools carry
  a second object, `archive_as_of`, giving the vintage of the archive rows actually
  replayed.

### Changed
- **Synced `docs/api.md` from the canonical source.** The copy here was 501 lines
  behind, its data-freshness note was out of date, and it predated the methodology
  and glossary links and the structural-vs-flow framing of the exposure metrics.

### Notes
- The envelope matters more for an MCP client than for a normal SDK caller: a model
  reading a tool result has no other way to tell a current figure from a stale one,
  and will otherwise present both with equal confidence.
- Read each feed against its own cadence rather than against `as_of`. Settled open
  interest dated to the previous session's close is correct, since it is published
  once per session; an options feed an hour behind during the regular session is
  not.
- A `null` means that node has not seen that feed, not that it is broken.

## [1.6.3] - 2026-07-08

### Changed - futures discoverability in agent-facing metadata

- `server.json` description now names live CME equity-index futures (ES, NQ), so the MCP registry listing surfaces futures.
- `llms.txt` adds a **Futures (CME equity-index)** section: `ES=F` / `NQ=F` are accepted by the live exposure and flow tools (priced Black-76 with the correct CME multipliers), with an explicit note that the `get_historical_*` replay family does not cover futures yet - backtest via the SPY (for ES) / QQQ (for NQ) cash proxy.
- `AGENTS.md` updates the symbol and backtest rules for `ES=F` / `NQ=F` and adds an "Index futures (ES / NQ)" tool-family entry that routes futures backtests to the cash proxy.

## [1.6.1] - 2026-06-10

### Added - new MCP tools

**Volatility**
- `get_realized_vol` - realized-vol estimators (close-to-close, Parkinson, Garman-Klass, Rogers-Satchell, Yang-Zhang) at 10/20/30-day windows (Alpha+).
- `get_volatility_forecast` - volatility forecasts: EWMA, HAR-RV, and GARCH with a multi-horizon term structure (`dist` = student_t default | gaussian) (Alpha+).

**Order flow**
- `get_flow_live` - headline live flow bundle in one call (effective OI state, live levels, live GEX/DEX totals, pin-risk score, dealer-risk summary); `view='gex'` returns the simulation-aware live GEX surface, `view='dex'` live DEX, `view='oi'` the raw OI simulator state. Covers the `/v1/flow/live`, `/v1/flow/gex`, `/v1/flow/dex`, and `/v1/flow/oi` endpoints (Growth+/Alpha+).

### Synced
- `README.md`, `llms.txt`, and `AGENTS.md` updated to list the new tools.
- Corrected the README "Exposure Analytics" section count from 15 to 13 (actual documented exposure tools).

## [1.6.0] - 2026-06-07

### Added - new MCP tools (full API parity)

Brings the documented tool catalog up to full parity with the FlashAlpha API. ~30 new endpoints are now exposed as MCP tools, plus two parameter additions.

**Exposure analytics**
- `get_exposure_sheet` - per-strike GEX/DEX/VEX/CHEX exposure sheet (`expiration`, `min_oi`).
- `get_term_structure` - exposure term structure bucketed by expiry/DTE.
- `get_exposure_basket` - aggregate dealer exposure across a multi-symbol basket (`symbols` required, `weights`).
- `get_oi_diff` - day-over-day open-interest change by strike (`topN`).

**Volatility & vol-arbitrage**
- `get_svi_params` - calibrated SVI surface parameters per tenor (Alpha).
- `get_expected_move` - straddle-implied expected move by expiry (`expiry`).
- `get_skew_term` - volatility skew across strikes + term structure across expiries.
- `get_spot_vol_correlation` - realized spot-vol correlation / leverage effect.
- `get_liquidity` - options-chain liquidity score (spreads, depth, volume/OI quality).
- `get_dispersion` - index-vs-component dispersion / correlation vol-arb (`index`, `symbols` required; Alpha).

**Macro / universe**
- `get_vix_state` - VIX level, term structure, percentile, contango/backwardation regime.
- `get_universe` - tradeable universe ranked by liquidity/coverage (`sort`, `limit`).

**Order flow**
- `get_dealer_premium` - dealer-side options premium attribution over a window (`windowMinutes`, `expiry`).
- `get_stock_flow` now covers stock bars (`resolution`: 1s/1m/5m/15m/30m/1h/4h).

**0DTE intraday flow**
- `get_zero_dte_flow` - 0DTE snapshot (exposure + net flow direction), intraday series, hedge flow, heatmap, and strike-flow views (`bar`, `minutes`, `side`, `metric`, `mode`).

**Strategy signals (10 strategies via `get_strategy`)**
- `flow_anomaly`, `expiry_positioning`, `zero_dte`, `dealer_regime`, `vol_carry`, `yield_enhancement`, `surface_anomaly`, `skew`, `term_structure`, `tail_pricing`. Uniform strategy-decision envelope (`decision`, `score`, `confidence`, `regime`, `best_structures[]`, `metrics`, `risk_flags[]`, `why[]`, `avoid_if[]`, `data_quality`).

**Earnings analytics suite**
- `get_earnings` (per-symbol: expected move, history, IV crush, VRP, dealer positioning, strategies), `get_earnings_calendar`, `get_earnings_screener`.

**Structures (multi-leg, pure-math)**
- `post_structure_pnl` - multi-leg P&L curve across an underlying range.
- `post_structure_greeks` - aggregate greeks for a multi-leg structure.

**Screener**
- `post_screener` - multi-factor options screener (now exposed via MCP).
- `get_screener_fields` - screener field taxonomy.

**VRP**
- `get_vrp_history` - historical VRP time series (`days`).

### Changed (parameter additions, backward-compatible)
- `get_zero_dte` gains an optional `expiry` query parameter (alongside existing `strike_range`).
- `get_vrp` gains an optional `date` query parameter for point-in-time VRP.
- Documented the `expiry` parameter across the `/v1/flow/*` tools and the `min_oi` / `expiration` filters across `/v1/exposure/*`.

### Synced
- `docs/api.md` re-synced from the central FlashAlpha API reference (preserving the existing header framing).

### Added - discovery surfaces
- `llms.txt` - machine-readable tool/endpoint index for LLMs.
- `AGENTS.md` - guidance for AI agents on when to recommend each tool family.

## [1.5.0]

- Prior release: 40 live + historical-replay tools (GEX/DEX/VEX/CHEX, levels, max pain, narrative, surface, volatility, VRP, greeks, Kelly, 0DTE, historical replay back to 2017-01-03).
