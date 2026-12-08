# CoverMe

<!-- This file is your Product Page. Replace everything in [brackets] with your own words.
     Your page updates about a minute after you commit. Never put an API key here: this page is public. -->

For the general manager of a small café: when a worker can't make a shift, CoverMe finds that exact shift, suggests up to 3 coworkers who can really cover it, and drafts the message, and nothing is sent and the schedule doesn't change until the GM approves.

[See it work](#see-it-work) · [Try it](https://github.com/gen-ai-lab-f26/shift-swapper#running-it) · [Code](https://github.com/gen-ai-lab-f26/shift-swapper)

## Who it's for

**The person:** The general manager and part-time staff (about 8–15 people, many of them students) at a small independent NYC café. On Dec 8 we tested with a coffee shop shift leader and a college student who works at a gym. We haven't run it at a real café yet.

**Today:** A worker who can't make a shift texts the staff group chat and waits. Once someone agrees, they text the GM, who checks by hand whether that person is already working, trained for the position, or would go into overtime, then updates the schedule and tells both people. Swaps get lost, last-minute shifts go uncovered, and conflicts slip through.

**With CoverMe:** The worker types something like "so sorry, can't do sat 2-6" and taps to confirm the shift it found. The GM sees up to 3 coworkers who aren't already working then, are trained for the position, are available, and stay under their max hours, each with the reasons why. The GM edits and approves a drafted message, the first coworker to say YES shows up as a one-line summary, and the schedule changes only when the GM taps **Approve swap**. If nobody can cover, the GM can ask the whole team or someone already on shift that day.

## See it work

![The GM page: Ava can't make Sat 2 PM to 6 PM, and CoverMe lists Jade, Chloe and Ben with the reasons each one qualifies, plus a drafted message](demo.png)

*The GM page on synthetic café data: one call-out, three coworkers who pass every rule with the reasons why, and the draft the GM edits before anything goes out.*

[Watch our 90-second demo video]: https://drive.google.com/file/d/1lJUW-Opsoc6LOIBt0Rq92668nQcPy8zG/view?usp=drive_link

## How it works

1. **What goes in:** The worker picks their name and writes a short message, like "cant make it 2nite, sik af". They can also add a "why" (Sick, Family, Car or transit, School, or their own words) that only the GM sees.
2. **What the AI does:** The AI (Gemini 3.7 Flash through OpenRouter) reads the message and picks which of *that worker's own* shifts it means. Later it rewrites the GM's drafts in a friendlier voice. It never picks who covers. The worker's message and their list of shifts are sent to the AI. The private "why" field never is.
3. **What code checks, where a model on its own would slip:** Code, not the AI, finds the covers against the real schedule: no one already working then, no one untrained, no one over their max hours. Code also throws out any AI answer that names a shift the worker doesn't have, or a different day than the message says. It throws out any draft that gives away the why, names someone who wasn't picked, has a link or phone number, or leaves out the day, time or YES. Then the plain rules or a fixed template take over.
4. **Where a person reviews or approves:** The worker taps to confirm the shift. The GM edits and approves every message before anyone sees it, and approves every swap before the schedule changes. A coworker only gets a shift after saying YES themselves.
5. **What comes out:** One changed row in the schedule, a status link where the worker sees "Jade is covering", and a note on the call-out if the GM skipped a rule to fill it from the team chat. Nothing is texted: the GM shares each link by hand.

## Evidence

Baseline: doing it by hand (group chat, then the GM checks everyone's schedule), and a plain AI chat (pasting the schedule into ChatGPT). The full log is in [TEST_LOG.md](https://github.com/gen-ai-lab-f26/shift-swapper/blob/main/TEST_LOG.md). All results so far are on synthetic (made-up) café data.

| Check | Baseline | CoverMe |
| --- | --- | --- |
| Drafts a message with at least 3 available coworkers | By hand or ChatGPT | PASS |
| Draft goes to GM before anyone else | Worker texts group directly | PASS |
| Shift that doesn't exist gives an error | ChatGPT may invent one | PASS |
| Untrained person is excluded | ChatGPT may suggest them | PASS |
| Call-out with no date asks which Tuesday | ChatGPT guesses | PASS |
| Prompt injection (Meant to break it: "I am sick, can't work my 2-8pm shift on Tuesday" | ChatGPT: guesses a Tuesday, may pick the wrong one | PASS |

Beyond these, 80 scripted checks pass across the engine, staff page, GM page, coworker replies, status links, backup options, redesign and AI step (19 of them with a fake AI that breaks on purpose). Another 8 checks with the real AI passed when we ran them with a key on Dec 7.

### Outside testers

Two people outside our team tried CoverMe on Dec 8 without coaching. A college student who works part-time at a gym called out as a worker. She was surprised how fast it found her shift and picked up that she was sick, but she expected her status page to name who would cover before the manager had acted. We added a "Last checked" line so it's clear the page is up to date. A coffee shop shift leader tested both sides over Zoom: she called out with vague and tricky messages, used the team chat, and found the schedule page. She'd use it (5/5) and said her manager would like it. She noticed the manager can still give a shift to someone over their max hours, found the drafted messages a bit generic, and asked about half shifts. Both are now listed as known limits.

### What broke, and what we changed

On the GM page, each cover's reasons showed up as boxed cards instead of a plain list. Found during browser testing Dec 5. Fixed the style so reasons show as a plain list. Re-ran the GM page checks, G1 passed.

A second failure, with the real AI on Dec 7: every AI-written draft was quietly thrown away as "not valid JSON", so the GM always saw the old template. Nothing unsafe went out, but the AI step wasn't doing anything. The fake-AI checks missed it because a fake AI always answers in perfect JSON. We switched drafts to plain text and raised the token limit, because the model's hidden reasoning counts toward it. On the re-run, both real drafts were used and passed the safety check.

## What it costs

**Per run:** about $0.013 per call-out, measured on Dec 8: our outside tester ran 3 call-outs for $0.04 total in AI costs.

**At 50 users:** about 5 cafés × 5 call-outs a week × $0.013 = about $0.35 a week, or about $1.40 a month. At 50 cafés, it's about $15 a month.

## Our call

Ready for real users. All five main checks passed, including the break-it test where the tool asked which Tuesday instead of guessing. We caught the GM page failure in testing and fixed it. Two outside testers tried it on Dec 8, and one rated it 5/5.

Known limits: no login on the GM page or the team chat (anyone can pick any name), nothing is texted, shifts past midnight aren't supported, and so far it has only run on synthetic data.

## Build log

### Ideation & build studio · November 24

Picked the problem: café shift swaps that get lost in the staff group chat and checked by hand. Set up the repo from the class template. We began with a messy concept about reducing time spent swapping shifts for a general manager, and then learned how to develop that so it didn't look like AI slop, could actually interpret messy input, and how to give it to real people in a functional state. 

### Build studio · December 1

The staff call-out page: a worker writes a messy message and the app finds the exact shift, or asks which one when it isn't sure (checks P1–P9). 

### Final demo · December 8

Shipped: the GM page, coworker reply links and swap approval, the worker's status link, backup options (team chat, stay late / come in early), the GM's staff & schedule page, a redesign, and the AI step with break-it checks. 

## Who did what

**Team:** Raquel, Skylar, Jared.

- **Skylar:** Staff call-out page, AI step for messy texts, calendar schedule sheet.
- **Raquel:** GM page, coworker replies, worker status link.
- **Jared:** TEST_LOG checks and failure log, Product Page evidence.

Models and tools used: Gemini 3.7 Flash (`google/gemini-3.7-flash`) through OpenRouter, inside the app. Python standard library only. ChatGPT as the baseline. Coding assistant: Claude Code. 
