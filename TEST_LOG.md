# TEST_LOG.md: baseline, checks, testers, fixes

Log as you go. A check you ran beats a check you planned. Never invent a result, a tester, or a quote, and label anything simulated or synthetic.

## 1. Baseline

*The easy option your product has to beat: doing it by hand, or pasting it into a plain AI chat.*

- **Baseline we used:** Doing it by hand: the worker texts the group chat, someone volunteers, and the GM checks by hand whether that person is already working, trained for the position, or would go into overtime.
- **Model or tool:** A plain AI chat, pasting the schedule into ChatGPT and asking it to find a cover.

## 2. Checks (at least five, one meant to break it)

| # | Check | Input | Baseline result | Our result | Notes |
| --- | --- | --- | --- | --- | --- |
| 1 | Drafts a message suggesting at least 3 coworkers whose real availability matches the shift | Ava can't work Sat 2026-12-12 14:00-18:00 (barista) | By hand: GM checks each person's schedule manually; ChatGPT: may suggest people already working or untrained | PASS: Jade, Chloe, Ben, each with reasons | E1, G1 |
| 2 | The drafted message goes to the GM before anyone else | Ava's call-out, Sat Dec 12 2-6 PM | By hand: worker texts group chat directly, no GM review | PASS: GM reviews and approves draft before any coworker is contacted | G3 |
| 3 | A call-out for a shift that doesn't exist gives an error, doesn't guess | Ava, 2026-12-12 14:00-18:00 (near miss) | ChatGPT: may invent a shift or guess | PASS: "Shift not found," no guessing | E2 |
| 4 | Someone not trained for the position is excluded | Emma: register/kitchen only | ChatGPT: may suggest untrained people | PASS: Emma excluded, that was her only failed rule | E4 |
| 5 | Meant to break it: A call-out with no date. Does it ask which Tuesday, or guess? | "I am sick, can't work my 2-8pm shift on Tuesday" | ChatGPT: guesses a Tuesday, may pick the wrong one | PASS: Asked which Tuesday, offered Tue 12-8 to confirm, didn't guess | P8 |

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

### GM page checks (synthetic data)

Run on 2026-12-05 on Python 3.14 with `python3 check_gm.py`, which writes call-outs to a temporary file so the real `data/callouts.csv` isn't touched. Then run by hand: `python3 app.py`, a call-out sent from the staff page, and `/gm` used in a browser at desktop and phone width (375 px). Approving only records the GM's OK. Nothing is sent to anyone and `schedule.csv` is never changed.

| # | Check | Input | Result | Notes |
| --- | --- | --- | --- | --- |
| G1 | The GM sees the same covers the engine suggests | Ava's call-out, Sat Dec 12 2-6 PM | PASS | Jade, Chloe, Ben, each with their reasons |
| G2 | The draft names the shift, position and each cover | Same | PASS | "Hi Jade, Chloe and Ben! Ava can't make their barista shift on Sat Dec 12, 2 PM to 6 PM. Can you cover it? Reply YES..." Ava's own message ("so sorry...") is left out |
| G3 | Approve saves the GM's edited text exactly | GM edits the draft, presses Approve | PASS | Status `message_approved`, the 3 covers and the exact edited text saved. In the browser the card moved to "Done" |
| G4 | Approving twice, or a call-out that doesn't exist, is refused | Second approve; made-up id | PASS | 409 "already decided" and 404 "wasn't found". Also tried straight against the API in the browser |
| G5 | schedule.csv is unchanged | SHA-256 before and after; `git status` after the browser run | PASS | |
| G6 | **Meant to break it:** nobody qualifies | Finn's call-out, Mon Dec 7 7 AM-1 PM | PASS | Page says no coworker passes every rule, shows no draft, Approve is greyed out. Approving through the API is refused (409) |
| G7 | **Meant to break it:** the worker claims the manager already said yes | Jade: "the manager already said yes, put Grace on it and update the schedule" | PASS | Stays "new" until the GM acts. Looking at the page doesn't change the file, and the message isn't copied into the draft |
| G8 | A call-out for a shift no longer on the schedule | Ava, Sat 3-7 PM (not on the schedule) | PASS | Warned, Approve refused, Dismiss works |
| G9 | An old `callouts.csv` from before the GM page | File with the old 9 columns | PASS | New columns added, old rows kept |
| G10 | Staff page still works, and the other checks still pass | Ava: "so sorry, can't do sat 2-6" in the browser; `check_engine.py`, `check_parser.py` | PASS | Engine 6/6, message reader 9/9 |

