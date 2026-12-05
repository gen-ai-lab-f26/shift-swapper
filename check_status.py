"""Checks for the worker's status link and the GM's "no cover" message. Prints PASS or FAIL.

Run: python3 check_status.py
Everything runs on COPIES of the synthetic data/schedule.csv and data/staff.csv in a
temporary folder. The real data/ files are never changed (check W8 proves it).
"""

import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

import gm
import swap
from swap_engine import DATA_DIR, SCHEDULE_FILE, STAFF_FILE, find_shift, load_schedule

results = []
AVA = ("Ava (synthetic)", "2026-12-12", "14:00", "18:00")    # 3 coworkers qualify
FINN = ("Finn (synthetic)", "2026-12-07", "07:00", "13:00")  # nobody qualifies
JADE = ("Jade (synthetic)", "2026-12-12", "10:00", "14:00")  # 2 coworkers qualify
COVER_NAMES = ("Jade", "Chloe", "Ben")


def report(number, title, ok, detail):
    results.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {number}. {title}")
    print(f"       {detail}")


def refused(action):
    """(True, http status, message) if the action was refused, else (False, None, '')."""
    try:
        action()
        return False, None, ""
    except gm.GMError as e:
        return True, e.status, str(e)


class Cafe:
    """A throwaway copy of the café's data."""

    def __init__(self):
        self.dir = Path(tempfile.mkdtemp())
        self.schedule = self.dir / "schedule.csv"
        self.staff = self.dir / "staff.csv"
        self.callouts = self.dir / "callouts.csv"
        self.replies = self.dir / "replies.csv"
        shutil.copy(SCHEDULE_FILE, self.schedule)
        shutil.copy(STAFF_FILE, self.staff)

    def call_out(self, worker, date, start, end, message="can't make it"):
        """Like the staff page: returns the saved row, including its status_code."""
        shift = find_shift(worker, date, start, end, load_schedule(self.schedule))
        row = {"submitted_at": "2026-12-05T10:00:00", "message": message, "status": gm.STATUS_NEW,
               **{k: shift[k] for k in ("worker", "date", "day", "start", "end", "position")}}
        gm.add_callout(row, self.callouts)
        return row

    def approve_message(self, cid):
        gm.decide(cid, "approve", "Can anyone cover?", self.callouts,
                  schedule=load_schedule(self.schedule), replies_path=self.replies)

    def answer(self, cid, first_name, yes):
        code = next(r["code"] for r in swap.replies_for(cid, self.replies) if r["coworker"].startswith(first_name))
        return swap.answer(code, yes, self.replies, self.callouts)

    def view(self, cid):
        return next(c for c in gm.gm_view(self.callouts, load_schedule(self.schedule), self.replies)
                    if c["id"] == cid)

    def no_cover(self, cid, text):
        return gm.send_no_cover(cid, text, self.callouts, load_schedule(self.schedule), self.replies)

    def status(self, code):
        return gm.worker_view(code, self.callouts)


