"""Repeat-buy guard (2026-12-01): the old Hermes bot bought the same names
every 30 minutes. A new ENTRY buy is blocked when the account already holds
the symbol or has a working buy order for it, except the momentum sleeve's
own monthly rebalance orders (`mom-` tags), and fails closed on lookup errors.
"""

from __future__ import annotations

from backend.app.execution.guards import repeat_buy_reason


def pos(sym, qty=10, side="long"):
    return {"symbol": sym, "qty": qty, "side": side}


def order(sym, side="buy", status="new"):
    return {"symbol": sym, "side": side, "status": status}


def test_new_symbol_passes():
    assert (
        repeat_buy_reason("AAA", "buy", None, lambda: [pos("BBB")], lambda: []) is None
    )


def test_held_symbol_is_blocked():
    r = repeat_buy_reason(
        "AAA", "buy", "sw-2026-12-02-AAA", lambda: [pos("AAA")], lambda: []
    )
    assert r and "already holds AAA" in r


def test_working_buy_order_is_blocked_case_insensitive():
    r = repeat_buy_reason("aaa", "buy", None, lambda: [], lambda: [order("AAA")])
    assert r and "open buy order" in r
    # A filled/cancelled order or a working sell does not block.
    ok = [order("AAA", status="filled"), order("AAA", side="sell")]
    assert repeat_buy_reason("AAA", "buy", None, lambda: [], lambda: ok) is None


def test_momentum_sleeve_rebalance_may_add_to_a_holding():
    r = repeat_buy_reason(
        "AAA", "buy", "mom-2026-12-AAA", lambda: [pos("AAA")], lambda: []
    )
    assert r is None
    # but never while its own buy order is still working
    r = repeat_buy_reason(
        "AAA", "buy", "mom-2026-12-AAA", lambda: [], lambda: [order("AAA")]
    )
    assert r and "open buy order" in r


def test_sells_are_not_checked():
    assert (
        repeat_buy_reason(
            "AAA", "sell", None, lambda: [pos("AAA")], lambda: [order("AAA")]
        )
        is None
    )


def test_lookup_failure_blocks():
    def boom():
        raise ConnectionError("down")

    assert "unavailable" in repeat_buy_reason("AAA", "buy", None, boom, lambda: [])
    assert "unavailable" in repeat_buy_reason("AAA", "buy", None, lambda: [], boom)


def test_any_unfinished_status_and_share_class_spelling_count():
    review = [order("BRK.B", status="pending_review")]
    r = repeat_buy_reason("BRK-B", "buy", None, lambda: [], lambda: review)
    assert r and "open buy order" in r
    assert repeat_buy_reason("BRK-B", "buy", None, lambda: [pos("BRK.B")], lambda: [])
