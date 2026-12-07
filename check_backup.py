"""Checks for the backup options (teamchat.py): the worker's "why", the team chat, and asking
people on shift to stay late or come in early. Prints PASS or FAIL for each check.

Run: python3 check_backup.py   (exit code 0 means all passed)
Everything runs on COPIES of the synthetic data/schedule.csv and data/staff.csv in a
temporary folder. The real data/ files are never changed (check B8 proves it).
"""

import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

import gm
import swap
import teamchat
from swap_engine import DATA_DIR, SCHEDULE_FILE, STAFF_FILE, find_shift, load_schedule

results = []
FINN = ("Finn (synthetic)", "2026-12-07", "07:00", "13:00")  # nobody passes every rule
AVA = ("Ava (synthetic)", "2026-12-12", "14:00", "18:00")    # 3 coworkers qualify
REASON = "my grandma is in the hospital"


def report(number, title, ok, detail):
    results.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {number}. {title}")
    print(f"       {detail}")


def refused(action):
    try:
        action()
        return False, None
    except gm.GMError as e:
        return True, e.status


class Cafe:
    """A throwaway copy of the café's data."""

    def __init__(self):
        self.dir = Path(tempfile.mkdtemp())
        self.schedule = self.dir / "schedule.csv"
        self.staff = self.dir / "staff.csv"
        self.callouts = self.dir / "callouts.csv"
        self.replies = self.dir / "replies.csv"
        self.chat = self.dir / "team_chat.csv"
        shutil.copy(SCHEDULE_FILE, self.schedule)
        shutil.copy(STAFF_FILE, self.staff)

    def call_out(self, worker, date, start, end, reason=""):
        shift = find_shift(worker, date, start, end, load_schedule(self.schedule))
        row = {"submitted_at": "2026-12-07T06:12:00", "message": "so sorry can't come in",
               "status": gm.STATUS_NEW, "reason": reason,
               **{k: shift[k] for k in ("worker", "date", "day", "start", "end", "position")}}
        gm.add_callout(row, self.callouts)
        return row, gm.callout_id(row)

    def view(self, cid):
        sched = load_schedule(self.schedule)
        items = gm.gm_view(self.callouts, sched, self.replies)
        teamchat.with_backup(items, sched, self.replies, self.chat)
        return next(c for c in items if c["id"] == cid)

    def post(self, cid, text, to=""):
        return teamchat.gm_post(cid, text, to, self.callouts, self.chat, load_schedule(self.schedule),
                                self.replies, self.staff)

    def offer(self, name, post_id):
        return teamchat.volunteer(name, post_id, self.callouts, self.chat, self.staff)

    def give(self, cid, name):
        return teamchat.give_shift(cid, name, self.callouts, self.chat, self.schedule, self.staff, self.replies)