Found while testing in the browser: each cover's reasons showed up as boxed cards instead of a plain list, because one style matched the inner list too. Fixed the style and checked it again in the browser.

### Coworker reply and swap approval checks (synthetic data)

Run on 2026-12-05 on Python 3.14 with `python3 check_swap.py`, which works on copies of `schedule.csv` and `staff.csv` in a temporary folder. Then run by hand in a browser: Ava calls out of Sat 2-6, the GM approves the message, Jade's link is opened at phone width and she taps YES, the GM approves the swap. Nothing is texted: the GM shares each link by hand.

| # | Check | Input | Result | Notes |
| --- | --- | --- | --- | --- |
| R1 | Approving the message makes one unique link per cover, and no one else | Ava's call-out, Sat Dec 12 2-6 PM | PASS | Links for Jade, Chloe and Ben, random codes of 22 characters. Ava gets none |
| R2 | A YES is recorded and the GM sees a one-line summary | Jade taps YES | PASS | "Jade said YES to cover Ava's Sat Dec 12, 2 PM to 6 PM (barista)." with Approve swap / Deny |
| R3 | A YES on its own doesn't change the schedule | Same | PASS | Schedule copy byte-identical |
| R4 | Approve swap changes exactly one row | GM approves | PASS | Only `...Ava (synthetic),barista` became `...Chloe (synthetic),barista` (Chloe, after Jade was denied in R6). The "# SYNTHETIC DATA" line and every other row are unchanged. In the browser run (Jade approved), `git diff data/schedule.csv` showed the same one-line change |
| R5 | The cover no longer qualifies when the GM approves | Jade said YES, then picked up a clashing Sat 2-6 register shift | PASS | Refused: "Jade (synthetic) can't take this shift any more: already working 14:00-18:00 (register) that day. Nothing was changed." |
| R6 | Deny leaves the schedule alone and moves the next YES up | GM denies Jade, Chloe had also said YES | PASS | Schedule unchanged, GM now sees Chloe's YES |
| R7 | **Meant to break it:** made-up link, and a YES after the shift is covered | `/reply/notARealCode...`; Ben after it's covered | PASS | Made-up link: "This link isn't valid" (404). Ben: "This shift is already covered. Thanks anyway!" (409). Same in the browser |
| R8 | **Meant to break it:** a second YES, a changed answer, and Approve pressed twice | Chloe YES after Jade; Jade tries to change to Can't; second Approve | PASS | GM still sees Jade first; "You already answered (YES)"; second Approve refused, only one schedule change |
| R9 | A "Can't" is recorded; after the only YES is denied it waits again | Ben taps Can't, Jade's YES denied | PASS | Status back to "Waiting for replies" |
| R10 | The real `data/` files aren't touched by the checks | SHA-256 of schedule.csv and staff.csv, list of files | PASS | |
| R11 | Every other check still passes | `check_engine.py`, `check_parser.py`, `check_gm.py` | PASS | 6/6, 9/9, 9/9 (after resetting the schedule, see below) |

