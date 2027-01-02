"""The fixed texts of the site: lists, labels, glossary and exact rules.

Numbers of the day never belong here. Everything that changes with the data is written in `site.py`.
"""
from __future__ import annotations

import pandas as pd

from .. import signal_card


def flag(frame: pd.DataFrame, column: str) -> pd.Series:
    """A published yes/no field, False where it is missing."""
    if column not in frame.columns:
        return pd.Series(False, index=frame.index)
    return frame[column].fillna(False).astype(bool)


#: The four published pre-breakout conditions. Evidence is how many a stock satisfies at once.
SETUP_CONDITIONS = (
    ("Trend template", "Trend_Template_Pass"),
    ("RS line new high before price", "RS_Line_NH_Before_Price"),
    ("VCP", "VCP_Setup"),
    ("Stage 1 ready", "Stage1_Readiness"),
)
#: The first four are the published conditions: name -> (explanation, filter).
SETUPS = {
    "Trend template": (
        "Stocks already in a strong rise, close to their 52-week high. They meet all eight of Minervini's trend conditions. "
        "Three of the eight limits are provisional: they come from another market and are untested on NSE history.",
        lambda f: f[flag(f, "Trend_Template_Pass")],
    ),
    "RS line new high before price": (
        "The RS line (price against the Nifty 500) is at a 52-week high, or within 0.5% of it, while the price is still at least 5% below its own. O'Neil's early sign.",
        lambda f: f[flag(f, "RS_Line_NH_Before_Price")],
    ),
    "VCP": (
        "Volatility contraction pattern: Stage 2 stocks whose price swings have shrunk to 0.60× or less and whose volume has dried to 0.80× or less, in at least 2 tighter steps and a base no deeper than 35%. Minervini's pattern, our detector.",
        lambda f: f[flag(f, "VCP_Setup")],
    ),
    "Stage 1 ready": (
        "Stocks that stopped falling and meet 4 or 5 of five conditions: 30-week MA no longer falling (by 0.10% at most over 10 sessions), RS 50 or more, tighter range, "
        "quieter volume, price above the 10-week MA.",
        lambda f: f[pd.to_numeric(f["Stage1_Readiness"], errors="coerce") >= 4],
    ),
    "Next in line": (
        "Strong stocks in a rising trend that sit just behind the leaders a momentum portfolio usually holds, so they may be early. "
        "In a backtest on the Nifty 500 from 2010 to 2026 its CAGR was 21.9% before tax, against 10.9% for the equal-weight "
        "universe. Its max drawdown was 36%, and it lost 17% in 2025. The rule was found by searching, so expect less.",
        lambda f: f,
    ),
    "Multiple setups (2+)": (
        "Stocks that meet two or more of the first four conditions at once.",
        lambda f: f[f["Setup_Evidence"] >= 2],
    ),
    "All three authors": (
        "Stocks that meet all three authors' rules on the same day. Weinstein: above a rising 30-week MA, Mansfield RS above zero. O'Neil: RS 80 or more, "
        "up/down volume above 1.3, within 5% above a pivot broken in the last 10 sessions, with no other breakout in the 10 before. Minervini: all eight trend conditions. "
        "Leave out the breakout and the volume, and almost every BUY stock qualifies.",
        lambda f: f[signal_card.all_three(f)],
    ),
}


#: What stocks on each list did over the next 63 sessions, Nifty 500 members 2010-2026 (docs/research/SETUP_TEST_RESULTS_2026-12-27.md).
EXPECT = {
    "Trend template": ("Usually up", "57 of 100 rose over the next three months, by about 6% on average. When these turn they fall fast: one in ten lost 18% or more."),
    "RS line new high before price": ("Usually up, but not proven", "59 of 100 rose over the next three months, by about 6% on average. The first one to two months usually bring nothing special; the gain has tended to come over six to twelve. From 1999 to 2009 the list did no better than the average stock."),
    "VCP": ("Slightly more often up", "55 of 100 rose over the next three months, by about 5% on average, the same as other Stage 2 stocks. The pattern does not say which way it breaks."),
    "Stage 1 ready": ("Mostly sideways", "50 of 100 rose over the next three months, by about 2% on average, less than the average stock. Watch these, do not buy early."),
    "Next in line": ("Usually up", "56 of 100 rose over the next three months, by about 5% on average. It beat the average stock in every period we tested."),
    "Multiple setups (2+)": ("Usually up", "56 of 100 rose over the next three months, by about 5% on average, no more than the Trend template alone."),
}
#: docs/research/ALL_THREE_TEST_RESULTS_2026-12-28.md, Nifty 500 members 2010-2026, from the first day on the list.
EXPECT["All three authors"] = (
    "Usually up",
    "56 of 100 rose over the next three months, by about 6% on average, and 60 of 100 over a year, by about 22%. They did no better than the BUY list, and the first week brought nothing special. "
    "Only half beat the average stock of their size: a few big winners made the difference. Among Nifty 100 stocks they did not clearly beat the average.",
)
AVERAGE_STOCK = "For comparison, 53 of 100 stocks rose over any three months, by about 3% on average. Past figures, before costs."

