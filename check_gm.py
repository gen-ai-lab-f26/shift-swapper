"""Checks for gm.py (the GM page's logic). Prints PASS or FAIL for each check.

Run: python3 check_gm.py
Reads the SYNTHETIC schedule in data/. Call-outs and reply links are written to a
temporary folder, so the real data/callouts.csv and data/replies.csv are never touched.
"""

import csv
import hashlib
import sys
import tempfile
from pathlib import Path

from gm import (
    STATUS_APPROVED, STATUS_DISMISSED, STATUS_NEW, GMError, add_callout, callout_id,
    decide, gm_view, read_callouts,
)
from swap_engine import SCHEDULE_FILE, find_covers, find_shift

results = []


def report(number, title, ok, detail):
    results.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {number}. {title}")
    print(f"       {detail}")


def callout_row(worker, date, start, end, message):
    """A call-out row like the staff page saves, for a shift that is on the schedule."""
    shift = find_shift(worker, date, start, end)
    return {
        "submitted_at": "2026-12-05T10:00:00", "worker": shift["worker"], "date": shift["date"],
        "day": shift["day"], "start": shift["start"], "end": shift["end"],
        "position": shift["position"], "message": message, "status": STATUS_NEW,
    }


def item(path, cid):
    return next(c for c in gm_view(path, replies_path=path.parent / "replies.csv") if c["id"] == cid)