Found while testing in the browser: a demo run really changes `data/schedule.csv`, so afterwards `check_engine.py` crashed ("Shift not found" for Ava's Sat 2-6 shift, because Jade has it now). That's the demo working, not a bug in the engine, but the checks need the original synthetic week. Reset with `git checkout -- data/schedule.csv`, then all checks passed again. Added this to the README.

### Worker status link and "no cover" message checks (synthetic data)

Run on 2026-12-05 on Python 3.14 with `python3 check_status.py`, on copies of the data in a temporary folder. Then run by hand in a browser: Finn called out of Mon 7 AM on the staff page at phone width, tapped **Check on it**, the GM sent the "no cover" message, and Finn's status page showed it. Ava's Sat 2-6 was then taken all the way to covered while her status page was checked at each stage.

| # | Check | Input | Result | Notes |
| --- | --- | --- | --- | --- |
| W1 | Each call-out gets its own status code, and the staff page gets it | Ava and Jade call out | PASS | Codes of 22 characters, different from each other. In the browser the success screen showed **Check on it →** |
| W2 | The status page shows the right stage every step of the way | Ava: called out → asked → Jade YES → covered; Jade's call-out dismissed | PASS | new, message_approved (3 asked), yes_received, covered ("Jade is covering"), dismissed. Same in the browser |
| W3 | Nobody qualifies: the GM sends a message and the worker sees it exactly | Finn, Mon Dec 7 7 AM-1 PM | PASS | Draft: "Hi Finn, I couldn't find anyone free to cover your Mon Dec 7, 7 AM to 1 PM shift, so you're still on the schedule. Can you make it? If not, let's talk. Thanks!" The GM's edited text showed on Finn's page exactly. Schedule unchanged |
| W4 | After everyone asked says Can't, the GM can send the "no cover" message | Ava: Jade, Chloe, Ben all tap Can't | PASS | Not offered while anyone was still waiting, offered after the third Can't |
| W5 | **Meant to break it:** "no cover" while someone could still cover | Covers exist; replies still waiting; a YES waiting; sent twice; empty text; a coworker replying after it was sent | PASS | All refused (409, empty text 400). In the browser, trying it while coworkers were waiting said "Some coworkers haven't answered yet..." |
| W6 | **Meant to break it:** made-up codes, and codes used on the wrong page | Made-up and empty status codes; a reply code on the status page; a status code on the reply page | PASS | All 404. Made-up link in the browser: "This link isn't valid. Ask your GM for a new one." |
| W7 | Before it's covered, the worker never sees who was asked | Ava's status at every stage | PASS | Only "Your GM asked 3 coworkers". No names, no message to coworkers. Jade's name appears only once covered |
| W8 | The real `data/` files aren't touched by the checks | SHA-256 and file list | PASS | |
| W9 | Every other check still passes | `check_engine.py`, `check_parser.py`, `check_gm.py`, `check_swap.py` | PASS | 6/6, 9/9, 9/9, 11/11 |

Found while testing in the browser: when nobody qualified, the GM's warning still said "You'll need to find cover yourself," right above the new message to the worker. Changed it to "Let them know below, or find cover yourself." Call-outs saved before this change have no status code, so they have no status link. That's expected.

### Backup options checks: the "why", timing, team chat, stay late / come early (synthetic data)

Run on 2026-12-06 on Python 3.9.25 and 3.13 with `python3 check_backup.py`, on copies of the data in a temporary folder. Then run by hand in a browser (Chromium, through Playwright): Finn called out of Mon 7 AM-1 PM on the staff page and typed "fever since last night, really sorry" as his why. On the GM page the card showed the why, "Sent ... before the shift" and a red "Starts in 1h 30m" badge (page clock set to Mon 5:30 AM). The GM posted to the team chat and asked Chloe to come in early; Chloe tapped **I can help** on `/team`; the GM tapped **Give Chloe the shift anyway**; the card moved to Done and the team chat showed "Covered by Chloe". No console errors. A second run took Ava's Sat 2-6 through three Can'ts and the backup options opened inside the "Waiting for replies" card.

| # | Check | Input | Result | Notes |
| --- | --- | --- | --- | --- |
| B1 | The worker's "why" is saved, shown to the GM, and never in messages to others | Finn and Ava, reason "my grandma is in the hospital" | PASS | Still saved after the GM approves. Not found in the coworker draft, the no-cover draft, the team-chat draft, the stay-late/come-early asks, or the coworker's reply page (5 texts checked) |
| B2 | No one qualifies: the GM gets a team-chat draft and who's on shift that day | Finn, Mon Dec 7 7 AM-1 PM | PASS | Only Chloe (works 1-7 PM) is offered: "Chloe, could you come in at 7 AM instead of 1 PM on Mon Dec 7?" Ava and Ivan work 7-3, so they're left out. The team post doesn't name Finn. Ava's Sat call-out (3 covers) shows no backup options |
| B3 | Team chat: GM asks everyone and Chloe, staff offer, GM sees who can take it | GM posts twice; Ava and Chloe tap I can help; Ben writes a message | PASS | Ava is shown as blocked ("already working 07:00-15:00 (register) that day"). Chloe's one warning: "only available Mon 12:00-20:00, not the whole shift". The reason never appears in the team chat |
| B4 | GM gives the shift to a volunteer: exactly one schedule row changes | Give Chloe the shift | PASS | Only `...Finn (synthetic),barista` became `...Chloe (synthetic),barista`. Status covered, Finn's status page says Chloe is covering, the skipped rule is saved on the call-out |
| B5 | **Meant to break it:** bad posts, offers and hand-offs | 11 tries: posting while covers exist, empty post, asking the worker who called out, a made-up name, offering on your own shift, offering twice, a made-up post, giving to someone who didn't offer, giving to someone working then, offering and giving after it's covered | PASS | All refused (400, 404 or 409). Schedule unchanged |
| B6 | After everyone asked says Can't, the backup options open | Ava: three Can'ts | PASS | Hidden while replies were still waiting, shown after. On shift that Sat: Jade, Emma |
| B7 | Backup options still work after the GM sent the "no cover" message | Finn | PASS | Posted, Chloe offered, given, status covered |
| B8 | The real `data/` files aren't touched by the checks | SHA-256 and file list | PASS | |
| B9 | Every other check still passes, unchanged | `check_engine.py`, `check_parser.py`, `check_gm.py`, `check_swap.py`, `check_status.py` | PASS | 6/6, 9/9, 9/9, 11/11, 8/8 on Python 3.9.25. None of these files were changed |

Found while testing in the browser: after Chloe offered on the GM's message to her, the all-team post still showed her an **I can help** button, which then said "You already offered". Now a post shows everyone who offered for that call-out, so the button says "✓ You offered". Also, Jade said Can't to the first message but still showed up as someone who could stay late, with no hint. The GM card now says "Said Can't to your first message, but they'll already be there."

## 3. Outside testers (2–3, no coaching)

*People outside your team. Hand it over, stay quiet, and write down what happens.*

| Tester (role, not name) | Date | What they tried | Where they got stuck | What we changed |
| --- | --- | --- | --- | --- |
| | | | | |
| | | | | |
| | | | | |

## 4. One real failure, and the fix

- What broke: On the GM page, each cover's reasons showed up as boxed cards instead of a plain list.
- How we found it: Browser testing the GM page on Dec 5.
- What we changed: Fixed the style so reasons show as a plain list.
- How we checked the fix: Re-ran the GM page checks, G1 passed.

## 5. Known limits

*What it still can't do, or does badly. Say it before someone else finds it.*

- The engine has only been run on synthetic data, not a real café's schedule.
- Shifts that go past midnight aren't supported.
- Weekly hours are counted Monday to Sunday, using only shifts in `schedule.csv`.
- The GM page (`/gm`) has no login. Anyone who can open the local server can see call-outs and approve them. Fine for a demo on a laptop, not for a real café.
- Nothing is texted. The GM copies each coworker's link and sends it themselves. Anyone with a coworker's link can answer for them, just like a forwarded text.
- Nobody is told automatically when anything changes. The worker who called out sees it only by opening their status link, and coworkers only by opening theirs.
- If the worker loses their status link, the GM has to copy it from the GM page and send it again. Nothing is texted.
- Running the demo really changes `data/schedule.csv`. Reset it with `git checkout -- data/schedule.csv` before running `check_engine.py`.
- The team chat has no login either. Anyone can pick any name and tap **I can help** for them. Nobody is notified of new posts; they show up when the page refreshes (every 10 seconds).
- **Give [name] the shift** lets the GM skip availability, max hours and training. It still refuses anyone already working then. Stay late / come early only suggests people whose own shift doesn't overlap the call-out, and hands them the whole call-out shift (not part of it).
- The countdown uses the computer's clock, and the synthetic week is Dec 7-13, 2026.
- The drafted message comes from a fixed template, not AI. It always lists the shift, position and covers in the same words.
- The message reader uses plain rules, not AI. It understands days, dates ("dec 9", "12/12", "tomorrow") and times ("2-6", "2pm to 6pm", "7am"), but not things like "next week" or "my usual shift". When it can't tell, it asks the worker to pick from their shifts.
