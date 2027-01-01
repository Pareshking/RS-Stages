# Before believing a backtest: one page

Every new strategy test fills this in. One "no" means the result is not used.

**Before running**
1. Is the rule written down, with one setting, and committed before the first run?
2. Is the hurdle written down too? Ours: after costs, ahead of the benchmark with a t-stat above 3, still ahead at 0.40% a side, and ahead in every other history that can be tested.
3. Is there enough history for that hurdle to be reachable? A t-stat of 3 needs a lead over its yearly swings of 0.73 with 17 years and 1.34 with 5.
4. Is the number of rules being tried written down? Count every variant, including dropped ones.

**Data**
5. Does each date use the list of companies as it stood then, with failed companies included?
6. Is each figure used only after it was public? For results, the filing time, not the quarter end.
7. Are accounts as first filed? If not, say so and lower the trust.

**Run**
8. Is the trade at a close after the signal's close?
9. Is the benchmark the same set of stocks in equal weight, not just an index?
10. Are several starting weeks averaged?

**After running**
11. Do signals stay the same when the file is cut short at a past date?
12. Do random picks give t-stats near zero?
13. Has someone, or separate code, built it a second time?
14. Is it in line with [IIM Ahmedabad's factors](https://faculty.iima.ac.in/iffm/Indian-Fama-French-Momentum/)? Several times their return for risk means a bug.
15. Does it survive a small change that should not matter, such as the month of choosing?
16. What does it add to Surge? A lead that moves with Surge's is the same bet again.
17. Are the Deflated Sharpe Ratio and the fails reported as well as the passes?

**Then** record it live for at least a year before using money.

Sources: [Harvey, Liu and Zhu](https://doi.org/10.1093/rfs/hhv059) for the t-stat of 3; [Bailey and López de Prado](https://doi.org/10.3905/jpm.2014.40.5.094) for the Deflated Sharpe Ratio.
