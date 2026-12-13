"""Demand-proof momentum bot for the Pump.fun 6h paper replay.

Idea: most new bonding curves die quietly. Instead of sniping every
create, this bot waits until a coin proves real demand -- several
trades, meaningful SOL in the real reserve, and a price already lifted
off its birth level -- then rides a small fixed stake with hard exits:
take-profit, stop-loss, a trailing stop once in profit, and a time box
so capital keeps rotating across at least twenty distinct coins.
Fully deterministic: no clock, no randomness, sorted iteration only.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bot  # noqa: E402

SOL = makefun_bot.LAMPORTS_PER_SOL
STAKE = SOL * 8 // 100          # 0.08 SOL per entry, small enough to rotate
MIN_BUY = SOL // 100            # never bother below 0.01 SOL (guardrail)
MIN_REAL_QUOTE = SOL * 3 // 2   # demand proof: >= 1.5 SOL in real reserve
MIN_TRADES = 8                  # demand proof: at least 8 trades seen
MIN_LIFT_BPS = 1200             # price at least +12% above birth price
MAX_LIFT_BPS = 15000            # ...but not already +150% (too late)
TAKE_PROFIT_BPS = 6000          # sell at +60% versus entry price
STOP_LOSS_BPS = -2500           # sell at -25% versus entry price
TRAIL_ARM_BPS = 3000            # trailing stop arms after +30%
TRAIL_DROP_BPS = 2800           # sell if price falls 28% from its peak
TIME_BOX_SLOTS = 1100           # force-exit after ~7 minutes of slots
SLIPPAGE_BPS = 2500

birth_price = {}   # mint -> first price seen (quote per token, scaled)
peak_price = {}    # mint -> highest price while held / watched
entry_price = {}   # mint -> price when our buy was decided
entry_slot = {}    # mint -> slot when our buy was decided
decided = set()    # mints already bought or permanently skipped


def price_of(curve):
    if curve is None or curve.virtual_token_reserves <= 0:
        return None
    return curve.virtual_quote_reserves * 10**12 // curve.virtual_token_reserves


def watch(state, batch):
    for event in batch["events"]:
        mint = event["mint"]
        curve = state.curves.get(mint)
        price = price_of(curve)
        if price is None:
            continue
        if mint not in birth_price:
            birth_price[mint] = price
            peak_price[mint] = price
        elif price > peak_price[mint]:
            peak_price[mint] = price


def sell_orders(state, budget):
    orders = []
    for mint in sorted(state.positions):
        if len(orders) >= budget:
            break
        holding = state.positions[mint]
        curve = state.curves.get(mint)
        price = price_of(curve)
        if holding.token_amount <= 0 or price is None:
            continue
        if curve is not None and curve.complete:
            continue
        base = entry_price.get(mint) or birth_price.get(mint) or price
        change_bps = (price - base) * 10000 // base if base else 0
        peak = peak_price.get(mint, price)
        drop_bps = (peak - price) * 10000 // peak if peak else 0
        held_slots = state.slot - entry_slot.get(mint, state.slot)
        reason = (
            change_bps >= TAKE_PROFIT_BPS
            or change_bps <= STOP_LOSS_BPS
            or (change_bps >= TRAIL_ARM_BPS and drop_bps >= TRAIL_DROP_BPS)
            or held_slots >= TIME_BOX_SLOTS
        )
        if reason:
            orders.append({
                "side": "sell",
                "mint": mint,
                "token_amount": holding.token_amount,
                "max_slippage_bps": SLIPPAGE_BPS,
            })
            entry_price.pop(mint, None)
            entry_slot.pop(mint, None)
    return orders


def buy_orders(state, batch, budget):
    caps = state.hello["caps"]
    tx = state.tx_fee_lamports()
    free = state.free_cash_lamports()
    slots = caps["max_open_positions"] - state.committed_position_count()
    orders = []
    seen_now = []
    for event in batch["events"]:
        if event["mint"] not in seen_now:
            seen_now.append(event["mint"])
    for mint in seen_now:
        if len(orders) >= budget or slots <= 0:
            break
        if mint in decided or mint in state.positions:
            continue
        curve = state.curves.get(mint)
        price = price_of(curve)
        if curve is None or price is None or curve.complete:
            continue
        birth = birth_price.get(mint)
        if not birth:
            continue
        lift_bps = (price - birth) * 10000 // birth
        if lift_bps > MAX_LIFT_BPS:
            decided.add(mint)  # move already happened; skip for good
            continue
        if curve.trades < MIN_TRADES:
            continue
        if curve.real_quote_reserves < MIN_REAL_QUOTE:
            continue
        if lift_bps < MIN_LIFT_BPS:
            continue
        cap = state.max_buy_lamports(mint)
        amount = min(cap, STAKE)
        if amount < MIN_BUY or free < amount + tx:
            continue
        orders.append({
            "side": "buy",
            "mint": mint,
            "quote_lamports": amount,
            "max_slippage_bps": SLIPPAGE_BPS,
        })
        decided.add(mint)
        entry_price[mint] = price
        entry_slot[mint] = state.slot
        peak_price[mint] = max(peak_price.get(mint, price), price)
        free -= amount + tx
        slots -= 1
    return orders


def on_batch(state, batch):
    watch(state, batch)
    budget = state.hello["caps"]["max_orders_per_batch"]
    orders = sell_orders(state, budget)
    orders += buy_orders(state, batch, budget - len(orders))
    return orders


if __name__ == "__main__":
    makefun_bot.run(on_batch)
