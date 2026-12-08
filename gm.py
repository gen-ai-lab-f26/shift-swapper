"""GM side of CoverMe: review call-outs, see suggested covers, approve a drafted message.

Used by app.py (the /gm page) and check_gm.py. Python standard library only.

What this file does:
  gm_view()                 -> every call-out, and for each NEW one: up to 3 covers (from
                               swap_engine.find_covers) with reasons, plus a drafted message
  decide(id, "approve", draft) -> records that the GM approved the message (status
                               "message_approved", saves the exact text the GM approved)
  decide(id, "dismiss")     -> records that the GM dismissed the call-out

What this file never does:
  - It never sends a message to anyone. "Approved" only records the GM's decision and
    makes one private reply link per cover (swap.py), which the GM shares by hand.
  - It never changes data/schedule.csv. Only swap.approve_swap() does, after a coworker's
    YES and the GM's approval of the swap.
  - The worker's own message is never copied into the draft and never changes a status.
    Only the GM pressing a button does.

The worker who called out gets a private status link (status_code) to see where their
request stands (worker_view). When no one can cover, the GM can send them a message
(send_no_cover), which only appears on that status link.

Each call-out is identified by worker + date + start + end. The staff page refuses a
second call-out for the same shift, so that combination is unique.
"""

import csv
import os
import secrets
import threading
from datetime import date as Date, datetime

from swap_engine import DATA_DIR, ShiftNotFoundError, find_covers, find_shift, load_schedule

CALLOUTS_FILE = DATA_DIR / "callouts.csv"
CALLOUT_FIELDS = [
    "submitted_at", "worker", "date", "day", "start", "end", "position", "message", "status",
    "covers", "draft", "decided_at", "covered_by", "swap_decided_at",
    "status_code", "worker_note", "note_sent_at",
    "reason", "backup_note",  # added for the backup options (teamchat.py); new columns go last
]
STATUS_NEW = "new"
STATUS_APPROVED = "message_approved"
STATUS_YES = "yes_received"      # a coworker said YES; the GM decides on the swap
STATUS_COVERED = "covered"       # the GM approved the swap and the schedule was updated
STATUS_NO_COVER = "no_cover"     # nobody could cover; the GM sent the worker a message
STATUS_DISMISSED = "dismissed"
MAX_DRAFT_LENGTH = 1000

# One lock for every read-change-write of callouts.csv, replies.csv and schedule.csv (the web
# server runs requests in threads). Re-entrant, because decide() calls swap.create_links().
_lock = threading.RLock()


class GMError(Exception):
    """A GM action that can't be done. `status` is the HTTP status the page should get."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


# ---------- Reading and writing callouts.csv ----------

def read_callouts(path=CALLOUTS_FILE):
    """All call-outs. Rows from before the GM page existed get the new columns, left empty."""
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return [{field: (row.get(field) or "") for field in CALLOUT_FIELDS} for row in rows]


def write_callouts(rows, path=CALLOUTS_FILE):
    """Rewrite the whole file with the current columns. Writes to a temp file first,
    so a crash halfway can't leave a half-written callouts.csv."""
    tmp = path.with_suffix(".csv.tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CALLOUT_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in CALLOUT_FIELDS})
    os.replace(tmp, path)


def add_callout(row, path=CALLOUTS_FILE):
    """Add one call-out (used by the staff page). Upgrades an old-format file on the way.
    Gives the call-out a private status code for the worker's status link (row is updated)."""
    row.setdefault("status_code", secrets.token_urlsafe(16))
    with _lock:
        rows = read_callouts(path)
        rows.append(row)
        write_callouts(rows, path)


def callout_id(row):
    return f"{row['worker']}|{row['date']}|{row['start']}|{row['end']}"


# ---------- The drafted message ----------

def _first_name(name):
    return name.replace("(synthetic)", "").split()[0] if name.strip() else name


def _time12(hhmm):
    hours, minutes = (int(x) for x in hhmm.split(":"))
    suffix = "PM" if hours >= 12 else "AM"
    hours = hours % 12 or 12
    return f"{hours}:{minutes:02d} {suffix}" if minutes else f"{hours} {suffix}"


def _join_names(names):
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]


