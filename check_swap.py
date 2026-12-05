"""Checks for swap.py (coworker replies and the GM's swap approval). Prints PASS or FAIL.

Run: python3 check_swap.py
Everything runs on COPIES of the synthetic data/schedule.csv and data/staff.csv in a
temporary folder. The real data/ files are never changed (check R10 proves it).
"""

import hashlib
import shutil
import sys
import tempfile
from pathlib import Path

import gm
import swap
from swap_engine import SCHEDULE_FILE, STAFF_FILE, DATA_DIR, find_shift, load_schedule

results = []
AVA = ("Ava (synthetic)", "2026-12-12", "14:00", "18:00")


def report(number, title, ok, detail):
    results.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {number}. {title}")
    print(f"       {detail}")


class Cafe:
    """A throwaway copy of the café's data, so the checks can change the schedule safely."""

    def __init__(self):
        self.dir = Path(tempfile.mkdtemp())
        self.schedule = self.dir / "schedule.csv"
        self.staff = self.dir / "staff.csv"
        self.callouts = self.dir / "callouts.csv"
        self.replies = self.dir / "replies.csv"
        shutil.copy(SCHEDULE_FILE, self.schedule)
        shutil.copy(STAFF_FILE, self.staff)

    def call_out_and_approve(self, worker, date, start, end):
        """Worker calls out (staff page), GM approves the drafted message (GM page)."""
        shift = find_shift(worker, date, start, end, load_schedule(self.schedule))
        row = {"submitted_at": "2026-12-05T10:00:00", "message": "can't make it", "status": gm.STATUS_NEW,
               **{k: shift[k] for k in ("worker", "date", "day", "start", "end", "position")}}
        gm.add_callout(row, self.callouts)
        cid = gm.callout_id(row)
        gm.decide(cid, "approve", "Can anyone cover?", self.callouts,
                  schedule=load_schedule(self.schedule), replies_path=self.replies)
        return cid

    def link(self, cid, first_name):
        return next(r["code"] for r in swap.replies_for(cid, self.replies) if r["coworker"].startswith(first_name))

    def answer(self, code, yes):
        return swap.answer(code, yes, self.replies, self.callouts)

    def approve(self, cid):
        return swap.approve_swap(cid, self.replies, self.callouts, self.schedule, self.staff)

    def deny(self, cid):
        return swap.deny_swap(cid, self.replies, self.callouts)

    def status(self, cid):
        return next(c for c in gm.read_callouts(self.callouts) if gm.callout_id(c) == cid)["status"]

    def view(self, cid):
        return next(c for c in gm.gm_view(self.callouts, load_schedule(self.schedule), self.replies)
                    if c["id"] == cid)


def refused(action):
    """(True, status, message) if the action raised a GMError/SwapError, else (False, None, '')."""
    try:
        action()
        return False, None, ""
    except gm.GMError as e:
        return True, e.status, str(e)


