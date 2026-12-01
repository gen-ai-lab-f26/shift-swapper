"""Staff call-out page: a tiny website where a worker says which shift they can't work.

Run:  python3 app.py
Then open http://localhost:8000 in a browser.

The worker picks their name and types their message in their own words, like
"can't do sat 2-6". parse_callout.py finds which of their shifts that means, and
the worker confirms it before anything is saved. Nothing is ever guessed silently.

Python standard library only (no installs, Python 3.9+). It READS data/schedule.csv through
swap_engine.py and never changes it. Each call-out is added as one row to
data/callouts.csv, which the GM page will read later. Nothing is sent to anyone.
"""

import csv
import json
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from parse_callout import understand
from swap_engine import DATA_DIR, ShiftNotFoundError, find_shift, load_schedule

PORT = 8000
PAGE_FILE = Path(__file__).parent / "web" / "staff.html"
CALLOUTS_FILE = DATA_DIR / "callouts.csv"
CALLOUT_FIELDS = ["submitted_at", "worker", "date", "day", "start", "end", "position", "message", "status"]
MAX_MESSAGE_LENGTH = 500


def read_callouts():
    if not CALLOUTS_FILE.exists():
        return []
    with open(CALLOUTS_FILE, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def already_called_out(shift):
    return any(
        c["worker"] == shift["worker"] and c["date"] == shift["date"]
        and c["start"] == shift["start"] and c["end"] == shift["end"]
        for c in read_callouts()
    )


def save_callout(shift, message):
    """Add one row to data/callouts.csv (creates the file the first time)."""
    is_new = not CALLOUTS_FILE.exists()
    row = {
        "submitted_at": datetime.now().isoformat(timespec="seconds"),
        "worker": shift["worker"],
        "date": shift["date"],
        "day": shift["day"],
        "start": shift["start"],
        "end": shift["end"],
        "position": shift["position"],
        "message": message,
        "status": "new",  # the GM page will change this later
    }
    with open(CALLOUTS_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CALLOUT_FIELDS)
        if is_new:
            writer.writeheader()
        writer.writerow(row)
    return row


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body, content_type):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json(self, status, obj):
        self._send(status, json.dumps(obj), "application/json; charset=utf-8")

    def do_GET(self):
        if self.path in ("/", "/staff"):
            self._send(200, PAGE_FILE.read_text(encoding="utf-8"), "text/html; charset=utf-8")
        elif self.path == "/api/shifts":
            # Every shift on the schedule, so the page can list each worker's own shifts.
            self._json(200, load_schedule())
        else:
            self._send(404, "Not found", "text/plain; charset=utf-8")

    def _read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        data = json.loads(self.rfile.read(length) or b"{}")
        if not isinstance(data, dict):
            raise ValueError("expected a JSON object")
        return data

    def do_POST(self):
        if self.path == "/api/understand":
            self._understand()
        elif self.path == "/api/callout":
            self._callout()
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
        result = understand(worker, message)
        result["ok"] = True
        self._json(200, result)

    def _callout(self):
        try:
            data = self._read_json()
            worker, date = data["worker"], data["date"]
            start, end = data["start"], data["end"]
            message = " ".join(str(data.get("message", "")).split())[:MAX_MESSAGE_LENGTH]
        except (ValueError, KeyError, TypeError):
            self._json(400, {"ok": False, "error": "Please pick your name and a shift."})
            return

        # Only accept a shift that really is on the schedule. No guessing.
        try:
            shift = find_shift(worker, date, start, end)
        except (ShiftNotFoundError, AttributeError) as e:
            self._json(400, {"ok": False, "error": str(e)})
            return

        if already_called_out(shift):
            self._json(409, {"ok": False, "error": "You've already called out of this shift. Your GM has it."})
            return

        self._json(200, {"ok": True, "callout": save_callout(shift, message)})

    def log_message(self, fmt, *args):
        print(f"[{self.log_date_time_string()}] {fmt % args}")


if __name__ == "__main__":
    print(f"Staff call-out page running at http://localhost:{PORT}  (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
