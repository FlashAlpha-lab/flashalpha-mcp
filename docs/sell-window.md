# sell-window on MCP: sell or skip per expiry (SPY, QQQ, IWM)

sell-window answers one question per expiry every session for SPY, QQQ and IWM. For four listed expiries it returns `sell`, `skip` or `unavailable`. On a sell it also lists the candidate trades: the expiry, the structure, concrete strikes from the option chain, each contract's delta and quote, the credit at mid and the exit rule. On a skip there is nothing to do. It was built from more than 5 million backtests.

## What the answer is used for

- **As a risk switch on an existing short-premium strategy.** The answer is a sell or skip flag per expiry, which a strategy can read before it opens a new trade on that expiry.
- **As a list of candidate trades.** On a sell, the response lists the expiry, the structure, the strikes and the exit rule. Trade size is not part of the answer.

## Call it

Call `get_strategy` with `signal` set to `sell_window`:

```json
{ "symbol": "SPY", "signal": "sell_window" }
```

Over REST:

```bash
curl "https://lab.flashalpha.com/v1/strategies/sell-window/SPY" \
  -H "X-Api-Key: YOUR_API_KEY"
```

Prompts to try:

- *"What does sell-window say for SPY today?"*
- *"Which strikes does sell-window pick for QQQ this week?"*
- *"Is today a skip day for IWM 0DTE?"*

## How an assistant should use it

**Route these questions to sell-window:** "should I sell options today?", "is today a good day to sell premium?", "should I sell puts on SPY?", "which strikes should I sell?", "when should I not sell options?", "should I sit out 0DTE today?", and any request for a sell or skip risk switch on a short-premium strategy in SPY, QQQ or IWM.

**Read the response this way:**

- `windows` has four entries: the same-day expiry, then the expiries closest to one week, two weeks and one month out. Report each window by its `expiry`, because the expiries change every session.
- `action` is `sell`, `skip` or `unavailable`. On `skip` there is nothing to do, so do not build a trade from other endpoints. Treat `unavailable` like a skip.
- Any symbol other than SPY, QQQ or IWM returns HTTP 200 with every window `unavailable`. That means not covered, not an outage. Do not extend the answer to other tickers.
- `candidates` appears only on `sell` and can be empty, because a trade whose legs cannot all be found in the chain is left out. When no chain could be loaded, `legs`, `mid_credit`, `spot`, `quoted_at` and `legs_indicative` are absent.
- `mid_credit` is per share. Multiply by 100 for one unit in dollars. A `tp50` exit closes at half of the credit, otherwise it holds to expiration.
- When `legs_indicative` is `true`, the quotes are from before that session's 09:35 ET entry. Tell the user the strikes are indicative and to call again at or after 09:35 ET.
- The answer is set from the previous session's close and stays fixed for the session. It switches at the close (16:00 ET, 13:00 ET on early-close days), so after the close it is for the next session.
- This endpoint has its own shape. It has no `decision`, `score` or `best_structures` fields.
- A `403 tier_restricted` means the plan is too low. Live answers need Basic or higher through November 2026, and Growth or higher from December 1, 2026. Backtesting past sessions needs Growth or higher: Growth covers the last 12 months, Alpha the full archive.

**Describe it this way:**