def main():
    real_hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (SCHEDULE_FILE, STAFF_FILE)}
    real_files_before = sorted(p.name for p in DATA_DIR.iterdir())

    # ---------- Main story: Ava calls out of Sat 2-6 ----------
    cafe = Cafe()
    original = cafe.schedule.read_bytes()
    cid = cafe.call_out_and_approve(*AVA)

    # R1. One unique link per suggested cover, and nobody else gets one
    links = swap.replies_for(cid, cafe.replies)
    names = [r["coworker"] for r in links]
    codes = [r["code"] for r in links]
    ok = (names == ["Jade (synthetic)", "Chloe (synthetic)", "Ben (synthetic)"]
          and len(set(codes)) == 3 and all(len(c) >= 20 for c in codes)
          and all(r["answer"] == swap.WAITING for r in links))
    report("R1", "Approving the message makes one unique link per cover, and no one else", ok,
           f"links for {names}, codes {min(map(len, codes))}+ characters")

    # R2. A YES is recorded and the GM sees a one-line summary
    cafe.answer(cafe.link(cid, "Jade"), True)
    view = cafe.view(cid)
    summary = (view["pending_yes"] or {}).get("summary", "")
    ok = (cafe.status(cid) == gm.STATUS_YES
          and summary == "Jade said YES to cover Ava's Sat Dec 12, 2 PM to 6 PM (barista).")
    report("R2", "A YES is recorded and the GM sees a one-line summary", ok, f"summary = {summary!r}")

    # R3. A YES alone doesn't change the schedule
    report("R3", "A YES on its own doesn't change schedule.csv", cafe.schedule.read_bytes() == original,
           "schedule copy identical after Jade's YES")

    # R8a (meant to break it). A second YES doesn't replace the first
    cafe.answer(cafe.link(cid, "Chloe"), True)
    first = cafe.view(cid)["pending_yes"]["coworker"]
    again, status, msg = refused(lambda: cafe.answer(cafe.link(cid, "Jade"), False))
    ok = first == "Jade (synthetic)" and again and status == 409
    report("R8a", "Meant to break it: a second YES doesn't replace the first, and a link answers once", ok,
           f"GM still sees {first}; Jade changing her answer -> refused ({status}): {msg}")

    # R6. Deny leaves the schedule alone and moves the next YES (Chloe) up
    cafe.deny(cid)
    nxt = cafe.view(cid)["pending_yes"]
    ok = (cafe.schedule.read_bytes() == original and nxt and nxt["coworker"] == "Chloe (synthetic)"
          and cafe.status(cid) == gm.STATUS_YES)
    report("R6", "Deny leaves the schedule alone and moves the next YES up", ok,
           f"next up = {nxt and nxt['summary']!r}")

    # R4. Approve changes exactly one row: Ava -> Chloe. Everything else is byte-identical
    cafe.approve(cid)
    before = original.decode("utf-8").splitlines(keepends=True)
    after = cafe.schedule.read_bytes().decode("utf-8").splitlines(keepends=True)
    changed = [i for i, (a, b) in enumerate(zip(before, after)) if a != b]
    one_row = (len(before) == len(after) and len(changed) == 1
               and before[changed[0]].replace("Ava (synthetic)", "Chloe (synthetic)") == after[changed[0]])
    now_chloes = find_shift("Chloe (synthetic)", "2026-12-12", "14:00", "18:00", load_schedule(cafe.schedule))
    ok = (one_row and after[0].startswith("# SYNTHETIC") and now_chloes["position"] == "barista"
          and cafe.status(cid) == gm.STATUS_COVERED)
    report("R4", "Approve changes exactly one schedule row (Ava -> Chloe), nothing else", ok,
           f"changed line: {after[changed[0]].strip() if changed else 'none'}; comment line kept = {after[0].startswith('# SYNTHETIC')}")

    # R8b (meant to break it). Pressing Approve twice changes nothing more
    snapshot = cafe.schedule.read_bytes()
    twice, status, msg = refused(lambda: cafe.approve(cid))
    report("R8b", "Meant to break it: approving the swap twice makes only one change",
           twice and status == 409 and cafe.schedule.read_bytes() == snapshot, f"second approve refused ({status}): {msg}")

    # R7 (meant to break it). Made-up link, and a reply after the shift is covered
    fake, fake_status, _ = refused(lambda: cafe.answer("ThisIsNotARealCode1234", True))
    late, late_status, late_msg = refused(lambda: cafe.answer(cafe.link(cid, "Ben"), True))
    ok = fake and fake_status == 404 and late and late_status == 409 and cafe.schedule.read_bytes() == snapshot
    report("R7", "Meant to break it: a made-up link or a late YES is refused", ok,
           f"made-up link -> {fake_status}; Ben after it's covered -> {late_status}: {late_msg}")

    # ---------- R5: the schedule changed after the YES ----------
    cafe2 = Cafe()
    cid2 = cafe2.call_out_and_approve(*AVA)
    cafe2.answer(cafe2.link(cid2, "Jade"), True)
    # Jade picks up another shift at the same time before the GM gets to it
    with open(cafe2.schedule, "a", encoding="utf-8") as f:
        f.write("2026-12-12,Sat,14:00,18:00,Jade (synthetic),register\n")
    snapshot = cafe2.schedule.read_bytes()
    blocked, status, msg = refused(lambda: cafe2.approve(cid2))
    ok = (blocked and status == 409 and "already working" in msg and cafe2.schedule.read_bytes() == snapshot
          and cafe2.status(cid2) == gm.STATUS_YES)
    report("R5", "If the cover no longer qualifies, Approve is refused and nothing changes", ok, msg)

    # R9. A "Can't" is recorded, and with no YES left the call-out goes back to waiting
    cafe3 = Cafe()
    cid3 = cafe3.call_out_and_approve(*AVA)
    cafe3.answer(cafe3.link(cid3, "Ben"), False)
    cafe3.answer(cafe3.link(cid3, "Jade"), True)
    cafe3.deny(cid3)
    ben = next(r for r in cafe3.view(cid3)["replies"] if r["coworker"].startswith("Ben"))
    ok = ben["answer"] == "no" and cafe3.status(cid3) == gm.STATUS_APPROVED and cafe3.view(cid3)["pending_yes"] is None
    report("R9", "A Can't is recorded; after the only YES is denied it waits for replies again", ok,
           f"Ben = {ben['answer']}, status = {cafe3.status(cid3)}")

    # R10. None of this touched the real data/ folder
    same = all(hashlib.sha256(p.read_bytes()).hexdigest() == real_hashes[p.name] for p in (SCHEDULE_FILE, STAFF_FILE))
    no_new = sorted(p.name for p in DATA_DIR.iterdir()) == real_files_before
    report("R10", "The real data/schedule.csv and staff.csv are unchanged, no files added", same and no_new,
           f"hashes identical = {same}, no new files = {no_new}")

    print(f"\n{sum(results)}/{len(results)} checks passed.")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
