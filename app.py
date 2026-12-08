"""CoverMe web app: the staff call-out page and the GM page.

Run:  python3 app.py
Then open http://localhost:8000 (staff) or http://localhost:8000/gm (GM) in a browser.
The GM's staff & schedule page (who works when, availability, training) is http://localhost:8000/gm/staff.
Coworkers answer on their own link, http://localhost:8000/reply/<code>, which the GM
page shows after the GM approves a drafted message. The worker who called out follows
their request on http://localhost:8000/status/<code>, shown after they call out.

The worker picks their name and types their message in their own words, like
"can't do sat 2-6". parse_callout.py finds which of their shifts that means, and
the worker confirms it before anything is saved. Nothing is ever guessed silently.

Python standard library only (no installs, Python 3.9+). It READS data/schedule.csv through
swap_engine.py and never changes it. Each call-out is added as one row to
data/callouts.csv. The GM page (gm.py) shows each call-out with suggested covers and a
drafted message. Nothing is sent to anyone: the GM shares each coworker's link by hand.
data/schedule.csv only changes when the GM approves a swap after a coworker's YES (swap.py).
"""

import json
import re
from urllib.parse import parse_qs, urlsplit
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from gm import (
    STATUS_NEW, GMError, add_callout, decide, gm_view, read_callouts, send_no_cover, worker_view,
)
import ai_client
from ai_drafts import with_ai_drafts
from ai_parse import looks_like_trick, understand_ai
from swap import answer, approve_swap, deny_swap, reply_view
from swap_engine import ShiftNotFoundError, find_shift, load_schedule
import roster
import teamchat

PORT = 8000
PAGE_FILE = Path(__file__).parent / "web" / "staff.html"
GM_PAGE_FILE = Path(__file__).parent / "web" / "gm.html"
REPLY_PAGE_FILE = Path(__file__).parent / "web" / "reply.html"
STATUS_PAGE_FILE = Path(__file__).parent / "web" / "status.html"
TEAM_PAGE_FILE = Path(__file__).parent / "web" / "team.html"
GM_STAFF_PAGE_FILE = Path(__file__).parent / "web" / "gm_staff.html"
# Shared files every page loads (icons and initials avatars). Only these names are served.
ASSETS = {"ui.js": ("ui.js", "text/javascript; charset=utf-8"),
          "fonts/IBMPlexSans.ttf": ("fonts/IBMPlexSans.ttf", "font/ttf")}  # the bundled font (web/fonts/OFL.txt)
# Reply links: /reply/<code>, where code is the random token from swap.create_links().
REPLY_PATH = re.compile(r"^/(api/)?reply/([A-Za-z0-9_-]{16,64})$")
# Status links: /status/<code>, the worker's own view of their call-out.
STATUS_PATH = re.compile(r"^/(api/)?status/([A-Za-z0-9_-]{16,64})$")
MAX_MESSAGE_LENGTH = 500
MAX_REASON_LENGTH = 300


def already_called_out(shift):
    return any(
        c["worker"] == shift["worker"] and c["date"] == shift["date"]
        and c["start"] == shift["start"] and c["end"] == shift["end"]
        for c in read_callouts()
    )


