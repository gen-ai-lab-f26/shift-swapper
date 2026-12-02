# TEST_LOG.md: baseline, checks, testers, fixes

Log as you go. A check you ran beats a check you planned. Never invent a result, a tester, or a quote, and label anything simulated or synthetic.

## 1. Baseline

*The easy option your product has to beat: doing it by hand, or pasting it into a plain AI chat.*

- **Baseline we used:** Doing it by hand: the worker texts the group chat, someone volunteers, and the GM checks by hand whether that person is already working, trained for the position, or would go into overtime.
- **Model or tool:** A plain AI chat, pasting the schedule into ChatGPT and asking it to find a cover.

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

Run on 2026-12-01 on Python 3.9, by starting `python3 app.py` and using the page in a headless browser at phone width, plus `python3 check_parser.py`. The page always shows the worker the shift it found and waits for them to tap it, so nothing is sent on a guess.

| # | Check | Input | Result | Notes |
| --- | --- | --- | --- | --- |
| P1 | Short messy text finds the exact shift | Ava: "so sorry, can't do sat 2-6" | PASS | Offered Sat Dec 12, 2-6 PM to confirm |
| P2 | Spelled-out times | Ava: "cant make saturday 2pm to 6pm" | PASS | Same shift |
| P3-P5 | Dates written different ways | "dec 9", "12/12", "tomorrow" | PASS | Each found the one shift on that date |
| P6 | Message fits more than one shift | Ava: "can't make my 7am shift" | PASS | Asked her to pick Mon or Wed, didn't choose |
| P7 | No day or time in the message | Ava: "I'm sick and can't come in" | PASS | Showed her shifts and asked which one |
| P8 | **Meant to break it (check 5)** | Jade: "I am sick, can't work my 2-8pm shift on Tuesday" | PASS | Her Tuesday shift is 12-8 PM, so it said no shift matches 2-8 and offered her Tuesday 12-8 to confirm instead of guessing |
| P9 | A day they don't work | Ava: "can't do friday" | PASS | Said nothing matches and showed her shifts |
| S1 | A confirmed call-out is saved for the GM | Ava confirms Sat Dec 12 | PASS | One new row in `data/callouts.csv` with her message and status "new" |
| S2 | The same shift can't be called out twice | Ava, Sat 2-6 again | PASS | "You've already called out of this shift. Your GM has it." |
| S3 | Engine checks still pass and schedule.csv is unchanged | `python3 check_engine.py` | PASS | 6/6 |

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
- The message reader uses plain rules, not AI. It understands days, dates ("dec 9", "12/12", "tomorrow") and times ("2-6", "2pm to 6pm", "7am"), but not things like "next week" or "my usual shift". When it can't tell, it asks the worker to pick from their shifts.