def main():
    real_hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (SCHEDULE_FILE, STAFF_FILE)}
    real_files_before = sorted(p.name for p in DATA_DIR.iterdir())

    # B1. The worker's "why" is saved, survives the GM's decisions, and only the GM sees it
    cafe = Cafe()
    finn, fid = cafe.call_out(*FINN, reason=REASON)
    ava, aid = cafe.call_out(*AVA, reason=REASON)
    gm_view_draft = cafe.view(aid)["draft"]
    gm.decide(aid, "approve", gm_view_draft, cafe.callouts,
              schedule=load_schedule(cafe.schedule), replies_path=cafe.replies)
    saved = {r["worker"]: r["reason"] for r in gm.read_callouts(cafe.callouts)}
    fview = cafe.view(fid)
    outgoing = [gm_view_draft, fview["no_cover_draft"], fview["backup"]["help_draft"]] + \
               [o["draft"] for o in fview["backup"]["on_shift"]]
    reply_page = json.dumps(swap.reply_view(swap.replies_for(aid, cafe.replies)[0]["code"],
                                            cafe.replies, cafe.callouts))
    leaked = [t for t in outgoing + [reply_page] if "hospital" in t]
    ok = (saved == {"Finn (synthetic)": REASON, "Ava (synthetic)": REASON}
          and fview["reason"] == REASON and not leaked)
    report("B1", "The worker's \"why\" is saved, shown to the GM, and never in messages to others", ok,
           f"saved after approve = {saved['Ava (synthetic)'] == REASON}; GM sees it = {fview['reason'] == REASON}; "
           f"found in {len(outgoing) + 1} outgoing texts = {len(leaked)}")

    # B2. Nobody qualifies: backup options show, with people on shift that day and a stay/come-early ask
    b = fview["backup"]
    names = [o["name"] for o in b["on_shift"]]
    chloe = next((o for o in b["on_shift"] if o["name"] == "Chloe (synthetic)"), None)
    ok = (b is not None and names == ["Chloe (synthetic)"] and chloe["kind"] == "come in early"
          and "come in at 7 AM instead of 1 PM on Mon Dec 7" in chloe["draft"]
          and "Finn" not in b["help_draft"] and "Mon Dec 7, 7 AM to 1 PM" in b["help_draft"]
          and cafe.view(aid)["backup"] is None)
    report("B2", "No one qualifies: GM gets the team-chat draft and who's on shift that day", ok,
           f"on shift = {names} (Ava and Ivan work 7-3, so they're left out); ask = {chloe and chloe['draft']!r}; "
           f"Ava's Sat call-out (has covers) shows backup = {cafe.view(aid)['backup'] is not None}")

    # B3. GM posts to everyone and to Chloe; staff tap "I can help"; the GM sees who offered
    help_post = cafe.post(fid, b["help_draft"])
    ask_post = cafe.post(fid, chloe["draft"], to="Chloe (synthetic)")
    cafe.offer("Ava (synthetic)", help_post["id"])
    cafe.offer("Chloe (synthetic)", ask_post["id"])
    teamchat.staff_message("Ben (synthetic)", "I'm out of town, sorry!", cafe.chat, cafe.staff)
    team = teamchat.team_view(cafe.chat, cafe.callouts, cafe.staff)
    vols = {v["name"]: v for v in cafe.view(fid)["backup"]["volunteers"]}
    ok = ([p["kind"] for p in team["posts"]] == ["help", "ask", "volunteer", "volunteer", "message"]
          and team["posts"][0]["open"] and team["posts"][1]["to"] == "Chloe (synthetic)"
          and set(vols) == {"Ava (synthetic)", "Chloe (synthetic)"}
          and vols["Ava (synthetic)"]["blocked"].startswith("already working 7 AM to 3 PM")
          and not vols["Chloe (synthetic)"]["blocked"]
          and vols["Chloe (synthetic)"]["warnings"] == ["only available Mon 12 PM to 8 PM, not the whole shift"]
          and "hospital" not in json.dumps(team))
    report("B3", "Team chat: GM asks everyone and Chloe, staff offer, GM sees who can take it", ok,
           f"posts = {[p['kind'] for p in team['posts']]}; Ava blocked = {vols['Ava (synthetic)']['blocked']!r}; "
           f"Chloe warnings = {vols['Chloe (synthetic)']['warnings']}")

    # B4. GM gives the shift to Chloe: one schedule row changes, the worker's status says covered
    before = cafe.schedule.read_text(encoding="utf-8").splitlines()
    row = cafe.give(fid, "Chloe (synthetic)")
    after = cafe.schedule.read_text(encoding="utf-8").splitlines()
    changed = [(a, b2) for a, b2 in zip(before, after) if a != b2]
    st = gm.worker_view(finn["status_code"], cafe.callouts)
    ok = (len(before) == len(after) and changed == [("2026-12-07,Mon,07:00,13:00,Finn (synthetic),barista",
                                                     "2026-12-07,Mon,07:00,13:00,Chloe (synthetic),barista")]
          and row["status"] == gm.STATUS_COVERED and st["covered_by"] == "Chloe (synthetic)"
          and row["backup_note"].startswith("From the team chat.")
          and not teamchat.team_view(cafe.chat, cafe.callouts, cafe.staff)["posts"][0]["open"])
    report("B4", "GM gives the shift to a volunteer: exactly one schedule row changes", ok,
           f"changed rows = {changed}; status = {row['status']}; note = {row['backup_note']!r}")

    # B5 (meant to break it). Things the backup options must refuse
    cafe2 = Cafe()
    _, f2 = cafe2.call_out(*FINN)
    _, a2 = cafe2.call_out(*AVA)
    p2 = cafe2.post(f2, "Anyone free Monday morning?")
    cafe2.offer("Ava (synthetic)", p2["id"])
    before2 = cafe2.schedule.read_bytes()
    tries = {
        "post when coworkers can still cover": refused(lambda: cafe2.post(a2, "help!")),
        "empty post": refused(lambda: cafe2.post(f2, "   ")),
        "ask the person who called out": refused(lambda: cafe2.post(f2, "hi", to="Finn (synthetic)")),
        "name not on staff list": refused(lambda: cafe2.offer("Zed", p2["id"])),
        "worker offers on own shift": refused(lambda: cafe2.offer("Finn (synthetic)", p2["id"])),
        "offer twice": refused(lambda: cafe2.offer("Ava (synthetic)", p2["id"])),
        "made-up post": refused(lambda: cafe2.offer("Ben (synthetic)", "nope")),
        "give to someone who didn't offer": refused(lambda: cafe2.give(f2, "Chloe (synthetic)")),
        "give to someone working then (Ava 7-3)": refused(lambda: cafe2.give(f2, "Ava (synthetic)")),
        "offer after it's covered (Finn, cafe 1)": refused(lambda: cafe.offer("Ben (synthetic)", help_post["id"])),
        "give again after covered": refused(lambda: cafe.give(fid, "Ava (synthetic)")),
    }
    ok = all(r[0] for r in tries.values()) and cafe2.schedule.read_bytes() == before2
    report("B5", "Meant to break it: bad posts, offers and hand-offs are refused, schedule untouched", ok,
           "; ".join(f"{k} -> {'refused ' + str(v[1]) if v[0] else 'ALLOWED'}" for k, v in tries.items()))

    # B6. Covers existed but everyone said Can't: backup opens only once nobody is left to answer
    cafe3 = Cafe()
    _, a3 = cafe3.call_out(*AVA)
    gm.decide(a3, "approve", "Can anyone cover?", cafe3.callouts,
              schedule=load_schedule(cafe3.schedule), replies_path=cafe3.replies)
    while_waiting = cafe3.view(a3)["backup"] is not None
    for r in swap.replies_for(a3, cafe3.replies):
        swap.answer(r["code"], False, cafe3.replies, cafe3.callouts)
    after_cants = cafe3.view(a3)["backup"]
    report("B6", "After everyone asked says Can't, the backup options open", (not while_waiting) and after_cants is not None,
           f"shown while waiting = {while_waiting}; shown after 3 Can'ts = {after_cants is not None}; "
           f"on shift Sat = {[o['name'] for o in (after_cants or {}).get('on_shift', [])]}")

    # B7. The GM already sent "no one can cover": backup options still work afterwards
    cafe4 = Cafe()
    _, f4 = cafe4.call_out(*FINN)
    gm.send_no_cover(f4, "Sorry, no one yet.", cafe4.callouts, load_schedule(cafe4.schedule), cafe4.replies)
    shown = cafe4.view(f4)["backup"] is not None
    p4 = cafe4.post(f4, "Anyone?")
    cafe4.offer("Chloe (synthetic)", p4["id"])
    row4 = cafe4.give(f4, "Chloe (synthetic)")
    report("B7", "Backup options still work after the GM sent the no-cover message", shown and row4["status"] == "covered",
           f"shown = {shown}; final status = {row4['status']}")

    # B8. The real data/ folder is untouched
    same = all(hashlib.sha256(p.read_bytes()).hexdigest() == real_hashes[p.name] for p in (SCHEDULE_FILE, STAFF_FILE))
    no_new = sorted(p.name for p in DATA_DIR.iterdir()) == real_files_before
    report("B8", "The real data/schedule.csv and staff.csv are unchanged, no files added", same and no_new,
           f"hashes identical = {same}, no new files = {no_new}")

    print(f"\n{sum(results)}/{len(results)} checks passed.")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
