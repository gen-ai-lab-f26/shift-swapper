# AGENTS.md: rules for your coding agent

Your agent reads this file first. Keep it short and current.

## Project

- **What this builds:** A tool for a small café's GM: when a worker can't make a shift, it finds that exact shift and suggests up to 3 coworkers who aren't already working then, are trained for the position, are available, and stay under their max hours, then drafts a message the GM approves before anything is sent or the schedule changes. Today only the scheduling engine (`swap_engine.py`) exists, running on the synthetic data in `data/`.
- **Who it's for:** see `INTENT.md`
- **Stack:** Python 3.12+ with only the standard library (no installs). Data lives in CSV files in `data/` (synthetic for now). Web app: `app.py` (standard-library server). AI: optional, through OpenRouter (`ai_client.py`, key in `.env`); it reads call-out texts and drafts messages, never picks covers, and the app falls back to plain rules without it.
- **Product Page:** `docs/index.md`, plain Markdown that GitHub Pages turns into the team's public page. Fill it only with facts from `INTENT.md` and `TEST_LOG.md`, and leave a [bracket] where the team has no answer yet.

## Commands

- **Install:** Nothing to install. Needs Python 3.12 or newer (`python3 --version`).
- **Run:** `python3 swap_engine.py` (example: finds covers for a synthetic Sat 14:00-18:00 shift)
- **Check:** `python3 check_engine.py` (prints PASS/FAIL per check; exit code 0 means all passed)
- **Check the AI step:** `python3 check_ai.py` (fake-AI break-it checks, plus real-AI checks when `.env` has a key)

## Rules

1. **Plan first.** Before changing more than one file, propose a short plan and wait for a yes.
2. **Small changes.** One change at a time, small enough to explain in a sentence.
3. **Explain it.** Say what changed, why, what could break, and how you checked it.
4. **Check your work.** Run the checks and record the results in `TEST_LOG.md`. Never invent a result.
5. **No secrets in code.** Read keys from `.env`. Add new variable names to `.env.example`, never their values.
6. **Ask before acting on the world.** Don't send messages, spend money or publish anything without a person's OK.
7. **Stop when stuck.** If a fix fails twice, stop, say what failed, and ask before trying a third way.
