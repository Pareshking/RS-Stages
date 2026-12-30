import pandas as pd

from rs_stages.actions import action_for, action_reason


def row(**kwargs):
    base = {
        "Stage": "Stage 2 — Advancing",
        "RS_Score": 85,
        "U_D": 1.0,
        "Breakout": False,
        "Breakout_Confirmed": False,
        "Extended_20Pct": False,
        "Below_50DMA": False,
    }
    base.update(kwargs)
    return pd.Series(base)


def test_stage4_always_sell():
    assert action_for(row(Stage="Stage 4 — Declining", RS_Score=99)) == "SELL"


def test_stage3_holds_leaders_and_sells_laggards():
    assert action_for(row(Stage="Stage 3 — Topping", RS_Score=80)) == "HOLD"
    assert action_for(row(Stage="Stage 3 — Topping", RS_Score=79)) == "REDUCE"
    assert action_for(row(Stage="Stage 3 — Topping", RS_Score=50)) == "REDUCE"
    assert action_for(row(Stage="Stage 3 — Topping", RS_Score=49)) == "SELL"
    assert action_for(row(Stage="Stage 3 — Topping", RS_Score=float("nan"))) == "REDUCE"


def test_stage1_watch_bands():
    assert action_for(row(Stage="Stage 1 — Basing", RS_Score=90)) == "WATCH★"
    assert action_for(row(Stage="Stage 1 — Basing", RS_Score=65)) == "WATCH"
    assert action_for(row(Stage="Stage 1 — Basing", RS_Score=30)) == "AVOID"


def test_a_stage2_leader_is_a_buy_and_in_buy_range_a_star_buy():
    assert action_for(row(RS_Score=80)) == "BUY"
    assert action_for(row(RS_Score=80, In_Buy_Range=True)) == "BUY★"


def test_a_leader_under_its_50_session_average_is_held():
    assert action_for(row(RS_Score=95, Below_50DMA=True, In_Buy_Range=True)) == "HOLD"


def test_volume_and_extension_do_not_change_the_action():
    """Neither marked stocks that did worse afterwards (D-2.4.0)."""
    assert action_for(row(RS_Score=95, U_D=0.3, Extended_20Pct=True)) == "BUY"
    assert action_for(row(RS_Score=60, U_D=0.3)) == "HOLD"


def test_stage2_without_leadership_is_never_a_buy():
    assert action_for(row(RS_Score=79, Breakout_Confirmed=True, In_Buy_Range=True)) == "HOLD"
    assert action_for(row(RS_Score=49)) == "WAIT"
    assert action_for(row(RS_Score=float("nan"))) == "WAIT"


def test_a_stock_without_a_stage_waits():
    for missing in (None, float("nan")):
        assert action_for(row(Stage=missing, RS_Score=99)) == "WAIT"


def test_every_reason_names_the_rule_that_fired():
    cases = [
        (dict(Stage="Stage 4 — Declining", RS_Score=99), "Stage 4 takes precedence"),
        (dict(Stage="Stage 3 — Topping", RS_Score=90), "held, not sold"),
        (dict(Stage="Stage 3 — Topping", RS_Score=60), "below the 80"),
        (dict(Stage="Stage 3 — Topping", RS_Score=30), "below 50, so SELL"),
        (dict(Stage="Stage 1 — Basing", RS_Score=90), "Stage 2 has to come first"),
        (dict(Stage=None), "too little history"),
        (dict(RS_Score=30), "RS is below 50"),
        (dict(RS_Score=70), "short by 10"),
        (dict(RS_Score=90, Below_50DMA=True), "below its 50-DMA"),
        (dict(RS_Score=90, In_Buy_Range=True), "within 5% of the pivot"),
        (dict(RS_Score=90), "not in buy range of a fresh breakout"),
    ]
    for fields, expected in cases:
        r = row(**fields)
        assert expected in action_reason(r, action_for(r)), fields
