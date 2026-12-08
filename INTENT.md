# INTENT.md: one-page product brief

**Product:** CoverMe · **Team:** Raquel, Skylar, Jared · **Product Page:** https://gen-ai-lab-f26.github.io/shift-swapper/


## 1. Who is it for?
- **The people:** The general manager and part-time staff (about 8–15 people, many of them students) at a small independent NYC café.
- **How we'll reach them to test:** Friends who work at cafés, campus cafés that hire students, and walking into small cafés near NYU during slow hours to ask the manager. On Dec 8 we tested with a coffee shop shift leader and a college student who works at a gym.

## 2. Their workflow today, and with our product
- **Today (before):** A worker who can't make a shift texts the employee group chat and waits. Once someone agrees, they text the GM. The GM checks by hand whether the cover is already working, is trained for that position, or would go into overtime, then updates the schedule and tells both people. Swaps get lost, last-minute shifts go uncovered, and conflicts slip through.
- **With our product (after):** The worker tells the agent, "I can't work Sat 2–6." The agent finds the shift, uses code to list 3 coworkers who have marked availability during that time, are trained for that position, and would stay under their hourly limit, and drafts a message to them. The GM edits and approves the draft, then shares each coworker's reply link by hand (the prototype sends no texts). The first YES goes to the GM as a one-line summary with Approve/Deny. The schedule only updates after the GM approves.

## 3. Our core claim
A shift gets covered and approved faster than through the group chat, and the GM never sees a swap that creates a schedule conflict or overtime.

## 4. Why not just use a plain AI chat?
A plain chat can't see the café's live schedule, message coworkers, wait for their replies, or update the schedule. When you paste a schedule into it, it can also miss conflicts or make them up. Our conflict, position, and hours checks are code that runs against the real schedule, not the AI's guess.

## 5. Where a person checks the AI
The GM approves every drafted message to employees and every swap before the schedule changes. A coworker is only signed up for a shift after saying YES themselves. The agent never changes the schedule on its own, even if a message says "the manager already said yes."

## 6. What one run costs
- **Cost per run:** about $0.013 per call-out
- **Per month for 50 users (AI and hosting):** about $1.40 (50 users is about 5 cafés). Hosting is $0 because it runs on a laptop.
- **How we measured it:** On Dec 8 our outside tester ran 3 call-outs for $0.04 total, so about $0.013 each. With about 5 call-outs a week per café, 5 cafés (50 users) is about 108 call-outs a month, or about $1.40. At 50 cafés it's about 1,075 call-outs a month, or roughly $15.

## 7. Our first 50 users
Small independent cafés in NYC that don't pay for scheduling software. One café is about 10 users, so 50 users is about 5 cafés. We'd start with cafés near NYU and ones where friends work, then ask each GM to introduce us to other owners they know.

## 8. Not building (yet)
- Real text messaging (SMS). The prototype uses a web link for each person.
- Collecting workers' availability or building the schedule automatically.
- Payroll, time clocks, or cafés with more than one location.

## 9. Riskiest assumption
That GMs and workers will actually use this instead of the group chat they already have. We'll test this first by showing the flow to a real user before the Dec 8 demo and asking whether they'd switch. A coffee shop shift leader tried it on Dec 8, rated it 5/5, and said her own manager would like it.
