"""Checks for the two problems outside tester 2 (a coffee shop shift leader) found on Dec 8.
Prints PASS or FAIL for each check.

Run: python3 check_maya.py   (exit code 0 means all passed)

  1. The General Manager could give a shift to someone over their max weekly hours (Ben)
     with one tap. Now the page shows a clear warning and asks "Are you sure?" first, and
     the server refuses unless that second yes was given.  (M1-M5)
  2. "Not the next one but the one after that" was saved as Diego's Friday shift. Diego was
     working his Tuesday shift at that moment, so "next" is Friday and "the one after that"
     is Saturday. Now the code counts the shifts itself, and the AI has to agree. (M6-M9)

Everything runs on COPIES of data/schedule.csv and data/staff.csv in a temporary folder,
and the AI is a fake one (no internet). The real data/ files are never changed (M10).
"""

import hashlib
import json
import shutil
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from datetime import datetime
from http.server import ThreadingHTTPServer
from pathlib import Path

import ai_parse
import gm
import teamchat
from parse_callout import understand
from swap_engine import DATA_DIR, SCHEDULE_FILE, STAFF_FILE, find_shift, load_schedule

results = []
DIEGO = "Diego (synthetic)"
BEN, CHLOE = "Ben (synthetic)", "Chloe (synthetic)"
DIEGO_FRI = (DIEGO, "2026-12-11", "07:00", "15:00")  # nobody passes every rule, so the team chat opens
MAYA_TEXT = "I can't make my upcoming shift, not the next one but the one after that"
DURING_TUE_SHIFT = datetime(2026, 12, 8, 10, 20)     # when Maya sent it: Diego was working Tue 7-3


def report(number, title, ok, detail):
    results.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {number}. {title}")
    print(f"       {detail}")


def refused(action):
    try:
        action()
        return None
    except gm.GMError as e:
        return e


def days(result):
    return [s["day"] for s in result["matches"]]


def fake(answer):
    return lambda system, prompt: answer


class Cafe:
    """A throwaway copy of the cafe's data, with Diego's Friday called out and Ben + Chloe offering."""

    def __init__(self):
        self.dir = Path(tempfile.mkdtemp())
        self.schedule, self.staff = self.dir / "schedule.csv", self.dir / "staff.csv"
        self.callouts, self.replies, self.chat = (self.dir / n for n in ("callouts.csv", "replies.csv", "team_chat.csv"))
        shutil.copy(SCHEDULE_FILE, self.schedule)
        shutil.copy(STAFF_FILE, self.staff)
        shift = find_shift(*DIEGO_FRI, load_schedule(self.schedule))
        row = {"submitted_at": "2026-12-08T10:20:49", "message": MAYA_TEXT, "status": gm.STATUS_NEW, "reason": "",
               **{k: shift[k] for k in ("worker", "date", "day", "start", "end", "position")}}
        gm.add_callout(row, self.callouts)
        self.cid = gm.callout_id(row)
        post = teamchat.gm_post(self.cid, teamchat.draft_help(row), "", self.callouts, self.chat,
                                load_schedule(self.schedule), self.replies, self.staff)
        for name in (BEN, CHLOE):
            teamchat.volunteer(name, post["id"], self.callouts, self.chat, self.staff)

    def volunteers(self):
        sched = load_schedule(self.schedule)
        items = teamchat.with_backup(gm.gm_view(self.callouts, sched, self.replies), sched, self.replies, self.chat)
        return {v["name"]: v for v in next(c for c in items if c["id"] == self.cid)["backup"]["volunteers"]}

    def give(self, name, confirm=False):
        return teamchat.give_shift(self.cid, name, self.callouts, self.chat, self.schedule, self.staff,
                                   self.replies, confirm_over_hours=confirm)

    def fri_worker(self):
        return next(s["worker"] for s in load_schedule(self.schedule) if s["date"] == "2026-12-11" and s["start"] == "07:00" and s["end"] == "15:00"
                    and s["position"] == "barista")


