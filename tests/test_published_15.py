"""The portfolio sums of scripts/published_15.py on small made-up markets."""
import ast
from itertools import combinations
from pathlib import Path
from statistics import NormalDist
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest


@pytest.fixture(scope="module")
def p():
    """The script's functions without its data files, which are not in this repository."""
    tree = ast.parse((Path(__file__).parents[1] / "scripts" / "published_15.py").read_text())
    tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef | ast.ClassDef)]
    space = dict(np=np, pd=pd, NormalDist=NormalDist, combinations=combinations, COST=.0015)
    exec(compile(tree, "published_15", "exec"), space)
    return SimpleNamespace(**space)


def test_best_picks_from_those_allowed(p):
    x, who = np.array([5.0, 9, np.nan, 1, 7]), np.array([True, False, True, True, True])
    assert p.best(x, who, 1).tolist() == [False, False, False, False, True]
    assert p.best(x, who, 1, low=True).tolist() == [False, False, False, True, False]
    assert p.best(x, who, .67).sum() == 2


def test_book_trades_one_close_after_the_signal_and_pays_costs(p):
    r = np.zeros((6, 2))
    r[1:, 0] = [.5, .5, .10, .20, 0]               # the jumps on rows 1 and 2 come before the money is in
    m = SimpleNamespace(px=np.ones((6, 2)), r=r)
    got, _ = p.book(m, {1: np.array([1.0, 0])}, np.zeros(6), .01)
    assert np.isnan(got[:2]).all()
    assert got[2] == pytest.approx(-.01)
    assert got[3:].tolist() == pytest.approx([.10, .20, 0])


def test_money_not_in_stocks_earns_the_benchmark_and_a_switch_costs_twice(p):
    r = np.zeros((7, 2))
    r[3, 0] = .10
    rest = np.full(7, .02)
    m = SimpleNamespace(px=np.ones((7, 2)), r=r)
    got, _ = p.book(m, {1: np.array([.5, 0]), 3: np.array([0, .5])}, rest, .01)
    assert got[3] == pytest.approx(.5 * .10 + .5 * .02)
    share = .5 * 1.10 / (.5 * 1.10 + .5 * 1.02)     # the stock's share after row 3, which earns row 4's returns
    day = share + (1 - share) * 1.02
    w = share / day                                 # its share at row 4's close, where it is sold
    assert got[4] == pytest.approx(day * (1 - .01 * (w + .5)) - 1)


def test_accounts_are_not_used_before_they_are_public(p):
    m = SimpleNamespace(dates=pd.to_datetime(["2020-06-01", "2020-07-31", "2022-07-29"]), cols=pd.Index(["A", "B"]))
    c = pd.DataFrame(dict(j=[0, 0], end=pd.to_datetime(["2019-03-31", "2020-03-31"]), known=pd.to_datetime(["2019-05-20", "2020-07-15"]), roa=[.1, .2]))
    assert p.as_known(c, m, 0, "roa")[0][0] == .1
    assert p.as_known(c, m, 1, "roa")[0][0] == .2
    assert np.isnan(p.as_known(c, m, 2, "roa")[0]).all()        # older than 18 months


def test_results_after_the_close_count_from_the_next_session(p, tmp_path):
    days = pd.bdate_range("2019-01-01", periods=400)
    m = SimpleNamespace(dates=days, cols=pd.Index(["A", "B"]))
    a, b = days[300], days[301]
    f = tmp_path / "told.csv"
    f.write_text(f"symbol,quarter,told\nA,2019-12,{a:%Y-%m-%d} 14:00\nB,2019-12,{a:%Y-%m-%d} 15:45\nC,2019-12,{b:%Y-%m-%d} 12:00\n")
    assert p.results_dates(f, None, m).set_index("j").row.to_dict() == {0: 300, 1: 301}


def test_deflated_falls_as_tries_rise(p):
    rng = np.random.default_rng(1)
    leads = {k: pd.Series(rng.normal(.004 * k, .03, 200)) for k in range(4)}
    assert p.deflated(leads, 4)[1] > p.deflated(leads, 400)[1]
