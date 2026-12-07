# Shift Swapper

> **One line:** A busy general manager, [name], of a NYC cafe, [name]. Before, last minute shift call-outs and swaps created a scheduling nightmare for [name]. Now, with Shift Swapper, they let the agent read the time-off requests that come in at the last minute, suggest alternative employees to cover based on real availability, and draft messages that require manual approval from [GM name]. 

- **Team:** Skylar Glass, Raquel Shayani, Jared Shear
- **Product Page:** `https://gen-ai-lab-f26.github.io/shift-swapper/`
- **Live app or demo:** [Link, if you have one]

## Start here

1. **Turn on your Product Page:** Settings → Pages → Deploy from a branch → main → /docs → Save. About a minute later it's live at the address above.
2. **Add your teammates:** Settings → Collaborators and teams → Add people, with the Write role.
3. **Start [`INTENT.md`](./INTENT.md) during Week 5 (November 24):** who it's for, their workflow today, and your riskiest assumption.
4. **Build the smallest version that runs on a real case,** and start testing it early.
5. **Log your checks and testers in [`TEST_LOG.md`](./TEST_LOG.md) as you go,** not the night before.
6. **Keep your Product Page current** in [`docs/index.md`](./docs/index.md). It's plain text: replace everything in [brackets].

## Make your commits count

Everyone on the team commits to this repo on at least two different days every week. It's part of your own grade. Git only knows a commit is yours if it knows who you are, so run this once in your cube or on your laptop, with your own name and the email on your GitHub account:

```bash
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```

If GitHub keeps your email private, use the noreply address it shows under Settings → Emails. Commits you make on GitHub's website count automatically.

## The easiest way to edit

You don't need to install anything. On GitHub, open a file, press the pencil to edit it, then press **Commit changes**. Your Product Page updates about a minute later.

To add your screenshot, open the `docs` folder, choose **Add file → Upload files**, and upload a picture named `demo.png`. It replaces the placeholder.

## Let your agent help

Clone this repo into your cube or onto your laptop, start your agent (Pi, Claude Code or Codex) inside the folder, and try:

- "Read INTENT.md and TEST_LOG.md, then fill in docs/index.md. Don't make anything up: leave a [bracket] wherever we don't have the answer yet."
- "Show me what changed, write a short commit message that says why, then commit and push."

## What's in this repo

| File | What it's for | Hand in? |
| --- | --- | --- |
| [`docs/index.md`](./docs/index.md) | Your public Product Page: pitch, demo, evidence | Its link |
| [`INTENT.md`](./INTENT.md) | Your one-page product brief | Yes |
| [`TEST_LOG.md`](./TEST_LOG.md) | Baseline, five checks, testers, fixes | Yes |
| [`AGENTS.md`](./AGENTS.md) | The rules your agent reads first | |
| [`.env.example`](./.env.example) | Where API keys go. Your real `.env` stays off GitHub. | |