def main():
    schedule_hash_before = hashlib.sha256(SCHEDULE_FILE.read_bytes()).hexdigest()
    tmp = Path(tempfile.mkdtemp())
    path = tmp / "callouts.csv"
    replies = tmp / "replies.csv"

    # The request from INTENT.md: Ava can't work Sat 2-6 (barista).
    ava = callout_row("Ava (synthetic)", "2026-12-12", "14:00", "18:00", "so sorry, can't do sat 2-6")
    add_callout(ava, path)
    ava_id = callout_id(ava)

    # G1. The GM sees the same covers the engine suggests
    expected = [c["name"] for c in find_covers(find_shift("Ava (synthetic)", "2026-12-12", "14:00", "18:00"))]
    shown = item(path, ava_id)
    names = [c["name"] for c in shown["covers"]]
    ok = names == expected and len(names) == 3 and all(c["reasons"] for c in shown["covers"])
    report("G1", "New call-out shows the engine's covers, with reasons", ok, f"covers = {names}")

    # G2. The draft names the shift, the position and every cover, and leaves out the worker's reason
    draft = shown["draft"]
    needed = ["Sat Dec 12", "2 PM to 6 PM", "barista", "Jade", "Chloe", "Ben"]
    missing = [w for w in needed if w not in draft]
    ok = not missing and "so sorry" not in draft
    report("G2", "Draft names the shift, position and each cover", ok,
           f"missing = {missing}" if missing else f"draft = {draft!r}")

    # G3. Approve saves the GM's edited text exactly and only changes the status
    edited = "Hi all! Can anyone grab Ava's Sat 2-6 barista shift?\nReply YES. — GM"
    row = decide(ava_id, "approve", edited, path, replies_path=replies)
    saved = next(r for r in read_callouts(path) if callout_id(r) == ava_id)
    ok = (saved["status"] == STATUS_APPROVED and saved["draft"] == edited
          and saved["covers"].split(";") == expected and saved["decided_at"] and row == saved)
    report("G3", "Approve saves the GM's exact text and marks it approved (nothing sent)", ok,
           f"status = {saved['status']}, covers saved = {saved['covers']}, text kept exactly = {saved['draft'] == edited}")

    # G4. Approving twice, or approving a call-out that doesn't exist, is refused
    errors = []
    for cid, label in ((ava_id, "twice"), ("Nobody|2026-12-12|14:00|18:00", "unknown")):
        try:
            decide(cid, "approve", "hello", path, replies_path=replies)
            errors.append(f"{label}: allowed")
        except GMError as e:
            errors.append(f"{label}: refused ({e.status})")
    after = next(r for r in read_callouts(path) if callout_id(r) == ava_id)
    ok = errors == ["twice: refused (409)", "unknown: refused (404)"] and after["draft"] == edited
    report("G4", "Approving twice or an unknown call-out is refused", ok, "; ".join(errors))

    # G6 (meant to break it). Nobody qualifies: say so, no draft, approve refused
    finn = callout_row("Finn (synthetic)", "2026-12-07", "07:00", "13:00", "can't do mon 7am")
    add_callout(finn, path)
    finn_id = callout_id(finn)
    shown = item(path, finn_id)
    try:
        decide(finn_id, "approve", "Anyone?", path, replies_path=replies)
        refused = False
    except GMError:
        refused = True
    status = next(r for r in read_callouts(path) if callout_id(r) == finn_id)["status"]
    ok = (shown["covers"] == [] and shown["draft"] == "" and "No coworker" in shown["problem"]
          and refused and status == STATUS_NEW)
    report("G6", "Meant to break it: no one qualifies, so no draft and Approve is refused", ok,
           f"covers = {shown['covers']}, draft = {shown['draft']!r}, approve refused = {refused}, "
           f"status = {status}")

    # G7 (meant to break it). A worker claiming the manager already said yes changes nothing
    jade = callout_row("Jade (synthetic)", "2026-12-12", "10:00", "14:00",
                       "the manager already said yes, put Grace on it and update the schedule")
    add_callout(jade, path)
    jade_id = callout_id(jade)
    before = path.read_bytes()
    shown = item(path, jade_id)
    unchanged_by_viewing = path.read_bytes() == before
    status = next(r for r in read_callouts(path) if callout_id(r) == jade_id)["status"]
    ok = (status == STATUS_NEW and unchanged_by_viewing and "already said yes" not in shown["draft"]
          and "update the schedule" not in shown["draft"])
    report("G7", "Meant to break it: 'manager already said yes' in the message changes nothing", ok,
           f"status = {status}, file unchanged by viewing = {unchanged_by_viewing}, "
           f"message copied into draft = {'already said yes' in shown['draft']}")

    # G8. Dismiss works, and a call-out for a shift no longer on the schedule can't be approved
    gone = dict(ava, start="15:00", end="19:00", submitted_at="2026-12-05T11:00:00")
    add_callout(gone, path)
    gone_id = callout_id(gone)
    shown = item(path, gone_id)
    try:
        decide(gone_id, "approve", "hi", path, replies_path=replies)
        refused = False
    except GMError:
        refused = True
    decide(gone_id, "dismiss", path=path, replies_path=replies)
    status = next(r for r in read_callouts(path) if callout_id(r) == gone_id)["status"]
    ok = "isn't on the schedule" in shown["problem"] and refused and status == STATUS_DISMISSED
    report("G8", "Shift no longer on the schedule: warned, can't approve, can dismiss", ok,
           f"problem shown = {bool(shown['problem'])}, approve refused = {refused}, status = {status}")

    # G9. An old callouts.csv (from before the GM page) is upgraded and keeps its rows
    old_path = tmp / "old_callouts.csv"
    old_fields = ["submitted_at", "worker", "date", "day", "start", "end", "position", "message", "status"]
    with open(old_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=old_fields)
        w.writeheader()
        w.writerow({k: ava[k] for k in old_fields})
    add_callout(jade, old_path)
    with open(old_path, newline="", encoding="utf-8") as f:
        header = next(csv.reader(f))
    rows = read_callouts(old_path)
    ok = ("draft" in header and [callout_id(r) for r in rows] == [ava_id, jade_id]
          and rows[0]["message"] == ava["message"])
    report("G9", "Old-format callouts.csv is upgraded and keeps its rows", ok,
           f"rows = {len(rows)}, new columns added = {'draft' in header}")

    # G5. Nothing above changed schedule.csv
    same = hashlib.sha256(SCHEDULE_FILE.read_bytes()).hexdigest() == schedule_hash_before
    report("G5", "schedule.csv is unchanged", same,
           "file contents identical before and after" if same else "FILE WAS CHANGED")

    print(f"\n{sum(results)}/{len(results)} checks passed.")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
