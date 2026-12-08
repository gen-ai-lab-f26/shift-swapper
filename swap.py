"""Coworker replies and the GM's swap approval: the last steps of CoverMe.

Used by gm.py, app.py and check_swap.py. Python standard library only.

The flow:
  1. The GM approves the drafted message (gm.decide). create_links() then gives each
     suggested cover their own private link, with a long random code nobody can guess.
  2. A coworker opens their link and taps YES or Can't (answer()). Buttons only: there is
     no free text, so nothing a coworker writes can steer what happens next.
  3. The first YES goes to the GM as a one-line summary (pending_yes()). Later YESes wait
     behind it as backups.
  4. approve_swap() checks AGAIN that the shift is still the original worker's and that the
     coworker still passes every rule, and only then changes that one row of schedule.csv.
     deny_swap() leaves the schedule alone and moves the next YES up, if there is one.

This is the ONLY file that ever writes to data/schedule.csv, and only from approve_swap(),
which only the GM's Approve button calls.
"""

import csv
import io
import os
import secrets
from datetime import datetime

import gm
from swap_engine import (
    DATA_DIR, SCHEDULE_FILE, STAFF_FILE, ShiftNotFoundError, _same_name, evaluate_candidate,
    find_shift, load_schedule, load_staff,
)

REPLIES_FILE = DATA_DIR / "replies.csv"
REPLY_FIELDS = ["code", "callout_id", "coworker", "answer", "created_at", "replied_at", "gm_decision"]
WAITING, YES, NO = "waiting", "yes", "no"
SHIFT_FIELDS = ("date", "day", "start", "end", "worker", "position")


class SwapError(gm.GMError):
    """A reply or swap action that can't be done. Same shape as GMError (message + HTTP status)."""


def _now():
    # Microseconds, so two replies in the same second still come out in the right order.
    return datetime.now().isoformat(timespec="microseconds")


# ---------- Reading and writing replies.csv ----------

def read_replies(path=REPLIES_FILE):
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return [{k: (row.get(k) or "") for k in REPLY_FIELDS} for row in csv.DictReader(f)]