The [Final Project brief](https://www.icerynk.com/c/fa26-tech-ub-41-7w2-001/content/final-project-ai-product-and-demo) in Icerynk has the rubric and the submission box.

## Working from your cube or laptop

```bash
git clone https://github.com/gen-ai-lab-f26/<your-repo>.git
cd <your-repo>
```

Pull before you start (`git pull`), commit when something works, and push when you're done (`git push`). Pushing from your cube asks for your GitHub username and a password: use a personal access token (GitHub → Settings → Developer settings → Personal access tokens), never your GitHub password. Treat the token like a password and keep it out of the repo.

## Running it

Right now this is only the core scheduling logic: plain Python, no LLM, no web app, no API key. Everything runs on **synthetic** (fake) data in `data/`.

**You need:** Python 3.9 or newer. Check with `python3 --version`. Nothing else to install.

**See an example swap.** This finds up to 3 coworkers who could cover a fake Saturday 14:00-18:00 barista shift, and says why each one qualified:

```bash
python3 swap_engine.py
```

**Run the checks.** Each one prints PASS or FAIL:

```bash
python3 check_engine.py
```

**Try the staff call-out page.** A worker taps their name and types their message in their own words, like "so sorry, can't do sat 2-6". The page works out which of their shifts that means and shows it. The worker taps to confirm, and only then is it sent to the GM. Start it, then open http://localhost:8000 in your browser (Ctrl+C stops it):

```bash
python3 app.py
```

Each confirmed call-out is saved as a row in `data/callouts.csv` (with the worker's own message). It never changes the schedule and doesn't message anyone.

**Try the GM page.** With `python3 app.py` running, open http://localhost:8000/gm. Each new call-out shows up to 3 coworkers who could cover it, why each one qualified, and a drafted message the GM can edit. If nobody qualifies, the page says so and there's nothing to approve.

**Then the coworkers reply.** **Approve message** gives each suggested coworker their own private link (nothing is texted: use **Copy link**, or **Open** to try it yourself). On their link they tap **YES** or **Can't**. The first YES shows up for the GM as one line with **Approve swap** and **Deny**. Approve checks every rule again and then changes that one shift in `data/schedule.csv`. Deny leaves the schedule alone and moves the next YES up.

**The worker can follow along.** After calling out, the worker taps **Check on it** to open their own status link: "Your GM has it", then "Your GM asked 3 coworkers", "Someone said yes", and finally "Jade is covering". When nobody can cover (or everyone says Can't), the GM page drafts a message to the worker instead. The GM edits it and presses **Send to [name]**, and it shows on the worker's status link. The GM page also has **Copy [name]'s status link** in case the worker loses it.

**When no one can cover: backup options.** After confirming the shift, the worker can tell the GM why (Sick, Family, Car or transit, School, their own words, or Skip). Only the GM sees it. Each GM card shows how much notice the worker gave ("Sent 3h 10m before the shift") and a live "Starts in ..." badge that turns amber under a day and red under 4 hours. When nobody passes every rule, or everyone asked said Can't, the card opens **🛟 Backup options**:

- **Ask the whole team:** posts a drafted request to the in-app team chat at http://localhost:8000/team. It doesn't say who called out or why.
- **Ask someone on shift that day:** lists people already working that day right before or after the shift, with a ready-made "could you stay until 6 PM?" or "could you come in at 7 AM?" ask, posted to the team chat addressed to them.

On the team chat, staff pick their name, tap **I can help**, or write a message. Whoever offered shows up on the GM card with **Give [name] the shift**. It still refuses anyone already working at that time, but the GM can go past the softer rules (availability, max hours, training), which are shown as warnings first and saved on the call-out. Nothing is texted.

**Reset the demo.** Approving a swap really changes `data/schedule.csv`, and `check_engine.py` expects the original week. To start over:

```bash
git checkout -- data/schedule.csv
```

```bash
rm -f data/callouts.csv data/replies.csv data/team_chat.csv
```

**Check the GM page logic.** Runs 9 checks, two of them meant to break it, on a temporary copy of the call-outs:

```bash
python3 check_gm.py
```

**Check the replies and swap approval.** Runs 11 checks on a temporary copy of the schedule, including a made-up link, a YES after the shift is covered, and a cover who stopped qualifying before the GM approved:

```bash
python3 check_swap.py
```

**Check the worker's status link and the "no cover" message.** Runs 8 checks on a temporary copy of the data:

```bash
python3 check_status.py
```

**Check the backup options.** Runs 8 checks on a temporary copy of the data: the worker's "why" stays private, the team chat, asking people on shift, giving a volunteer the shift, and things that must be refused:

```bash
python3 check_backup.py
```

**Check the message reader.** Runs 9 example messages through it, including one meant to break it:

```bash
python3 check_parser.py
```

**What's in it:**

| File | What it does |
| --- | --- |
| `data/staff.csv` | 10 fake workers: positions, max weekly hours, availability |
| `data/schedule.csv` | One fake week of shifts (Dec 7-13, 2026) |
| `swap_engine.py` | `find_shift()` finds the exact shift or says "shift not found". `find_covers()` suggests up to 3 coworkers who aren't working then, are trained for the position, are available for the whole shift, and stay at or under max hours. It only reads the CSVs and never changes the schedule. |
| `check_engine.py` | Checks that the rules above work |
| `app.py` | Runs the staff call-out page and the GM page (standard-library web server, no installs) |
| `gm.py` | The GM side: lists call-outs with suggested covers, drafts the message from a fixed template, records Approve or Dismiss, sends the "no cover" message, and gives the worker's status page its data. Never sends anything or changes the schedule itself |
| `check_gm.py` | Checks the GM side, including "nobody qualifies" and "the manager already said yes" |
| `swap.py` | Coworker reply links, YES/Can't answers, and the GM's Approve/Deny of a swap. The only code that ever writes to `data/schedule.csv`, and only when the GM approves |
| `check_swap.py` | Checks the replies and swap approval on a copy of the schedule |
| `check_status.py` | Checks the worker's status link and the GM's "no cover" message |
| `parse_callout.py` | Reads a worker's own message (day, date, times) and finds which of their shifts it could mean. Plain rules, no AI yet |
| `check_parser.py` | Checks the message reader on 9 example messages |
| `web/staff.html` | The staff call-out page itself |
| `web/gm.html` | The GM page itself |
| `web/reply.html` | The page a coworker sees on their own link |
| `web/status.html` | The page the worker who called out sees on their status link |
| `teamchat.py` | Backup options when no one passes every rule: the team chat, asking people on shift that day to stay late or come in early, and giving the shift to someone who offered (through `swap.py`'s one-row change) |
| `check_backup.py` | Checks the backup options and that the worker's "why" never reaches coworkers |
| `web/team.html` | The all-staff team chat page (`/team`) |
