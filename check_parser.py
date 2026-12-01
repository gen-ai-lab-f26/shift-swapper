"""Checks for parse_callout.py: does a worker's own message map to the right shift?

Run: python3 check_parser.py   (prints PASS or FAIL for each; exit code 0 means all passed)
Uses the SYNTHETIC data in data/. The page always asks the worker to confirm,
so "the right answer" here means: what the page would offer them to confirm.
"""

import sys
from datetime import date

from parse_callout import understand

TODAY = date(2026, 12, 7)  # pretend it's Monday of the synthetic week

# (worker, message, expected status, expected matching shifts as "Day start-end")
CASES = [
    ("Ava (synthetic)", "so sorry, can't do sat 2-6", "one_match", ["Sat 14:00-18:00"]),
    ("Ava (synthetic)", "cant make saturday 2pm to 6pm", "one_match", ["Sat 14:00-18:00"]),
    ("Ava (synthetic)", "sick, can't make dec 9", "one_match", ["Wed 07:00-15:00"]),
    ("Ava (synthetic)", "can't come in 12/12", "one_match", ["Sat 14:00-18:00"]),
    ("Diego (synthetic)", "can't do tomorrow", "one_match", ["Tue 07:00-15:00"]),
    ("Ava (synthetic)", "can't make my 7am shift", "several", ["Mon 07:00-15:00", "Wed 07:00-15:00"]),
    ("Ava (synthetic)", "I'm sick and can't come in", "no_clues", []),
    # TEST_LOG check 5: Jade's Tuesday shift is 12-8, not 2-8, so it must NOT guess.
    ("Jade (synthetic)", "I am sick, can't work my 2-8pm shift on Tuesday", "no_match", []),
    ("Ava (synthetic)", "can't do friday", "no_match", []),
]


def main():
    results = []
    for i, (worker, message, want_status, want_shifts) in enumerate(CASES, 1):
        r = understand(worker, message, today=TODAY)
        got = [f"{s['day']} {s['start']}-{s['end']}" for s in r["matches"]]
        ok = r["status"] == want_status and got == want_shifts
        results.append(ok)
        print(f"[{'PASS' if ok else 'FAIL'}] P{i}. {worker}: {message!r}")
        print(f"       {r['status']}, understood '{r['understood']}', matches {got}")
    print(f"\n{sum(results)}/{len(results)} checks passed.")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