def save_callout(shift, message, reason=""):
    """Add one row to data/callouts.csv (creates the file the first time)."""
    row = {
        "submitted_at": datetime.now().isoformat(timespec="seconds"),
        "worker": shift["worker"],
        "date": shift["date"],
        "day": shift["day"],
        "start": shift["start"],
        "end": shift["end"],
        "position": shift["position"],
        "message": message,
        "status": STATUS_NEW,  # only the GM page changes this
        "reason": reason,  # the worker's optional "why", shown only to the GM
    }
    add_callout(row)
    return row


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body, content_type):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")  # always the newest page, never an old copy
        self.end_headers()
        self.wfile.write(data)

    def _json(self, status, obj):
        self._send(status, json.dumps(obj), "application/json; charset=utf-8")

    def do_GET(self):
        reply = REPLY_PATH.match(self.path)
        status = STATUS_PATH.match(self.path)
        if status and not status.group(1):
            self._send(200, STATUS_PAGE_FILE.read_text(encoding="utf-8"), "text/html; charset=utf-8")
        elif status:
            self._run(lambda: {"status": worker_view(status.group(2))})
        elif reply and not reply.group(1):
            self._send(200, REPLY_PAGE_FILE.read_text(encoding="utf-8"), "text/html; charset=utf-8")
        elif reply:
            self._run(lambda: {"reply": reply_view(reply.group(2))})
        elif self.path in ("/", "/staff"):
            self._send(200, PAGE_FILE.read_text(encoding="utf-8"), "text/html; charset=utf-8")
        elif self.path == "/api/shifts":
            # Every shift on the schedule, so the page can list each worker's own shifts.
            self._json(200, load_schedule())
        elif self.path == "/gm":
            self._send(200, GM_PAGE_FILE.read_text(encoding="utf-8"), "text/html; charset=utf-8")
        elif self.path == "/api/gm/callouts":
            # The AI rewrites the drafts in a friendlier voice; the templates stay if it can't.
            self._json(200, {"callouts": with_ai_drafts(teamchat.with_backup(gm_view()))})
        elif self.path == "/team":
            self._send(200, TEAM_PAGE_FILE.read_text(encoding="utf-8"), "text/html; charset=utf-8")
        elif urlsplit(self.path).path == "/api/team":
            # Each person sees the chat without who offered to help (only the GM sees that).
            me = parse_qs(urlsplit(self.path).query).get("me", [""])[0]
            self._json(200, teamchat.team_view_for(me))
        elif self.path == "/gm/staff":
            self._send(200, GM_STAFF_PAGE_FILE.read_text(encoding="utf-8"), "text/html; charset=utf-8")
        elif self.path == "/api/gm/staff":
            self._json(200, roster.roster_view())
        elif self.path.startswith("/assets/") and self.path[len("/assets/"):] in ASSETS:
            name, kind = ASSETS[self.path[len("/assets/"):]]
            data = (Path(__file__).parent / "web" / name).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "max-age=3600" if kind == "font/ttf" else "no-cache")
            self.end_headers()
            self.wfile.write(data)
        else:
            self._send(404, "Not found", "text/plain; charset=utf-8")

    def _read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        data = json.loads(self.rfile.read(length) or b"{}")
        if not isinstance(data, dict):
            raise ValueError("expected a JSON object")
        return data

    def do_POST(self):
        reply = REPLY_PATH.match(self.path)
        if reply and reply.group(1):
            self._reply(reply.group(2))
        elif self.path == "/api/gm/no-cover":
            self._gm_no_cover()
        elif self.path in ("/api/gm/swap/approve", "/api/gm/swap/deny"):
            self._gm_swap(self.path.rsplit("/", 1)[1])
        elif self.path in ("/api/gm/team/post", "/api/gm/backup/give", "/api/team/message",
                           "/api/team/volunteer"):
            self._team(self.path)
        elif self.path == "/api/understand":
            self._understand()
        elif self.path == "/api/callout":
            self._callout()
        elif self.path in ("/api/gm/approve", "/api/gm/dismiss"):
            self._gm_decide(self.path.rsplit("/", 1)[1])
        else:
            self._send(404, "Not found", "text/plain; charset=utf-8")

    def _understand(self):
        """Read the worker's own message and say which of their shifts it could mean."""
        try:
            data = self._read_json()
            worker = str(data["worker"])
            message = " ".join(str(data.get("message", "")).split())[:MAX_MESSAGE_LENGTH]
        except (ValueError, KeyError, TypeError):
            self._json(400, {"ok": False, "error": "Please pick your name and write a message."})
            return
        if not worker or not message:
            self._json(400, {"ok": False, "error": "Please pick your name and write a message."})
            return
        # The AI reads the message first; the plain rules take over if it's off, unsure or wrong.
        result = understand_ai(worker, message)
        result.pop("ai_note", None)  # for checks and debugging, not for the page
        result["ok"] = True
        self._json(200, result)

    def _callout(self):
        try:
            data = self._read_json()
            worker, date = data["worker"], data["date"]
            start, end = data["start"], data["end"]
            message = " ".join(str(data.get("message", "")).split())[:MAX_MESSAGE_LENGTH]
            reason = " ".join(str(data.get("reason", "")).split())[:MAX_REASON_LENGTH]
        except (ValueError, KeyError, TypeError):
            self._json(400, {"ok": False, "error": "Please pick your name and a shift."})
            return

        # Only accept a shift that really is on the schedule. No guessing.
        try:
            shift = find_shift(worker, date, start, end)
        except (ShiftNotFoundError, AttributeError) as e:
            self._json(400, {"ok": False, "error": str(e)})
            return

        # A "why" that tries to give the app orders isn't saved: the page asks again.
        if looks_like_trick(reason) or looks_like_trick(message):
            self._json(400, {"ok": False, "tricky": True,
                             "error": "Hmm, can't do that. Which shift would you like to try and find coverage for?"})
            return

        if already_called_out(shift):
            self._json(409, {"ok": False, "error": "You've already called out of this shift. Your General Manager has it."})
            return

        self._json(200, {"ok": True, "callout": save_callout(shift, message, reason)})

    def _gm_decide(self, action):
        """The GM approves the drafted message or dismisses a call-out. Nothing is sent."""
        try:
            data = self._read_json()
            cid = str(data["id"])
        except (ValueError, KeyError, TypeError):
            self._json(400, {"ok": False, "error": "Missing call-out id."})
            return
        try:
            row = decide(cid, "approve" if action == "approve" else "dismiss", data.get("draft"))
        except GMError as e:
            self._json(e.status, {"ok": False, "error": str(e)})
            return
        self._json(200, {"ok": True, "callout": row})

    def _run(self, action):
        """Run a GM or swap action and answer with JSON. Its errors carry their own HTTP status."""
        try:
            result = action()
        except GMError as e:
            self._json(e.status, {"ok": False, "error": str(e)})
            return
        self._json(200, {"ok": True, **result})

    def _reply(self, code):
        """A coworker taps YES or Can't on their own link. Buttons only, no free text."""
        try:
            choice = self._read_json().get("answer")
        except (ValueError, TypeError):
            choice = None
        if choice not in ("yes", "no"):
            self._json(400, {"ok": False, "error": "Tap YES or Can't."})
            return
        self._run(lambda: {"reply": answer(code, choice == "yes")})

    def _gm_swap(self, action):
        """The GM approves or denies the first YES. Only approve changes schedule.csv."""
        try:
            cid = str(self._read_json()["id"])
        except (ValueError, KeyError, TypeError):
            self._json(400, {"ok": False, "error": "Missing call-out id."})
            return
        self._run(lambda: {"callout": (approve_swap if action == "approve" else deny_swap)(cid)})

    def _gm_no_cover(self):
        """The GM tells the worker no one can cover. Shows only on the worker's status link."""
        try:
            data = self._read_json()
            cid = str(data["id"])
        except (ValueError, KeyError, TypeError):
            self._json(400, {"ok": False, "error": "Missing call-out id."})
            return
        self._run(lambda: {"callout": send_no_cover(cid, data.get("text"))})

    def _team(self, path):
        """Team chat and backup options (teamchat.py). Nothing is texted to anyone."""
        try:
            data = self._read_json()
        except (ValueError, TypeError):
            self._json(400, {"ok": False, "error": "Something went wrong. Try again."})
            return
        if path == "/api/gm/team/post":
            self._run(lambda: {"post": teamchat.gm_post(str(data.get("id", "")), data.get("text"),
                                                        str(data.get("to") or ""))})
        elif path == "/api/gm/backup/give":
            self._run(lambda: {"callout": teamchat.give_shift(str(data.get("id", "")), str(data.get("name", "")),
                                                                      confirm_over_hours=data.get("confirm_over_hours") is True)})
        elif path == "/api/team/message":
            self._run(lambda: {"post": teamchat.staff_message(data.get("author"), data.get("text"))})
        else:
            self._run(lambda: {"post": teamchat.volunteer(data.get("author"), str(data.get("post", "")))})

    def log_message(self, fmt, *args):
        print(f"[{self.log_date_time_string()}] {fmt % args}")


if __name__ == "__main__":
    print("CoverMe, Dec 8 version (Relay, IBM Plex Sans, tricky-message fix)")
    print(f"Staff call-out page: http://localhost:{PORT}")
    print(f"GM page:             http://localhost:{PORT}/gm")
    print(f"GM staff & schedule: http://localhost:{PORT}/gm/staff")
    print(f"Team chat:           http://localhost:{PORT}/team   (Ctrl+C to stop)")
    key, model, on = ai_client.settings()
    if key and on:
        print(f"AI: on ({model}). If it's slow or offline, the plain rules take over.")
    else:
        print("AI: off (no OPENROUTER_API_KEY in .env). Using the plain rules.")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