def draft_message(shift, covers):
    """A plain-text message to the suggested covers, built from a fixed template (no AI).

    Returns "" when there are no covers: we never draft a message to nobody.
    The worker's reason for calling out is private and is NOT included.
    """
    if not covers:
        return ""
    day = Date.fromisoformat(shift["date"])
    when = f"{day:%a %b} {day.day}"
    names = _join_names([_first_name(c["name"]) for c in covers])
    return (
        f"Hi {names}! {_first_name(shift['worker'])} can't make their {shift['position']} shift "
        f"on {when}, {_time12(shift['start'])} to {_time12(shift['end'])}. "
        "Can you cover it? Reply YES if you can. The first YES gets it, "
        "and I'll confirm before the schedule changes. Thanks!"
    )


def draft_no_cover(row):
    """The message to the worker when nobody can cover. Fixed template, no AI."""
    day = Date.fromisoformat(row["date"])
    return (
        f"Hi {_first_name(row['worker'])}, I couldn't find anyone free to cover your "
        f"{day:%a %b} {day.day}, {_time12(row['start'])} to {_time12(row['end'])} shift, "
        "so you're still on the schedule. Can you make it? If not, let's talk. Thanks!"
    )


# ---------- What the GM page shows ----------

def _covers_for(row, schedule):
    """(shift, covers, problem). problem is a sentence when the shift isn't on the schedule."""
    try:
        shift = find_shift(row["worker"], row["date"], row["start"], row["end"], schedule)
    except ShiftNotFoundError:
        return None, [], ("This shift isn't on the schedule any more, so no covers can be "
                          "suggested. Check the schedule, then dismiss this call-out.")
    return shift, find_covers(shift, schedule=schedule), ""


def _yes_summary(row, reply):
    day = Date.fromisoformat(row["date"])
    return (f"{_first_name(reply['coworker'])} said YES to cover {_first_name(row['worker'])}'s "
            f"{day:%a %b} {day.day}, {_time12(row['start'])} to {_time12(row['end'])} ({row['position']}).")


def _no_cover_reason(row, schedule, replies_path):
    """'' if the GM may tell the worker nobody can cover, otherwise why not.

    Allowed only when no one is left who could say yes: either no coworker qualified in
    the first place, or every coworker who was asked said Can't or had their YES denied.
    """
    import swap
    if row["status"] == STATUS_NEW:
        _, covers, _ = _covers_for(row, schedule)
        if covers:
            return "Coworkers can cover this shift. Approve the message to ask them first."
        return ""
    if row["status"] == STATUS_APPROVED:
        replies = swap.replies_for(callout_id(row), replies_path)
        if any(r["answer"] == swap.WAITING for r in replies):
            return "Some coworkers haven't answered yet. Wait for everyone before saying no one can cover."
        if swap.pending_yes(callout_id(row), replies_path):
            return "Someone said YES. Approve or deny the swap first."
        return ""
    if row["status"] == STATUS_YES:
        return "Someone said YES. Approve or deny the swap first."
    return f"This call-out is already closed ({row['status']})."


def gm_view(path=CALLOUTS_FILE, schedule=None, replies_path=None):
    """Every call-out, newest first. Reads only: nothing is changed by looking."""
    import swap  # here, not at the top: swap.py imports this file
    replies_path = replies_path or swap.REPLIES_FILE
    schedule = load_schedule() if schedule is None else schedule
    view = []
    for row in read_callouts(path):
        item = dict(row)
        item["id"] = callout_id(row)
        item["covers"] = []
        item["problem"] = ""
        if row["status"] == STATUS_NEW:
            shift, covers, problem = _covers_for(row, schedule)
            item["covers"] = covers
            item["problem"] = problem
            item["draft"] = draft_message(shift, covers) if shift else ""
            if shift and not covers:
                item["problem"] = ("No coworker passes every rule for this shift (free at that "
                                   "time, trained, available, under max hours). Let them know "
                                   "below, or find cover yourself.")
        else:
            # Already decided: show who was suggested at the time, from the saved row.
            item["covers"] = [{"name": n, "reasons": []} for n in row["covers"].split(";") if n]
        item["replies"] = [{k: r[k] for k in ("code", "coworker", "answer", "gm_decision")}
                           for r in swap.replies_for(item["id"], replies_path)]
        pending = swap.pending_yes(item["id"], replies_path) if row["status"] == STATUS_YES else None
        item["pending_yes"] = ({"coworker": pending["coworker"], "summary": _yes_summary(row, pending)}
                               if pending else None)
        open_for_no_cover = row["status"] in (STATUS_NEW, STATUS_APPROVED)
        item["no_cover_draft"] = (draft_no_cover(row) if open_for_no_cover
                                  and not _no_cover_reason(row, schedule, replies_path) else "")
        view.append(item)
    view.sort(key=lambda r: r["submitted_at"], reverse=True)
    return view


