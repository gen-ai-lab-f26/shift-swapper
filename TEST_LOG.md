# TEST_LOG.md: baseline, checks, testers, fixes

Log as you go. A check you ran beats a check you planned. Never invent a result, a tester, or a quote, and label anything simulated or synthetic.

## 1. Baseline

*The easy option your product has to beat: doing it by hand, or pasting it into a plain AI chat.*

- **Baseline we used:**
- **Model or tool:**

## 2. Checks (at least five, one meant to break it)

| # | Check | Input | Baseline result | Our result | Notes |
| --- | --- | --- | --- | --- | --- |
| 1 | Drafts a message suggesting at least 3 coworkers whose real availability matches the shift | | | | |
| 2 | The drafted message goes to the GM before anyone else | | | | |
| 3 | | | | | |
| 4 | | | | | |
| 5 | Meant to break it: A call-out with no date. Does it ask which Tuesday, or guess? | "I am sick, can't work my 2-8pm shift on Tuesday" | | | |

### Engine checks (synthetic data, code only)

Run with `python3 check_engine.py` on 2026-11-30 against the synthetic files in `data/`. Test request: "Ava (synthetic)" can't work Sat 2026-12-12 14:00-18:00 (barista). These check the scheduling code, not the full product flow above.

| # | Check | Input | Result | Notes |
| --- | --- | --- | --- | --- |
| E1 | A normal request returns up to 3 covers with reasons | Ava, 2026-12-12 14:00-18:00 | PASS | Jade, Chloe, Ben. Grace also qualified but came 4th (sorted by fewest hours that week) |
| E2 | A shift that doesn't exist gives an error | Ava, 2026-12-12 14:00-**16:00** (near miss) | PASS | "Shift not found..." and no guessing |
| E3 | Someone with an overlapping shift is excluded | Diego works Sat 12:00-16:00 | PASS | That was his only failed rule |
| E4 | Someone not trained for the position is excluded | Emma: register/kitchen only | PASS | That was her only failed rule |
| E5 | Someone who'd go over max hours is excluded | Finn: 18 h scheduled + 4 = 22 > max 20 | PASS | That was his only failed rule |
| E6 | schedule.csv isn't changed | SHA-256 of the file before and after | PASS | |

### Staff call-out page checks (synthetic data)

Run on 2026-12-01 by starting `python3 app.py` and using the page in a headless browser at phone width, plus direct requests to the server.

| # | Check | Input | Result | Notes |
| --- | --- | --- | --- | --- |
| S1 | Picking a name lists only that worker's shifts | Ava (synthetic) | PASS | Showed her 3 shifts: Mon Dec 7, Wed Dec 9, Sat Dec 12 |
| S2 | A call-out is saved for the GM | Ava, Sat Dec 12 2-6 PM, reason "Fever, so sorry" | PASS | One new row in `data/callouts.csv` with status "new" |
| S3 | The same shift can't be called out twice | Same request again | PASS | "You've already called out of this shift. Your GM has it." |
| S4 | A shift that isn't on the schedule is refused | Ava, 2026-12-12 14:00-16:00, sent straight to the server | PASS | Engine's "Shift not found" message, nothing saved |
| S5 | Engine checks still pass and schedule.csv is unchanged | `python3 check_engine.py` | PASS | 6/6 |

## 3. Outside testers (2–3, no coaching)

*People outside your team. Hand it over, stay quiet, and write down what happens.*

| Tester (role, not name) | Date | What they tried | Where they got stuck | What we changed |
| --- | --- | --- | --- | --- |
| | | | | |
| | | | | |
| | | | | |

## 4. One real failure, and the fix

- **What broke:**
- **How we found it:**
- **What we changed:**
- **How we checked the fix:**

## 5. Known limits

*What it still can't do, or does badly. Say it before someone else finds it.*

- The engine has only been run on synthetic data, not a real café's schedule.
- Shifts that go past midnight aren't supported.
- Weekly hours are counted Monday to Sunday, using only shifts in `schedule.csv`.
- `find_shift` needs an exact date (YYYY-MM-DD) and times (HH:MM, 24-hour). Turning "Sat 2-6" into that format is still to be built.