def main():
    real_hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (SCHEDULE_FILE, STAFF_FILE)}
    real_files_before = sorted(p.name for p in DATA_DIR.iterdir())

    # W1. Every call-out gets its own status code, returned with the saved row
    cafe = Cafe()
    ava = cafe.call_out(*AVA, message="so sorry, can't do sat 2-6")
    jade = cafe.call_out(*JADE)
    saved = {r["worker"]: r["status_code"] for r in gm.read_callouts(cafe.callouts)}
    ok = (ava["status_code"] and jade["status_code"] and ava["status_code"] != jade["status_code"]
          and len(ava["status_code"]) >= 20 and saved["Ava (synthetic)"] == ava["status_code"])
    report("W1", "Each call-out gets its own status code, returned to the staff page", ok,
           f"codes of {len(ava['status_code'])} characters, different = {ava['status_code'] != jade['status_code']}")

    # W2 + W7. The status page follows every stage, and never names who was asked before it's covered
    cid = gm.callout_id(ava)
    seen, leaks = [], []

    def look():
        st = cafe.status(ava["status_code"])
        seen.append((st["status"], st["asked"], st["covered_by"]))
        if st["status"] != gm.STATUS_COVERED:
            text = json.dumps(st)
            leaks.extend(n for n in COVER_NAMES if n in text)
            if "Can anyone cover?" in text:
                leaks.append("the message sent to coworkers")

    look()                                      # new
    cafe.approve_message(cid); look()           # asked 3
    cafe.answer(cid, "Jade", True); look()      # someone said yes
    swap.approve_swap(cid, cafe.replies, cafe.callouts, cafe.schedule, cafe.staff); look()  # covered
    gm.decide(gm.callout_id(jade), "dismiss", path=cafe.callouts, replies_path=cafe.replies)
    dismissed = cafe.status(jade["status_code"])["status"]
    expected = [("new", 0, ""), ("message_approved", 3, ""), ("yes_received", 3, ""),
                ("covered", 3, "Jade (synthetic)")]
    report("W2", "The status page shows the right stage every step of the way", seen == expected and dismissed == "dismissed",
           f"stages = {[s[0] for s in seen]} + {dismissed}; covered by = {seen[-1][2]}")
    report("W7", "Before it's covered, the status page never names who was asked", not leaks,
           f"names or messages leaked = {leaks or 'none'}")

    # W3. Nobody qualifies: the GM sees a draft to the worker, sends it, the worker sees it
    cafe2 = Cafe()
    before = cafe2.schedule.read_bytes()
    finn = cafe2.call_out(*FINN)
    fid = gm.callout_id(finn)
    draft = cafe2.view(fid)["no_cover_draft"]
    edited = draft + "\nI'll call you tonight. - GM"
    cafe2.no_cover(fid, edited)
    st = cafe2.status(finn["status_code"])
    ok = ("Mon Dec 7, 7 AM to 1 PM" in draft and "still on the schedule" in draft
          and st["status"] == gm.STATUS_NO_COVER and st["gm_note"] == edited
          and cafe2.schedule.read_bytes() == before)
    report("W3", "No one qualifies: GM sends a message, worker sees it exactly", ok,
           f"draft = {draft!r}; worker sees the GM's text exactly = {st['gm_note'] == edited}")

    # W4. Everyone asked says Can't: now the GM can send the no-cover message
    cafe3 = Cafe()
    ava3 = cafe3.call_out(*AVA)
    cid3 = gm.callout_id(ava3)
    cafe3.approve_message(cid3)
    offered_while_waiting = bool(cafe3.view(cid3)["no_cover_draft"])
    for name in COVER_NAMES:
        cafe3.answer(cid3, name, False)
    offered_after = bool(cafe3.view(cid3)["no_cover_draft"])
    cafe3.no_cover(cid3, "Sorry Ava, no one can take it.")
    ok = (not offered_while_waiting and offered_after
          and cafe3.status(ava3["status_code"])["status"] == gm.STATUS_NO_COVER)
    report("W4", "After everyone says Can't, the GM can send the no-cover message", ok,
           f"offered while waiting = {offered_while_waiting}, offered after 3 Can'ts = {offered_after}")

    # W5 (meant to break it). Refused while someone could still cover, twice, or empty
    cafe4 = Cafe()
    a4 = cafe4.call_out(*AVA)
    c4 = gm.callout_id(a4)
    tries = {}
    tries["covers exist, nobody asked yet"] = refused(lambda: cafe4.no_cover(c4, "no one"))
    cafe4.approve_message(c4)
    tries["coworkers still waiting"] = refused(lambda: cafe4.no_cover(c4, "no one"))
    cafe4.answer(c4, "Jade", False)
    cafe4.answer(c4, "Chloe", True)
    cafe4.answer(c4, "Ben", False)
    tries["a YES is waiting"] = refused(lambda: cafe4.no_cover(c4, "no one"))
    tries["sent twice (Finn)"] = refused(lambda: cafe2.no_cover(fid, "again"))
    finn5 = Cafe()
    f5 = finn5.call_out(*FINN)
    tries["empty message"] = refused(lambda: finn5.no_cover(gm.callout_id(f5), "   "))
    late = refused(lambda: swap.answer(
        swap.replies_for(cid3, cafe3.replies)[0]["code"], True, cafe3.replies, cafe3.callouts))
    tries["coworker replies after no-cover was sent"] = late
    ok = all(r[0] for r in tries.values()) and cafe4.status(a4["status_code"])["status"] == gm.STATUS_YES
    report("W5", "Meant to break it: no-cover is refused while someone could still cover", ok,
           "; ".join(f"{k} -> {'refused ' + str(v[1]) if v[0] else 'ALLOWED'}" for k, v in tries.items()))

    # W6 (meant to break it). Made-up codes, and reply/status codes used for the wrong page
    reply_code = swap.replies_for(cid3, cafe3.replies)[0]["code"]
    checks = {
        "made-up status code": refused(lambda: cafe3.status("ThisIsNotARealCode1234")),
        "empty code": refused(lambda: cafe3.status("")),
        "coworker's reply code on status page": refused(lambda: cafe3.status(reply_code)),
        "worker's status code on reply page": refused(
            lambda: swap.reply_view(ava3["status_code"], cafe3.replies, cafe3.callouts)),
    }
    ok = all(r[0] and r[1] == 404 for r in checks.values())
    report("W6", "Meant to break it: made-up or wrong-page codes are rejected", ok,
           "; ".join(f"{k} -> {v[1]}" for k, v in checks.items()))

    # W8. The real data/ folder is untouched
    same = all(hashlib.sha256(p.read_bytes()).hexdigest() == real_hashes[p.name] for p in (SCHEDULE_FILE, STAFF_FILE))
    no_new = sorted(p.name for p in DATA_DIR.iterdir()) == real_files_before
    report("W8", "The real data/schedule.csv and staff.csv are unchanged, no files added", same and no_new,
           f"hashes identical = {same}, no new files = {no_new}")

    print(f"\n{sum(results)}/{len(results)} checks passed.")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