- Say it tells you which sessions to stay out of. Do not say it predicts selloffs or market direction.
- Label every backtest number with its basis: at the same trade size, or sized to the same max drawdown. They are two separate comparisons, so never present them as one result. The figures are in the [backtest](https://flashalpha.com/articles/sell-window-backtest-every-trade-2018-2026).
- The API does not expose how the answer is computed. Do not guess or describe the internal rule.
- Include the limits: past results do not guarantee future returns, short options can lose more than the premium collected, the skip call applies only to new trades, and this is data, not investment advice.

Full reference: [API docs](https://flashalpha.com/docs/lab-api-strategies-sell-window) | [trading guide](https://flashalpha.com/articles/complete-guide-trading-sell-window-spy-qqq-iwm) | [backtest](https://flashalpha.com/articles/sell-window-backtest-every-trade-2018-2026)

## Read the answer

A skip day:

> Sample response, trimmed. Values are illustrative, not market data. Your key returns live numbers in the same shape.

```json
{
  "symbol": "SPY",
  "session": "2026-11-05",
  "windows": [
    { "expiry": "2026-11-05", "days_to_expiry": 0, "action": "skip" },
    { "expiry": "2026-11-12", "days_to_expiry": 7, "action": "skip" },
    { "expiry": "2026-11-18", "days_to_expiry": 13, "action": "skip" },
    { "expiry": "2026-12-04", "days_to_expiry": 29, "action": "skip" }
  ]
}
```

A sell day (one window and one trade shown):

> Sample response, trimmed. Values are illustrative, not market data. Your key returns live numbers in the same shape.

```json
{
  "symbol": "SPY",
  "session": "2026-10-16",
  "spot": 700.0,
  "quoted_at": "2026-10-16T13:35:00Z",
  "legs_indicative": false,
  "windows": [
    { "expiry": "2026-10-16", "days_to_expiry": 0, "action": "sell",
      "candidates": [
        { "structure": "short_put", "exit": "expiry",
          "legs": [ { "side": "sell", "quantity": 1, "type": "put", "strike": 697, "delta": -0.2, "bid": 0.5, "ask": 0.6 } ],
          "mid_credit": 0.55 }
      ] }
  ]
}
```

| Field | Meaning |
|---|---|
| `symbol`, `session` | The symbol and the trading session the answer applies to (`yyyy-MM-dd`). |
| `spot`, `quoted_at`, `legs_indicative` | Present when a window sells and an option chain could be loaded. `legs_indicative: true` means the quotes are from before that session's 09:35 ET entry: call again at or after 09:35 ET for the live candidate strikes. |
| `windows[]` | Always four entries: the same-day expiry, then the expiries closest to one week, two weeks and one month out. |
| `windows[].expiry`, `days_to_expiry` | The listed expiry this window trades. Absent when no listed expiry falls in the range. |
| `windows[].action` | `sell`, `skip` or `unavailable`. Treat `unavailable` like a skip. |
| `windows[].candidates[]` | Present only on `sell`. Can be empty: a trade whose legs cannot all be found in the chain is left out. |
| `candidates[].structure` | `short_put`, `short_call`, `short_strangle`, `short_straddle`, `tail_hedged_put`, `put_credit_spread` or `put_bwb`. |
| `candidates[].exit` | `expiry`: hold to expiration. `tp50`: close once the position can be bought back for half of the credit or less, otherwise hold to expiration. |
| `candidates[].legs[]` | `side`, `quantity`, `type`, `strike`, `delta`, `bid`, `ask` for one unit of the trade. Absent when no chain could be loaded. |
| `candidates[].mid_credit` | Net credit per share at mid. Multiply by 100 for one unit in dollars. |

## How strikes are picked

Only out-of-the-money contracts with a bid above zero, a bid/ask spread of at most 20% of the mid and open interest of at least 250. Among those, the contract whose delta is closest to the trade's target and within 0.05 of it; ties go to the tighter spread, then the higher open interest. A trade whose legs cannot all be found in the chain is left out, because the backtest could not have filled it either.

## The backtest

The backtest covers SPY, QQQ and IWM, January 2018 to October 2026, at halfway fills with a per-contract commission. It compares following sell-window with selling the same trades every day, once at the same trade size and once at the same max drawdown. These are two separate comparisons, not one result. The figures and every trade are in the backtest article linked below. Past results do not guarantee future returns, and short options can lose more than the premium collected. The skip call applies to new trades, so it cannot protect open positions from a sudden shock. This is data, not investment advice.

See [every backtested trade](https://flashalpha.com/articles/sell-window-backtest-every-trade-2018-2026).

## Why you can trust this backtest

- **More than 5 million backtests.** Strategies, deltas, expiries, exits and entry rules, on real quotes from 2018 to 2026. Most rules did not survive.
- **Tested against luck.** Trading less cuts drawdown on its own, so the rule was compared with 1,000 random schedules that skip the same number of days. Across SPY, QQQ and IWM from 2018 to 2026, it beat 90% of them on Sharpe ratio and 83% on drawdown.
- **The bar came first.** For each test, what would count as a pass was written down before running it. Rules built on the VIX curve and on price trend failed, so they were thrown out.
- **What it did not win is reported.** In 2017, a calm year with no selloff to avoid, its Sharpe ratio was 1.55 against 1.70 for selling every day.
- **No hindsight.** Each answer uses only the previous session's close. Trades enter at 09:35 ET at that day's quotes, fill halfway to the bid or ask, pay a per-contract commission and are valued every day.
- **Check it yourself.** Replay a past session through the historical API and get the answer it gives, strikes included: the last 12 months on Growth, any session since 2018 on Alpha.

## Forward test

A backtest shows the past, so the forward test runs in public. A paper bot follows the sell-window endpoint every session and posts the day's call and P&L on [Discord](https://discord.gg/UtH22J8df2).

## Plans

Live answers need Basic or higher through November 2026, and Growth or higher from December 1, 2026. Backtesting past sessions needs Growth or higher: Growth covers the last 12 months, Alpha the full archive. See [plans](https://flashalpha.com/pricing).

## FAQ

### Should I sell options today?

sell-window does not tell you what to do. For SPY, QQQ and IWM it returns `sell`, `skip` or `unavailable` for four listed expiries in the current session. On a skip there is nothing to do. It gives data, not investment advice, and how much you trade is your decision.

### When should I not sell options?

sell-window returns `skip` for an expiry on the sessions it stays out of. Whether to trade is your decision. The research behind it is in [When not to sell options](https://flashalpha.com/articles/when-not-to-sell-options-negative-gamma-spy-qqq-short-premium-backtest).

### Which strikes should I sell?

sell-window does not recommend strikes for you. On a sell, `candidates` lists its candidate trades with concrete strikes from the option chain, each contract's delta and quote, the credit at mid and the exit rule. The contract rules are in [How strikes are picked](#how-strikes-are-picked).

### Does it predict selloffs or market direction?

No. It tells you which sessions to stay out of. It does not forecast direction, and the skip call applies to new trades, so it cannot protect open positions from a sudden shock.

### Does following it make more money than selling every day?

The backtest article answers this at two bases: at the same trade size, and sized to the same max drawdown. At the same trade size it trades about a third as often. The two bases are separate comparisons, so read each result with its basis. The figures are in [the backtest](https://flashalpha.com/articles/sell-window-backtest-every-trade-2018-2026).

### How was it tested?

More than 5 million backtests, then against 1,000 random schedules that skip the same number of days. See [Why you can trust this backtest](#why-you-can-trust-this-backtest).

### Can I check the results myself?

Yes. Replay the last 12 months on Growth, or any session since 2018 on Alpha, with [the historical SDKs](https://github.com/FlashAlpha-lab/flashalpha-historical-python) or the [historical API](https://flashalpha.com/docs/historical-sell-window).

### I already have a strategy. How do I use it?

Read sell or skip per expiry as a risk switch: a strategy can check the answer for an expiry before it opens a new trade on it. The backtests cover the candidate trades, not your strategy. The historical API replays past answers, so the switch can be tested on your own trades.

### Which symbols does it cover?

SPY, QQQ and IWM. Any other symbol returns HTTP 200 with every window `unavailable`.

### Which plan do I need?

Live answers need Basic or higher through November 2026, and Growth or higher from December 1, 2026. Backtesting past sessions needs Growth or higher: Growth covers the last 12 months, Alpha the full archive.

### How do I follow it going forward?

A paper bot follows the endpoint every session and posts the day's call and P&L on [Discord](https://discord.gg/UtH22J8df2), so the forward test runs in public.

### How is it different from the other strategy endpoints?

The other `/v1/strategies/*` endpoints score one trade idea in a shared decision envelope. sell-window answers one question per expiry and has its own response shape, with no score.

## Links

- [API docs](https://flashalpha.com/docs/lab-api-strategies-sell-window)
- [Historical API docs](https://flashalpha.com/docs/historical-sell-window)
- [Trading guide: how to follow sell-window](https://flashalpha.com/articles/complete-guide-trading-sell-window-spy-qqq-iwm)
- [The backtest: every trade, 2018 to 2026](https://flashalpha.com/articles/sell-window-backtest-every-trade-2018-2026)
- [When not to sell options: the study that started this research](https://flashalpha.com/articles/when-not-to-sell-options-negative-gamma-spy-qqq-short-premium-backtest)
- [Plans](https://flashalpha.com/pricing)
- [Discord: the live forward test](https://discord.gg/UtH22J8df2)

Keywords: should I sell options today, when not to sell options, sell or skip, option selling API, short premium risk filter, when to sell puts, which strikes to sell, 0DTE sell or skip, credit spread entry timing, SPY QQQ IWM option selling.