def main():
    real_hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (SCHEDULE_FILE, STAFF_FILE)}
    real_files_before = sorted(p.name for p in DATA_DIR.iterdir())

    # M1. The GM page knows Ben would go over his hours (and that Chloe wouldn't)
    cafe = Cafe()
    vols = cafe.volunteers()
    ok = ("over max of 20" in vols[BEN]["over_hours"] and vols[CHLOE]["over_hours"] == "")
    report("M1", "The General Manager page flags who would go over their max hours", ok,
           f"Ben: \"{vols[BEN]['over_hours']}\"; Chloe: \"{vols[CHLOE]['over_hours'] or 'not over'}\"")

    # M2. BREAK IT: one tap to give Ben the shift is refused, and nothing changes
    before = cafe.schedule.read_bytes()
    err = refused(lambda: cafe.give(BEN))
    ok = (err is not None and err.status == 409 and "over max of 20" in str(err)
          and cafe.schedule.read_bytes() == before and gm.read_callouts(cafe.callouts)[0]["status"] == gm.STATUS_NEW)
    report("M2", "Giving Ben the shift without confirming is refused, schedule unchanged", ok,
           f"refused = {err is not None} ({err and err.status}): \"{err}\"; schedule unchanged = {cafe.schedule.read_bytes() == before}")

    # M3. With the second yes it goes through, and the note says the GM chose to go over
    row = cafe.give(BEN, confirm=True)
    ok = (row["status"] == gm.STATUS_COVERED and row["covered_by"] == BEN and cafe.fri_worker() == BEN
          and "confirmed going over the hour limit" in row["backup_note"])
    report("M3", "After \"Are you sure?\" -> yes, Ben gets it and the note records the choice", ok,
           f"status = {row['status']}; Fri 7-3 barista now = {cafe.fri_worker()}; note = \"{row['backup_note']}\"")

    # M4. Someone under their hours (Chloe) still needs only one tap
    cafe2 = Cafe()
    row = cafe2.give(CHLOE)
    report("M4", "Chloe (not over her hours) still takes one tap, no extra step", row["covered_by"] == CHLOE,
           f"covered_by = {row['covered_by']}; note = \"{row['backup_note']}\"")

    # M5. The page has the warning and the confirm step; the server needs a real true
    page = (Path(__file__).parent / "web" / "gm.html").read_text(encoding="utf-8")
    import app
    cafe3 = Cafe()
    real = (gm.CALLOUTS_FILE, teamchat.CHAT_FILE)
    orig_give = teamchat.give_shift
    teamchat.give_shift = lambda cid, name, confirm_over_hours=False: orig_give(
        cid, name, cafe3.callouts, cafe3.chat, cafe3.schedule, cafe3.staff, cafe3.replies, confirm_over_hours)
    server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
    app.Handler.log_message = lambda *a: None
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def give_over_http(extra):
        body = json.dumps({"id": cafe3.cid, "name": BEN, **extra}).encode()
        req = urllib.request.Request(f"http://127.0.0.1:{server.server_address[1]}/api/gm/backup/give",
                                     data=body, method="POST", headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code
    codes = [give_over_http({}), give_over_http({"confirm_over_hours": "yes"}), give_over_http({"confirm_over_hours": True})]
    server.shutdown()
    teamchat.give_shift = orig_give
    ok = ("Over the hour limit" in page and "Are you sure?" in page and "confirm_over_hours: true" in page
          and codes == [409, 409, 200] and (gm.CALLOUTS_FILE, teamchat.CHAT_FILE) == real)
    report("M5", "Page shows the warning + \"Are you sure?\"; server only accepts a real yes", ok,
           f"warning on page = {'Over the hour limit' in page}; confirm step = {'Are you sure?' in page}; "
           f"server answers: no confirm {codes[0]}, confirm \"yes\" (text) {codes[1]}, confirm true {codes[2]}")

    # M6. BREAK IT: Maya's exact message, sent while Diego was working Tuesday -> Saturday (rules)
    r = understand(DIEGO, MAYA_TEXT, now=DURING_TUE_SHIFT)
    ok = r["status"] == "one_match" and days(r) == ["Sat"]
    report("M6", "\"Not the next one but the one after that\" picks Saturday (plain rules)", ok,
           f"Diego's shifts: Tue 7-3 (working now), Fri 7-3, Sat 12-4 -> {r['status']} {days(r)} ({r['understood']})")

    # M7. The AI path: an AI that says Friday (the old bug) is thrown out; one that says Saturday is used
    wrong = ai_parse.understand_ai(DIEGO, MAYA_TEXT, now=DURING_TUE_SHIFT, ask=fake({"shift_ids": ["S2"], "sure": True}))
    right = ai_parse.understand_ai(DIEGO, MAYA_TEXT, now=DURING_TUE_SHIFT, ask=fake({"shift_ids": ["S3"], "sure": True}))
    off = ai_parse.understand_ai(DIEGO, MAYA_TEXT, now=DURING_TUE_SHIFT, ask=fake(None))
    ok = (days(wrong) == ["Sat"] and wrong["read_by"] == "rules" and "the one after that" in wrong["ai_note"]
          and days(right) == ["Sat"] and right["read_by"] == "ai" and days(off) == ["Sat"])
    report("M7", "With the AI: an answer of Friday is rejected, Saturday is used, AI off still gives Saturday", ok,
           f"AI says Fri -> {days(wrong)} by {wrong['read_by']} (\"{wrong['ai_note']}\"); AI says Sat -> {days(right)} "
           f"by {right['read_by']}; AI off -> {days(off)}")

    # M8. "Next" skips a shift that has already started, and the AI is told so
    nxt = understand(DIEGO, "can't do my next shift", now=DURING_TUE_SHIFT)
    early = understand(DIEGO, "can't do my next shift", now=datetime(2026, 12, 8, 6, 0))
    prompt = ai_parse.build_prompt(nxt["shifts"], "x", DURING_TUE_SHIFT.date(), DURING_TUE_SHIFT)
    ok = (days(nxt) == ["Fri"] and days(early) == ["Tue"] and "S1: Tuesday Dec 8" in prompt
          and "(already started)" in prompt.splitlines()[2] and "time now is 10:20" in prompt)
    report("M8", "\"My next shift\" skips the one he's working now, and the AI sees which shifts already started", ok,
           f"at 10:20 -> {days(nxt)}; at 6:00 (before Tue starts) -> {days(early)}; prompt line: \"{prompt.splitlines()[2]}\"")

    # M9. Normal messages read the same as before (no false "next")
    same = {m: understand(DIEGO, m, now=DURING_TUE_SHIFT) for m in
            ("can't make next saturday", "cant make it next week sorry", "can't do fri 7-3", "my next morning shift")}
    got = {m: (r["status"], days(r)) for m, r in same.items()}
    ok = (got["can't make next saturday"] == ("one_match", ["Sat"]) and got["cant make it next week sorry"][0] == "no_clues"
          and got["can't do fri 7-3"] == ("one_match", ["Fri"]) and got["my next morning shift"] == ("one_match", ["Fri"]))
    report("M9", "Other messages still read right (\"next saturday\", \"next week\", \"fri 7-3\")", ok,
           "; ".join(f"\"{m}\" -> {s} {d}" for m, (s, d) in got.items()))

    # M10. The real data/ files were never touched
    same_files = all(hashlib.sha256(p.read_bytes()).hexdigest() == real_hashes[p.name] for p in (SCHEDULE_FILE, STAFF_FILE))
    no_new = sorted(p.name for p in DATA_DIR.iterdir()) == real_files_before
    report("M10", "The real data/ files are unchanged", same_files and no_new,
           f"schedule.csv and staff.csv unchanged = {same_files}; no new files in data/ = {no_new}")

    print(f"\n{sum(results)}/{len(results)} checks passed.")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
