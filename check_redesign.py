"""Checks for the redesign: private offers in the team chat, the GM's staff & schedule page,
the one-colour CoverMe look with line icons (no emoji, no clip art) and the IBM Plex Sans font, and the initials avatars. Prints PASS or FAIL for each.

Run: python3 check_redesign.py   (exit code 0 means all passed)
Everything that writes runs on COPIES of the synthetic data in a temporary folder. The real
data/ files are never changed (check D9 proves it). The older check_*.py files are not changed;
D10 runs them all as they are.
"""

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import gm
import roster
import teamchat
from swap_engine import DATA_DIR, SCHEDULE_FILE, STAFF_FILE, find_shift, load_schedule, load_staff

HERE = Path(__file__).parent
WEB = HERE / "web"
FINN = ("Finn (synthetic)", "2026-12-07", "07:00", "13:00")  # nobody passes every rule
# Emoji and pictograph code points (the old look used these as icons).
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿️‍]")
results = []


def report(number, title, ok, detail):
    results.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {number}. {title}")
    print(f"       {detail}")


class Cafe:
    """A throwaway copy of the café's data."""

    def __init__(self):
        self.dir = Path(tempfile.mkdtemp())
        self.schedule, self.staff = self.dir / "schedule.csv", self.dir / "staff.csv"
        self.callouts, self.replies, self.chat = self.dir / "callouts.csv", self.dir / "replies.csv", self.dir / "team_chat.csv"
        shutil.copy(SCHEDULE_FILE, self.schedule)
        shutil.copy(STAFF_FILE, self.staff)

    def call_out(self, worker, date, start, end):
        shift = find_shift(worker, date, start, end, load_schedule(self.schedule))
        row = {"submitted_at": "2026-12-07T06:12:00", "message": "so sorry", "status": gm.STATUS_NEW, "reason": "",
               **{k: shift[k] for k in ("worker", "date", "day", "start", "end", "position")}}
        gm.add_callout(row, self.callouts)
        return gm.callout_id(row)

    def team(self, viewer):
        return teamchat.team_view_for(viewer, self.chat, self.callouts, self.staff)

    def roster(self):
        return roster.roster_view(self.staff, self.schedule, self.callouts)