def write_replies(rows, path=REPLIES_FILE):
    tmp = path.with_suffix(".csv.tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=REPLY_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in REPLY_FIELDS})
    os.replace(tmp, path)


def replies_for(cid, path=REPLIES_FILE):
    return [r for r in read_replies(path) if r["callout_id"] == cid]


def pending_yes(cid, path=REPLIES_FILE):
    """The YES the GM should decide on now: the earliest one the GM hasn't decided yet."""
    yeses = [r for r in replies_for(cid, path) if r["answer"] == YES and not r["gm_decision"]]
    return min(yeses, key=lambda r: r["replied_at"]) if yeses else None


# ---------- Step 1: one private link per cover ----------

def create_links(cid, cover_names, path=REPLIES_FILE):
    """One reply row (with a new random code) per suggested cover. Called by gm.decide()."""
    with gm._lock:
        rows = read_replies(path)
        if any(r["callout_id"] == cid for r in rows):
            raise SwapError("Links for this call-out already exist.", status=409)
        new = [{"code": secrets.token_urlsafe(16), "callout_id": cid, "coworker": name,
                "answer": WAITING, "created_at": _now(), "replied_at": "", "gm_decision": ""}
               for name in cover_names]
        write_replies(rows + new, path)
        return new


# ---------- Step 2: the coworker answers ----------

def _find_callout(cid, callouts):
    row = next((c for c in callouts if gm.callout_id(c) == cid), None)
    if row is None:
        raise SwapError("That call-out wasn't found.", status=404)
    return row


def _closed_reason(callout):
    if callout["status"] == gm.STATUS_COVERED:
        return "This shift is already covered. Thanks anyway!"
    if callout["status"] in (gm.STATUS_DISMISSED, gm.STATUS_NO_COVER):
        return "Your General Manager closed this request, so there's nothing to answer."
    return ""


def _gm_closed_reason(callout):
    if callout["status"] == gm.STATUS_COVERED:
        return f"Already done: {callout['covered_by']} is covering this shift."
    if callout["status"] == gm.STATUS_DISMISSED:
        return "This call-out was dismissed."
    if callout["status"] == gm.STATUS_NO_COVER:
        return "You already told the worker no one can cover this shift."
    return ""


def reply_view(code, path=REPLIES_FILE, callouts_path=None):
    """What the coworker's page shows for one link. Reads only."""
    callouts_path = callouts_path or gm.CALLOUTS_FILE
    reply = next((r for r in read_replies(path) if r["code"] == code), None) if code else None
    if reply is None:
        raise SwapError("This link isn't valid. Ask your General Manager for a new one.", status=404)
    callout = _find_callout(reply["callout_id"], gm.read_callouts(callouts_path))
    return {
        "coworker": reply["coworker"],
        "answer": reply["answer"],
        "gm_decision": reply["gm_decision"],
        "closed": _closed_reason(callout),
        "covered_by_you": callout["status"] == gm.STATUS_COVERED and callout["covered_by"] == reply["coworker"],
        "shift": {k: callout[k] for k in ("date", "day", "start", "end", "position")},
        "for_worker": callout["worker"],
        "message": callout["draft"],  # the text the GM approved
    }


def answer(code, said_yes, path=REPLIES_FILE, callouts_path=None):
    """Record a coworker's YES or Can't. Each link can answer once. Returns the reply row."""
    callouts_path = callouts_path or gm.CALLOUTS_FILE
    with gm._lock:
        rows = read_replies(path)
        reply = next((r for r in rows if r["code"] == code), None) if code else None
        if reply is None:
            raise SwapError("This link isn't valid. Ask your General Manager for a new one.", status=404)
        callouts = gm.read_callouts(callouts_path)
        callout = _find_callout(reply["callout_id"], callouts)
        closed = _closed_reason(callout)
        if closed:
            raise SwapError(closed, status=409)
        if callout["status"] not in (gm.STATUS_APPROVED, gm.STATUS_YES):
            raise SwapError("This request isn't open for replies yet.", status=409)
        if reply["answer"] != WAITING:
            raise SwapError(f"You already answered ({reply['answer'].upper()}).", status=409)

        reply["answer"] = YES if said_yes else NO
        reply["replied_at"] = _now()
        write_replies(rows, path)
        if said_yes and callout["status"] == gm.STATUS_APPROVED:
            callout["status"] = gm.STATUS_YES
            gm.write_callouts(callouts, callouts_path)
        return reply


# ---------- Step 3: the GM approves or denies the swap ----------

def _replace_worker(schedule_path, shift, new_worker):
    """Change the worker on exactly one row of schedule.csv. Every other byte stays the same,
    including the '# SYNTHETIC DATA' comment line. Written to a temp file, then swapped in."""
    with open(schedule_path, newline="", encoding="utf-8") as f:
        lines = f.read().splitlines(keepends=True)
    header, matches = None, []
    for i, line in enumerate(lines):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        fields = next(csv.reader([line]))
        if header is None:
            header = [h.strip() for h in fields]
            continue
        row = dict(zip(header, (x.strip() for x in fields)))
        if all(_same_name(row.get(k, ""), shift[k]) if k == "worker" else row.get(k) == shift[k]
               for k in SHIFT_FIELDS):
            matches.append((i, fields))
    if len(matches) != 1:
        raise SwapError("Couldn't find that one shift on the schedule, so nothing was changed.", status=409)
    i, fields = matches[0]
    fields[header.index("worker")] = new_worker
    ending = lines[i][len(lines[i].rstrip("\r\n")):]
    buf = io.StringIO()
    csv.writer(buf, lineterminator="").writerow(fields)
    lines[i] = buf.getvalue() + ending
    tmp = schedule_path.with_suffix(".csv.tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        f.write("".join(lines))
    os.replace(tmp, schedule_path)


def approve_swap(cid, path=REPLIES_FILE, callouts_path=None, schedule_path=SCHEDULE_FILE,
                 staff_path=STAFF_FILE):
    """The GM approves the first YES. Re-checks every rule, then changes ONE schedule row."""
    callouts_path = callouts_path or gm.CALLOUTS_FILE
    with gm._lock:
        callouts = gm.read_callouts(callouts_path)
        callout = _find_callout(cid, callouts)
        if callout["status"] != gm.STATUS_YES:
            raise SwapError(_gm_closed_reason(callout) or "There's no YES to approve yet.", status=409)
        rows = read_replies(path)
        pending = pending_yes(cid, path)
        reply = next(r for r in rows if r["code"] == pending["code"])
        name = reply["coworker"]

        # Check again now: the schedule may have changed since the coworker said YES.
        schedule = load_schedule(schedule_path)
        try:
            shift = find_shift(callout["worker"], callout["date"], callout["start"], callout["end"], schedule)
        except ShiftNotFoundError:
            raise SwapError(f"This shift isn't {callout['worker']}'s on the schedule any more, "
                            "so nothing was changed.", status=409)
        person = next((p for p in load_staff(staff_path) if _same_name(p["name"], name)), None)
        if person is None:
            raise SwapError(f"{name} isn't on the staff list any more, so nothing was changed.", status=409)
        _, failed = evaluate_candidate(person, shift, schedule)
        if failed:
            raise SwapError(f"{name} can't take this shift any more: {'; '.join(failed)}. "
                            "Nothing was changed. Deny to move to the next YES.", status=409)

        _replace_worker(schedule_path, shift, person["name"])
        reply["gm_decision"] = "approved"
        write_replies(rows, path)
        callout["status"] = gm.STATUS_COVERED
        callout["covered_by"] = person["name"]
        callout["swap_decided_at"] = datetime.now().isoformat(timespec="seconds")
        gm.write_callouts(callouts, callouts_path)
        return callout


def deny_swap(cid, path=REPLIES_FILE, callouts_path=None):
    """The GM denies the first YES. The schedule isn't touched. The next YES (if any) moves up."""
    callouts_path = callouts_path or gm.CALLOUTS_FILE
    with gm._lock:
        callouts = gm.read_callouts(callouts_path)
        callout = _find_callout(cid, callouts)
        if callout["status"] != gm.STATUS_YES:
            raise SwapError(_gm_closed_reason(callout) or "There's no YES to deny.", status=409)
        rows = read_replies(path)
        pending = pending_yes(cid, path)
        next(r for r in rows if r["code"] == pending["code"])["gm_decision"] = "denied"
        write_replies(rows, path)
        if pending_yes(cid, path) is None:
            callout["status"] = gm.STATUS_APPROVED  # back to waiting for replies
        callout["swap_decided_at"] = datetime.now().isoformat(timespec="seconds")
        gm.write_callouts(callouts, callouts_path)
        return callout
