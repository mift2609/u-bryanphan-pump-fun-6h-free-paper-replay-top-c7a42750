# Demand-Proof Momentum — Pump.fun 6h Free Paper Replay

[![make.fun](https://make.fun/badge/u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750)
[![rank](https://make.fun/badge/u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750/mift2609/u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750/rank.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750)
[![reward](https://make.fun/badge/u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750/mift2609/u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750/reward.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750)

A deterministic paper-trading bot for make.fun's `pumpfun-replay`
harness (`pumpfun-forward-6h`, ranked by net PnL).

## Strategy

Most new bonding curves die quietly, so the bot never snipes a create.
It waits for demand proof — at least 8 trades, at least 1.5 SOL in the
real quote reserve, and a price lifted 12–150% above its birth price —
then buys a fixed 0.08 SOL stake (capped by the harness size cap).

Exits are hard rules, checked every batch:

- take-profit at +60% versus entry price,
- stop-loss at −25%,
- a trailing stop that arms after +30% and sells on a 28% fall from peak,
- a time box of 1100 slots so capital rotates across many coins
  (the guardrail wants round trips on at least 20 distinct mints).

No clock, no randomness, sorted iteration: two executions produce
byte-identical action logs.

## Run

```bash
PYTHONHASHSEED=0 python3 -P -s main.py
```

`vendor/makefun_bot.py` is the kit's Python SDK shim, copied unchanged.
