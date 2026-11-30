"""Checks for swap_engine.py. Prints PASS or FAIL for each check.

Run: python3 check_engine.py
Uses the SYNTHETIC data in data/. The test request is the one from INTENT.md:
Ava can't work Sat 2-6 (2026-12-12, 14:00-18:00, barista).
"""

import hashlib
import sys

from swap_engine import (
    SCHEDULE_FILE, ShiftNotFoundError, evaluate_all, find_covers, find_shift,
)

REQUEST = ("Ava (synthetic)", "2026-12-12", "14:00", "18:00")
results = []


def report(number, title, ok, detail):
    results.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {number}. {title}")
    print(f"       {detail}")


def excluded_only_for(name, rule_words, shift, covers):
    """True if `name` is not a suggested cover AND their ONLY failed rule mentions rule_words.
    'Only' matters: it proves this rule is what kept them out, not some other rule."""
    person = next(r for r in evaluate_all(shift) if r["name"] == name)
    not_suggested = name not in [c["name"] for c in covers]
    ok = not_suggested and len(person["failed"]) == 1 and rule_words in person["failed"][0]
    return ok, f"{name}: failed rules = {person['failed']}"


def main():
    schedule_hash_before = hashlib.sha256(SCHEDULE_FILE.read_bytes()).hexdigest()

    shift = find_shift(*REQUEST)
    covers = find_covers(shift)
    names = [c["name"] for c in covers]

    # 1. A normal request returns covers
    ok = (1 <= len(covers) <= 3
          and REQUEST[0] not in names
          and all(c["reasons"] for c in covers))
    report(1, "Normal request returns up to 3 covers with reasons", ok,
           f"covers = {names}")

    # 2. A shift that doesn't exist gives an error (a near-miss: right day, wrong end time)
    try:
        find_shift("Ava (synthetic)", "2026-12-12", "14:00", "16:00")
        report(2, "Missing shift gives 'shift not found'", False, "no error was raised (it guessed)")
    except ShiftNotFoundError as e:
        report(2, "Missing shift gives 'shift not found'", "Shift not found" in str(e), str(e))

    # 3. Someone with an overlapping shift is excluded (Diego works Sat 12:00-16:00)
    ok, detail = excluded_only_for("Diego (synthetic)", "already working", shift, covers)
    report(3, "Overlapping shift is excluded", ok, detail)

    # 4. Someone not trained for the position is excluded (Emma isn't a barista)
    ok, detail = excluded_only_for("Emma (synthetic)", "not trained", shift, covers)
    report(4, "Untrained worker is excluded", ok, detail)

    # 5. Someone who'd go over max hours is excluded (Finn: 18 + 4 = 22 > 20)
    ok, detail = excluded_only_for("Finn (synthetic)", "over max", shift, covers)
    report(5, "Worker who'd go over max hours is excluded", ok, detail)

    # 6. Bonus: the engine never edited schedule.csv
    schedule_hash_after = hashlib.sha256(SCHEDULE_FILE.read_bytes()).hexdigest()
    report(6, "schedule.csv is unchanged", schedule_hash_before == schedule_hash_after,
           "file contents identical before and after" if schedule_hash_before == schedule_hash_after
           else "FILE WAS CHANGED")

    print(f"\n{sum(results)}/{len(results)} checks passed.")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