CHANGE_NAMES = {
    "Entered Stage 2 — Advancing": "Entered Stage 2", "Left Stage 2 — Advancing": "Left Stage 2", "Entered Stage 4 — Declining": "Entered Stage 4",
    "New breakout": "Breakout", "Newly confirmed breakout": "Breakout confirmed", "Left the buy range": "Left buy range",
    "Reclaimed the 10-week MA": "Back above 10-week MA", "Lost the 10-week MA": "Below 10-week MA",
    "Moved within 3% of the 52-week high": "Near 52-week high", "Newly extended beyond 20%": "Extended",
    "New distribution warning": "Distribution", "Distribution warning cleared": "Distribution ended", "Action changed": "Action label changed",
}

SURGE_IS = ("Surge looks for stocks that have risen strongly over the past year and done it steadily, rather than in a few sudden jumps. "
            "Each stock gets one score from its prices alone, updated after each week closes. A higher score means a stronger, steadier rise.")

ACTION_RULES = (
    ("BUY★", "Stage 2, RS 80 or more, above the 50-DMA, and 0 to 5% above the pivot of a breakout from the last 10 sessions, with no other breakout in the 10 before"),
    ("BUY", "Stage 2, RS 80 or more, above the 50-DMA"),
    ("HOLD", "Stage 2 with RS 50 to 79; or RS 80 or more in Stage 3 or below the 50-DMA"),
    ("WAIT", "Stage 2 with RS below 50, or too little history"),
    ("WATCH★", "Stage 1 with RS 80 or more"),
    ("WATCH", "Stage 1 with RS 50 to 79"),
    ("REDUCE", "Stage 3 with RS 50 to 79"),
    ("SELL", "Stage 4, or Stage 3 with RS below 50"),
    ("AVOID", "Stage 1 with RS below 50"),
)