def main():
    real_hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (SCHEDULE_FILE, STAFF_FILE)}
    real_files_before = sorted(p.name for p in DATA_DIR.iterdir())

    # Set up: Finn calls out, the GM asks the team, Ava and Chloe offer, Ben writes a message.
    cafe = Cafe()
    fid = cafe.call_out(*FINN)
    post = teamchat.gm_post(fid, "Can anyone cover Monday 7 to 1?", "", cafe.callouts, cafe.chat,
                            load_schedule(cafe.schedule), cafe.replies, cafe.staff)
    teamchat.volunteer("Ava (synthetic)", post["id"], cafe.callouts, cafe.chat, cafe.staff)
    teamchat.volunteer("Chloe (synthetic)", post["id"], cafe.callouts, cafe.chat, cafe.staff)
    teamchat.staff_message("Ben (synthetic)", "Out of town, sorry!", cafe.chat, cafe.staff)

    # D1. Someone who didn't offer sees no one's offer
    ben = cafe.team("Ben (synthetic)")
    text = json.dumps(ben["posts"])
    ok = ([p["kind"] for p in ben["posts"]] == ["help", "message"] and "volunteers" not in text
          and "Ava" not in text and "Chloe" not in text and ben["posts"][0]["you_offered"] is False)
    report("D1", "Team chat: a coworker who didn't offer can't see who offered", ok,
           f"Ben sees posts = {[p['kind'] for p in ben['posts']]}; names of people who offered in his view = "
           f"{[n for n in ('Ava', 'Chloe') if n in text]}")

    # D2. Someone who offered sees only their own offer
    chloe = cafe.team("Chloe (synthetic)")
    offers = [p for p in chloe["posts"] if p["kind"] == "volunteer"]
    ok = (len(offers) == 1 and offers[0]["author"] == "Chloe (synthetic)" and chloe["posts"][0]["you_offered"] is True
          and "Ava" not in json.dumps(chloe["posts"]))
    report("D2", "Team chat: a person who offered sees only their own offer", ok,
           f"Chloe sees offers by = {[p['author'] for p in offers]}; her button says offered = {chloe['posts'][0]['you_offered']}")

    # D3. No name picked yet, or a made-up name: no offers at all. The GM still sees both.
    anon, fake = cafe.team(""), cafe.team("Zed")
    sched = load_schedule(cafe.schedule)
    items = teamchat.with_backup(gm.gm_view(cafe.callouts, sched, cafe.replies), sched, cafe.replies, cafe.chat)
    gm_sees = sorted(v["name"] for v in next(c for c in items if c["id"] == fid)["backup"]["volunteers"])
    ok = (all(p["kind"] != "volunteer" for p in anon["posts"] + fake["posts"])
          and gm_sees == ["Ava (synthetic)", "Chloe (synthetic)"])
    report("D3", "Team chat: nobody else sees offers, but the GM still sees everyone who offered", ok,
           f"offers shown with no name = {sum(p['kind'] == 'volunteer' for p in anon['posts'])}, "
           f"with a made-up name = {sum(p['kind'] == 'volunteer' for p in fake['posts'])}; GM sees = {gm_sees}")

    # D4. Staff & schedule page: training, hours and availability match the CSV files
    view = cafe.roster()
    people = {p["name"]: p for p in view["people"]}
    ava, ivan = people["Ava (synthetic)"], people["Ivan (synthetic)"]
    all_shifts = [s for p in view["people"] for s in p["shifts"]]
    ok = (len(view["people"]) == len(load_staff(cafe.staff)) and len(all_shifts) == len(load_schedule(cafe.schedule))
          and [d["day"] for d in view["week"]] == ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
          and view["week"][0]["date"] == "2026-12-07" and view["positions"] == ["barista", "kitchen", "register"]
          and ava["positions"] == ["barista", "register"] and ava["hours"] == 20 and ava["max_hours"] == 24
          and ava["availability"]["Mon"] == [["07:00", "15:00"]] and ava["availability"]["Tue"] == []
          and ivan["hours"] == 32 and ivan["max_hours"] == 32)
    report("D4", "Staff page: everyone's training, hours and availability match the CSV files", ok,
           f"{len(view['people'])} staff, {len(all_shifts)} shifts; Ava {ava['positions']} {ava['hours']:g}/{ava['max_hours']:g} h, "
           f"Mon {ava['availability']['Mon']}; Ivan {ivan['hours']:g}/{ivan['max_hours']:g} h")

    # D5. Staff page marks call-outs, covers and shifts outside someone's availability
    finn_mon = next(s for s in people["Finn (synthetic)"]["shifts"] if s["date"] == "2026-12-07")
    outside_before = sum(s["outside_availability"] for s in all_shifts)
    teamchat.give_shift(fid, "Chloe (synthetic)", cafe.callouts, cafe.chat, cafe.schedule, cafe.staff, cafe.replies)
    after = {p["name"]: p for p in cafe.roster()["people"]}
    chloe_mon = [s for s in after["Chloe (synthetic)"]["shifts"] if s["date"] == "2026-12-07"]
    covering = next((s for s in chloe_mon if s["covering_for"]), None)
    ok = (finn_mon["called_out"] == gm.STATUS_NEW and outside_before == 0
          and not any(s["date"] == "2026-12-07" for s in after["Finn (synthetic)"]["shifts"])
          and covering is not None and covering["covering_for"] == "Finn (synthetic)"
          and covering["outside_availability"] is True)
    report("D5", "Staff page: shows who called out, who's covering, and shifts outside availability", ok,
           f"Finn Mon before = {finn_mon['called_out']!r}; after giving it to Chloe she has "
           f"{[(s['start'], s['end'], s['covering_for']) for s in chloe_mon]}, outside her availability = "
           f"{covering and covering['outside_availability']}; outside availability on the synthetic week = {outside_before}")

    # D6. No emoji left in the pages or in any message the app writes
    files = sorted(WEB.glob("*.html")) + [WEB / "ui.js"] + [p for p in sorted(HERE.glob("*.py")) if not p.name.startswith("check_")]
    found = {p.name: sorted(set(EMOJI.findall(p.read_text(encoding="utf-8")))) for p in files}
    found = {k: v for k, v in found.items() if v}
    drafts = [teamchat.draft_help(gm.read_callouts(cafe.callouts)[0])]
    ok = not found and not any(EMOJI.search(d) for d in drafts)
    report("D6", "No emoji in any page, in ui.js, or in the app's Python files (icons are SVG pictures now)", ok,
           f"checked {len(files)} files; files with emoji = {found or 'none'}")

    # D7. The one-colour look, the shared icons, and the old wording is gone
    pages = {p.name: p.read_text(encoding="utf-8") for p in WEB.glob("*.html")}
    old_orange = [n for n, t in pages.items() if "#e8572a" in t.lower() or "#ff7a4d" in t.lower()]
    no_icons = [n for n, t in pages.items() if '<script src="/assets/ui.js"></script>' not in t]
    wording = [n for n, t in pages.items() if re.search(r"like you('d| would) (text|say it to) your GM|say it like you would", t, re.I)]
    # CoverMe look (Dec 8): one navy accent, the bundled IBM Plex Sans font (Sky's pick), no gradients, line icons only.
    no_font = [n for n, t in pages.items() if 'font-family: "IBM Plex Sans"; src: url("/assets/fonts/IBMPlexSans.ttf")' not in t
               or 'font: 15px/1.5 "IBM Plex Sans"' not in t or "Nunito" in t]
    not_one_colour = [n for n, t in pages.items() if "--brand: #1f3a5f" not in t or "gradient(135deg" in t
                      or "radial-gradient" in t]
    clipart = [k for k in ("C.yellow", "C.pink", "INK", "AVATAR_COLORS") if k in (WEB / "ui.js").read_text(encoding="utf-8")]
    ok = (not old_orange and not no_icons and not wording and not no_font and not not_one_colour and not clipart
          and 'stroke: "currentColor"' in (WEB / "ui.js").read_text(encoding="utf-8")
          and (WEB / "fonts" / "IBMPlexSans.ttf").exists() and (WEB / "fonts" / "OFL.txt").exists()
          and not (WEB / "fonts" / "Nunito.ttf").exists())
    report("D7", "Every page uses the one navy accent, the bundled IBM Plex Sans font (no Nunito), the shared line icons, and the old line is gone", ok,
           f"pages = {len(pages)}; still orange = {old_orange or 'none'}; missing icons = {no_icons or 'none'}; "
           f"not on IBM Plex Sans = {no_font or 'none'}; not one colour = {not_one_colour or 'none'}; clip art left = {clipart or 'none'}; "
           f"old wording = {wording or 'none'}")

    # D8. Avatars show each person's initials (no animal drawings), and the pages use them
    js = (WEB / "ui.js").read_text(encoding="utf-8")
    pages = {p.name: p.read_text(encoding="utf-8") for p in WEB.glob("*.html")}
    with_people = ["staff.html", "team.html", "gm.html", "gm_staff.html"]
    names = [p["name"] for p in load_staff(cafe.staff)]
    initials = {n.split()[0]: n.split()[0][0] for n in names}
    ok = ("function initialsFor" in js and "ANIMALS" not in js and "animal" not in js.lower()
          and all("UI.avatar" in pages[n] or "UI.paintAvatar" in pages[n] for n in with_people))
    report("D8", "Avatars show each person's initials in a coloured circle (no animals)", ok,
           f"initialsFor in ui.js = {'function initialsFor' in js}; animal drawings left = {'animal' in js.lower()}; "
           f"pages using the shared avatar = {sum('UI.avatar' in pages[n] or 'UI.paintAvatar' in pages[n] for n in with_people)}"
           f"/{len(with_people)}; e.g. " + ", ".join(f"{k}={v}" for k, v in list(initials.items())[:4]))

    # D9. The web server serves the new pages, and the real data/ folder is untouched
    import app
    server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
    app.Handler.log_message = lambda *a: None
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"

    def get(path):
        try:
            with urllib.request.urlopen(base + path) as r:
                body = r.read()
                return r.status, r.headers.get("Content-Type", ""), (body if path.endswith(".ttf") else body.decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, "", ""
    page, api, asset, sneaky = get("/gm/staff"), get("/api/gm/staff"), get("/assets/ui.js"), get("/assets/../app.py")
    font = get("/assets/fonts/IBMPlexSans.ttf")
    old_font = get("/assets/fonts/Nunito.ttf")  # the old font is gone: must be 404
    team = get("/api/team?me=Ben%20(synthetic)")
    server.shutdown()
    same = all(hashlib.sha256(p.read_bytes()).hexdigest() == real_hashes[p.name] for p in (SCHEDULE_FILE, STAFF_FILE))
    no_new = sorted(p.name for p in DATA_DIR.iterdir()) == real_files_before
    ok = (page[0] == 200 and "Staff &amp; schedule" in page[2] and api[0] == 200 and len(json.loads(api[2])["people"]) == 10
          and asset[0] == 200 and "javascript" in asset[1] and sneaky[0] == 404
          and font[0] == 200 and font[1] == "font/ttf" and font[2] == (WEB / "fonts" / "IBMPlexSans.ttf").read_bytes()
          and old_font[0] == 404
          and team[0] == 200 and all(p["kind"] != "volunteer" for p in json.loads(team[2])["posts"])
          and same and no_new)
    report("D9", "Server: /gm/staff, /api/gm/staff, /assets/ui.js and the font work, other files (and the old Nunito font) aren't served, data/ untouched", ok,
           f"/gm/staff {page[0]}, /api/gm/staff {api[0]}, /assets/ui.js {asset[0]}, font {font[0]}, old font {old_font[0]}, /assets/../app.py {sneaky[0]}, "
           f"/api/team {team[0]}; data unchanged = {same}, no new files = {no_new}")

    # D10. Every older check still passes, with its file unchanged
    older = sorted(p.name for p in HERE.glob("check_*.py") if p.name != Path(__file__).name)
    runs = {n: subprocess.run([sys.executable, n], cwd=HERE, capture_output=True, text=True) for n in older}
    summary = {n: (r.returncode, (re.findall(r"(\d+/\d+) checks passed", r.stdout) or ["exit " + str(r.returncode)])[-1])
               for n, r in runs.items()}
    ok = all(code == 0 for code, _ in summary.values())
    report("D10", "Every older check still passes", ok, "; ".join(f"{n} {s}" for n, (_, s) in summary.items()))

    print(f"\n{sum(results)}/{len(results)} checks passed.")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