# ---------- The GM's decision ----------

def decide(cid, action, draft=None, path=CALLOUTS_FILE, schedule=None, replies_path=None):
    """Record the GM's decision on one call-out. Returns the updated row.

    action "approve": needs a non-empty draft and at least one cover (worked out again
    here from the schedule, not taken from the page). Status becomes "message_approved".
    action "dismiss": status becomes "dismissed".
    Raises GMError if the call-out doesn't exist or was already decided.
    Approving also makes one private reply link per cover (swap.create_links).
    """
    import swap  # here, not at the top: swap.py imports this file
    replies_path = replies_path or swap.REPLIES_FILE
    if action not in ("approve", "dismiss"):
        raise GMError(f"Unknown action: {action!r}")
    schedule = load_schedule() if schedule is None else schedule
    with _lock:
        rows = read_callouts(path)
        row = next((r for r in rows if callout_id(r) == cid), None)
        if row is None:
            raise GMError("That call-out wasn't found. Reload the page.", status=404)
        if row["status"] != STATUS_NEW:
            raise GMError(f"This call-out was already decided ({row['status']}).", status=409)

        if action == "approve":
            text = str(draft or "").strip()  # kept exactly as the GM wrote it
            if not text:
                raise GMError("The message is empty. Write something before approving.")
            if len(text) > MAX_DRAFT_LENGTH:
                raise GMError(f"The message is too long (max {MAX_DRAFT_LENGTH} characters).")
            _, covers, problem = _covers_for(row, schedule)
            if not covers:
                raise GMError(problem or "No coworker qualifies for this shift, so there's no one to message.",
                              status=409)
            row["status"] = STATUS_APPROVED
            row["covers"] = ";".join(c["name"] for c in covers)
            row["draft"] = text
        else:
            row["status"] = STATUS_DISMISSED

        row["decided_at"] = datetime.now().isoformat(timespec="seconds")
        write_callouts(rows, path)
        if action == "approve":
            swap.create_links(cid, [c["name"] for c in covers], replies_path)
        return row


# ---------- Telling the worker nobody can cover ----------

def send_no_cover(cid, text, path=CALLOUTS_FILE, schedule=None, replies_path=None):
    """The GM tells the worker no one can cover. Saves the GM's exact text, which then shows
    on the worker's status link. Nothing is texted and the schedule is not touched."""
    import swap
    replies_path = replies_path or swap.REPLIES_FILE
    schedule = load_schedule() if schedule is None else schedule
    with _lock:
        rows = read_callouts(path)
        row = next((r for r in rows if callout_id(r) == cid), None)
        if row is None:
            raise GMError("That call-out wasn't found. Reload the page.", status=404)
        reason = _no_cover_reason(row, schedule, replies_path)
        if reason:
            raise GMError(reason, status=409)
        text = str(text or "").strip()
        if not text:
            raise GMError("The message is empty. Write something before sending.")
        if len(text) > MAX_DRAFT_LENGTH:
            raise GMError(f"The message is too long (max {MAX_DRAFT_LENGTH} characters).")
        row["status"] = STATUS_NO_COVER
        row["worker_note"] = text
        row["note_sent_at"] = datetime.now().isoformat(timespec="seconds")
        write_callouts(rows, path)
        return row


# ---------- The worker's status link ----------

def worker_view(code, path=CALLOUTS_FILE):
    """What the worker's status page shows. Reads only.

    On purpose, this never includes who was asked to cover, the message sent to them, or
    their answers. Only a count, and the cover's name once the GM has approved the swap.
    """
    row = next((r for r in read_callouts(path) if code and r["status_code"] == code), None)
    if row is None:
        raise GMError("This link isn't valid. Ask your General Manager for a new one.", status=404)
    asked = len([n for n in row["covers"].split(";") if n])
    return {
        "worker": row["worker"],
        "shift": {k: row[k] for k in ("date", "day", "start", "end", "position")},
        "message": row["message"],  # the worker's own words
        "status": row["status"],
        "submitted_at": row["submitted_at"],
        "asked": asked if row["status"] in (STATUS_APPROVED, STATUS_YES, STATUS_COVERED) else 0,
        "covered_by": row["covered_by"] if row["status"] == STATUS_COVERED else "",
        "gm_note": row["worker_note"] if row["status"] == STATUS_NO_COVER else "",
        "updated_at": row["note_sent_at"] or row["swap_decided_at"] or row["decided_at"] or row["submitted_at"],
    }