PERFORMANCE_TERMS = (
    ("Backtest", "The rule tried on past prices. It is not a live record and usually looks better than what follows."),
    ("Live", "Followed day by day from 31 Dec 2026 as a paper portfolio, with no real money. Also called paper trading or forward testing."),
    ("Since inception", "From the first day of the record shown."),
    ("MTD, YTD", "Month to date and year to date: the return since the last close of the previous month or year."),
    ("CAGR", "Compound annual growth rate: the steady yearly return that would give the same final value."),
    ("Growth of ₹100", "What ₹100 put in on the first day is worth."),
    ("Benchmark", "What a portfolio is measured against."),
    ("Nifty 500 TRI", "The Total Return Index, with dividends reinvested. The plain Nifty 500 is the price return index, without dividends."),
    ("Equal-weight universe", "Every stock a portfolio could have picked, bought in equal amounts on the first day and not rebalanced. For Surge that is the Nifty Total Market. For S1 to S6 it is chosen again once a year."),
    ("Excess return", "The portfolio's return minus the benchmark's, in percentage points (pp). Some sites call it active return. It is not adjusted for risk, so it is not alpha."),
    ("Drawdown", "How far the value is below its highest point so far. Max drawdown is the deepest one."),
    ("Volatility", "How widely returns swing, as a yearly figure (annualised standard deviation)."),
    ("Beta", "How much the portfolio usually moves when the benchmark moves 1%."),
    ("Tracking error", "How far the portfolio's returns usually stray from the benchmark's over a year."),
    ("t-statistic", "How large the average excess return is next to its margin of error. Below 2, luck is still a fair explanation."),
    ("Contribution to return", "How many percentage points one stock added to the portfolio's return, or took away."),
    ("Rebalance", "Selling stocks that no longer fit the rule and buying the ones that now do."),
    ("Win rate", "The share of closed trades that made money."),
)
CHART_TERMS = (
    ("MA, DMA", "Moving average: the average close over a period. The 30-week MA covers 30 weeks, the 50-DMA 50 trading days."),
    ("Extension", "How far the price is above or below its 30-week MA. More than 20% above is called extended."),
    ("Market breadth", "How many stocks share in a move, for example the share above their 30-week MA."),
    ("RS line", "Price divided by the Nifty 500. It rises when the stock beats the index. RS, the rank from 1 to 99, is a different measure."),
    ("Pivot", "The price a stock must close above to break out: here, the highest high of the last 50 sessions."),
    ("Relative volume", "The last session's volume against the average of the 50 before."),
    ("Up/down volume", "Volume on rising days divided by volume on falling days, over 50 sessions. Above 1.3 is accumulation (buying), below 0.7 distribution (selling)."),
    ("VCP", "Volatility contraction pattern: price swings that get smaller while volume dries up. The idea is Minervini's, the detector is ours."),
    ("Turnover", "The value of shares traded in a day, in rupees."),
    ("ATR", "Average true range: the usual daily move."),
)
#: The guide's exact rules. The first needs the day's counts filled in.
SECTIONS = [
    (
        "The universe",
        "The official Nifty Total Market constituent CSV is authoritative; the live count is read "
        "from the file rather than hard-coded. Symbols NSE reserves for corporate actions (the "
        "DUMMY prefix) are excluded before anything is computed, so the analytical universe is "
        "{universe:,} constituents in this snapshot, of which {priced:,} have "
        "usable prices and {staged:,} have enough history for a stage. Industry is exactly the CSV's Industry field, never "
        "remapped. There is no F&O filter.",
    ),
    (
        "Before the move (setups)",
        "Most of this site measures what has already happened: a breakout is "
        "confirmed after it breaks out. This site adds the structure that precedes "
        "it, sourced from Minervini alongside Weinstein and O'Neil rather than invented. "
        "The RS line is Close ÷ Nifty 500 on the sessions both actually traded; when it "
        "reaches a 52-week high while price is still 5% or more below its own, the RS line "
        "has made a new high before price — O'Neil's early sign. Contraction splits the 50-session base "
        "into five blocks and compares the last block's high-low range against the first; "
        "volume dry-up compares the last ten sessions against the fifty before them, which "
        "is the opposite instrument to the relative volume used for breakouts. The pivot is "
        "the highest high of the 50 sessions before the latest one, and a breakout is a close "
        "above it. Stage 1 readiness counts five conditions. Apart from the pivot, none of it "
        "is a decision rule. In our tests VCP stocks did about as well as other Stage 2 "
        "stocks, and Stage 1 stocks scoring 4 or 5 still trailed the market. "
        "Three of the trend template's eight thresholds are provisional — the 52-week-low, "
        "52-week-high and RS cut-offs are transcribed from the published template and await "
        "verification against NSE history; the other five are structural comparisons and "
        "carry no invented number.",
    ),
    (
        "Which prices are used, and when",
        "Decisions are pre-market for the upcoming session. For decision session D only information "
        "through the latest completed NSE session T may be used; no upcoming or incomplete session "
        "enters any calculation. Missing history produces explicit insufficiency, never a "
        "fabricated value.",
    ),
    (
        "Relative strength",
        "Returns are measured over 3, 6, 9 and 12 calendar months, each referenced to the last "
        "session on or before the calendar date. They blend as 0.40×3M + 0.20×6M + 0.20×9M + "
        "0.20×12M with no skip month. The cross-sectional score is rank(blend, pct, method='min') "
        "× 98 + 1, rounded to an integer 1–99. Bands: 80–99 leadership, 50–79 adequate, below 50 "
        "lagging. Ranking happens before any liquidity filter, so UI filters never change a rank.",
    ),
    (
        "Stage",
        "The 30-week MA is a simple average over every valid session in a 30-calendar-week window "
        "ending at T — not a fixed 150-row trading-day average. Slope is the 10-session percentage "
        "change in that average. Stage 2 Advancing: close above the line, slope positive. Stage 4 "
        "Declining: at or below, slope not positive. When only one of the two holds, the last "
        "trend decides: after Stage 2 it is Stage 3 Topping, after Stage 4 it is Stage 1 Basing. "
        "Most Stage 3 spells are pullbacks that last days, not tops. A stock with no earlier "
        "trend in its history has no stage.",
    ),
    (
        "The 10-week MA",
        "Built with exactly the same calendar-window construction as "
        "the 30-week MA so the two are directly comparable. It is a trend reference and a "
        "checklist input; it does not reclassify Stage and no locked signal depends on it.",
    ),
    (
        "52-week range, volume and accumulation",
        "The 52-week high is the maximum adjusted High over the preceding 52 calendar weeks, "
        "requiring at least 200 valid sessions; the 52-week low mirrors it exactly. Proximity means "
        "close at or above 97% of that high. Relative volume divides the latest completed session's "
        "volume by the mean of the 50 sessions before it, which excludes the session itself. Up/down volume "
        "sums up-volume against down-volume over the 50 completed sessions ending at T; unchanged "
        "closes count as neither. Bands: above 1.5 strong accumulation, above 1.3 accumulating, "
        "0.7–1.3 neutral, below 0.7 distribution warning, below 0.6 heavy distribution.",
    ),
    (
        "Breakout and confirmation",
        "A breakout is a Stage 2 close above the highest high of the 50 sessions before it, on a "
        "relative volume above 1.5. It belongs to that one session. Confirmation additionally "
        "requires up/down volume above 1.3. A stock is in buy range while it is in Stage 2, broke out in "
        "the last 10 sessions with no other breakout in the 10 before, and is 0 to 5% above that pivot. The 5% is O'Neil's limit "
        "for chasing.",
    ),
    (
        "Timing warnings",
        "Extended is close above 1.20 × the 30-week MA. Below 50-DMA is close under the average of the last 50 "
        "completed sessions. Below 50-DMA turns a BUY into a HOLD. Extended is a warning "
        "about size only: extended leaders did no worse in our tests. Neither "
        "reclassifies Stage. ",
    ),
    (
        "The Action layer",
        "Stage 4 is always SELL. Stage 3 is HOLD at RS 80+, REDUCE at 50–79, SELL below 50. "
        "Stage 1 is WATCH★ at RS 80+, WATCH at 50–79, AVOID below 50. In Stage 2, RS below 50 "
        "gives WAIT, 50–79 gives HOLD, and 80+ gives BUY while the close is above its 50-DMA, "
        "else HOLD. BUY★ is a BUY that is also in buy range. "
        "Tested on 20 equal places filled by highest RS and rebalanced weekly, these labels had a CAGR of "
        "21.7% on the Nifty 500 from 2018 to 2026 before tax, against 9.9% for the equal-weight "
        "universe, with a max drawdown of 43%. The old labels had a CAGR of \u22120.6% with half "
        "the money in cash. The rules were picked "
        "from eight versions on 2010–2017. A BUY is close to a momentum rank, so expect overlap "
        "with a momentum book.",
    ),
    (
        "Liquidity",
        "The 20-session mean of close × volume; liquid means above ₹5 crore. This is a "
        "presentation filter only and never re-ranks the RS universe.",
    ),
    (
        "Attribution and limits",
        "Each rule belongs to one author. Stan Weinstein: the stages, the 30-week MA, Mansfield "
        "relative strength and the 2× weekly volume test. William O'Neil: the RS rank, 50-session "
        "up/down volume, the breakout on heavy volume and the 5% buy range; the 40/20/20/20 weights "
        "are the common reconstruction of his rating, not a published formula. Ours: the pivot as a "
        "50-session high, the 1.3 and 0.7 up/down marks, the 10-session window, trend health, "
        "readiness and Next in line. The trend template and the "
        "volatility-contraction pattern follow Mark Minervini, whose numeric "
        "criteria are implemented verbatim while the contraction detector is ours, and whose "
        "template thresholds remain provisional pending verification against the source text. "
        "The nine-label mechanical "
        "mapping is this project's specification adopted from the supplied NSE Signal "
        "Interpretation Guide, not a verbatim rule from either book. Prices are end-of-day from "
        "NSE, adjusted for splits, bonuses, demergers, rights and dividends of 10% or more, and so is volume. Figures are for study, not "
        "real-time execution.",
    ),
]
