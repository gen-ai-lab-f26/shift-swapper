"""Backup options for when nobody passes every rule: the team chat and asking people on shift.

Used by gm.py, app.py and check_backup.py. Python standard library only (Python 3.9+).

When the swap engine finds no one, or everyone asked said Can't, the GM has two more options:
  1. Ask the whole team: a "help" post in the all-staff team chat (/team page).
  2. Ask someone already working that day to stay late or come in early: an "ask" post in
     the same chat, addressed to that person (on_shift_options() suggests who and when).
Staff answer by tapping "I can help" (a "volunteer" row) or by writing a normal message.
The GM then picks a volunteer with give_shift().

What this file does on purpose:
  - Posts only appear inside this app. Nothing is texted to anyone.
  - The worker's reason for calling out is private and is never put in a post.
  - give_shift() still REFUSES anyone already working at an overlapping time, or the person
    who called out. The softer rules (trained, availability, max hours) can be skipped,
    because the GM decides with the warnings shown (backup_warnings()). Going over max hours
    needs an extra confirm step from the GM (confirm_over_hours).
  - give_shift() only changes the one call-out row of data/schedule.csv, through
    swap._replace_worker(), and only for someone who tapped "I can help".
"""

import csv
import os
import secrets
from datetime import date as Date, datetime

import gm
from swap_engine import (
    DATA_DIR, SCHEDULE_FILE, STAFF_FILE, ShiftNotFoundError, _overlaps, _same_name, _to_minutes,
    evaluate_candidate, find_shift, load_schedule, load_staff,
)

CHAT_FILE = DATA_DIR / "team_chat.csv"
CHAT_FIELDS = ["id", "posted_at", "author", "to", "kind", "text", "callout_id", "reply_to"]
GM_AUTHOR = "GM"
HELP, ASK, MESSAGE, VOLUNTEER = "help", "ask", "message", "volunteer"
MAX_TEXT_LENGTH = 500
OPEN_FOR_BACKUP = (gm.STATUS_NEW, gm.STATUS_APPROVED, gm.STATUS_NO_COVER)


class ChatError(gm.GMError):
    """A team-chat or backup action that can't be done. Same shape as GMError."""


def _now():
    return datetime.now().isoformat(timespec="microseconds")


# ---------- Reading and writing team_chat.csv ----------

def read_chat(path=CHAT_FILE):
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return [{k: (row.get(k) or "") for k in CHAT_FIELDS} for row in csv.DictReader(f)]


def _write_chat(rows, path):
    tmp = path.with_suffix(".csv.tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CHAT_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in CHAT_FIELDS})
    os.replace(tmp, path)


def _add(row, path):
    row = dict(row, id=secrets.token_urlsafe(8), posted_at=_now())
    with gm._lock:
        _write_chat(read_chat(path) + [row], path)
    return row


def _clean(text):
    text = " ".join(str(text or "").split())
    if not text:
        raise ChatError("The message is empty. Write something first.")
    if len(text) > MAX_TEXT_LENGTH:
        raise ChatError(f"The message is too long (max {MAX_TEXT_LENGTH} characters).")
    return text


def _staff_name(name, staff_path=STAFF_FILE):
    person = next((p for p in load_staff(staff_path) if _same_name(p["name"], str(name or ""))), None)
    if person is None:
        raise ChatError("Pick your name first.", status=400)
    return person["name"]


# ---------- When are backup options allowed? ----------

def backup_closed_reason(row, schedule, replies_path):
    """'' when the GM may use the backup options for this call-out, otherwise why not.

    Open when nobody who passes every rule is left: the same test as the "no cover" message
    (gm._no_cover_reason), or after the GM already told the worker no one could cover.
    """
    if row["status"] == gm.STATUS_NO_COVER:
        return ""
    if row["status"] in (gm.STATUS_NEW, gm.STATUS_APPROVED):
        return gm._no_cover_reason(row, schedule, replies_path)
    return gm._no_cover_reason(row, schedule, replies_path) or "This call-out is closed."


# ---------- Who is on shift that day? ----------

def _when(shift):
    day = Date.fromisoformat(shift["date"])
    return f"{day:%a %b} {day.day}"


def _span(start, end):
    return f"{gm._time12(start)} to {gm._time12(end)}"


def backup_warnings(person, shift, schedule):
    """(blocked, warnings). blocked is a sentence if this person can't take the shift at all
    (they called out, or they're already working then). warnings are the softer rules they
    don't meet, which the GM may choose to skip."""
    passed, failed = evaluate_candidate(person, shift, schedule)
    if _same_name(person["name"], shift["worker"]):
        return "is the person who called out", []
    hard = [f for f in failed if f.startswith("already working")]
    if hard:
        return hard[0], []
    return "", failed


def over_hours(warnings):
    """The warning that says this person would go over their max weekly hours, or ''."""
    return next((w for w in warnings if "over max" in w), "")


def on_shift_options(shift, staff=None, schedule=None):
    """People already working that day whose own shift doesn't overlap the call-out, each
    with a suggested ask: stay late (their shift ends before it) or come in early (theirs
    starts after it). Trained people and people with fewer warnings come first."""
    staff = load_staff() if staff is None else staff
    schedule = load_schedule() if schedule is None else schedule
    options = []
    for own in schedule:
        if own["date"] != shift["date"] or _same_name(own["worker"], shift["worker"]) or _overlaps(own, shift):
            continue
        person = next((p for p in staff if _same_name(p["name"], own["worker"])), None)
        if person is None:
            continue
        blocked, warnings = backup_warnings(person, shift, schedule)
        if blocked:
            continue  # e.g. they have a second shift that day that overlaps
        first = gm._first_name(person["name"])
        if _to_minutes(own["end"]) <= _to_minutes(shift["start"]):
            kind = "stay late"
            if own["end"] == shift["start"]:
                ask = (f"{first}, could you stay until {gm._time12(shift['end'])} instead of "
                       f"{gm._time12(own['end'])} on {_when(shift)}?")
            else:
                ask = (f"{first}, after your shift on {_when(shift)}, could you also cover "
                       f"{_span(shift['start'], shift['end'])}?")
        else:
            kind = "come in early"
            if own["start"] == shift["end"]:
                ask = (f"{first}, could you come in at {gm._time12(shift['start'])} instead of "
                       f"{gm._time12(own['start'])} on {_when(shift)}?")
            else:
                ask = (f"{first}, before your shift on {_when(shift)}, could you also cover "
                       f"{_span(shift['start'], shift['end'])}?")
        ask += f" It's a {shift['position']} shift. Tap \"I can help\" if you can. I'll confirm before the schedule changes."
        options.append({
            "name": person["name"], "kind": kind,
            "own_shift": {k: own[k] for k in ("start", "end", "position")},
            "warnings": warnings, "draft": ask,
            "trained": shift["position"].lower() in person["positions"],
        })
    options.sort(key=lambda o: (not o["trained"], len(o["warnings"]), o["name"].casefold()))
    return options


def draft_help(row):
    """The all-staff post. No worker name and no reason: those stay between them and the GM."""
    return (f"Can anyone cover a {row['position']} shift on {_when(row)}, "
            f"{_span(row['start'], row['end'])}? Tap \"I can help\" if you can. "
            "I'll confirm before the schedule changes. Thanks, team!")


# ---------- Posting ----------

def _find(cid, path):
    row = next((r for r in gm.read_callouts(path) if gm.callout_id(r) == cid), None)
    if row is None:
        raise ChatError("That call-out wasn't found. Reload the page.", status=404)
    return row


def gm_post(cid, text, to="", path=None, chat_path=CHAT_FILE, schedule=None, replies_path=None,
            staff_path=STAFF_FILE):
    """The GM asks for help in the team chat: to everyone, or to one person (stay late / come early).
    Allowed only while the backup options are open for this call-out."""
    import swap
    path = path or gm.CALLOUTS_FILE
    replies_path = replies_path or swap.REPLIES_FILE
    schedule = load_schedule() if schedule is None else schedule
    with gm._lock:
        row = _find(cid, path)
        reason = backup_closed_reason(row, schedule, replies_path)
        if reason:
            raise ChatError(reason, status=409)
        text = _clean(text)
        to = _staff_name(to, staff_path) if to else ""
        if to and _same_name(to, row["worker"]):
            raise ChatError("That's the person who called out.", status=409)
        return _add({"author": GM_AUTHOR, "to": to, "kind": ASK if to else HELP,
                     "text": text, "callout_id": cid}, chat_path)


def staff_message(author, text, chat_path=CHAT_FILE, staff_path=STAFF_FILE):
    """A staff member writes a normal message in the team chat."""
    return _add({"author": _staff_name(author, staff_path), "kind": MESSAGE, "text": _clean(text)}, chat_path)


def volunteer(author, post_id, path=None, chat_path=CHAT_FILE, staff_path=STAFF_FILE):
    """A staff member taps "I can help" on one of the GM's help or ask posts."""
    path = path or gm.CALLOUTS_FILE
    with gm._lock:
        name = _staff_name(author, staff_path)
        chat = read_chat(chat_path)
        post = next((p for p in chat if p["id"] == post_id and p["kind"] in (HELP, ASK)), None)
        if post is None:
            raise ChatError("That post wasn't found. Reload the page.", status=404)
        row = _find(post["callout_id"], path)
        if row["status"] not in OPEN_FOR_BACKUP:
            raise ChatError("This shift is already sorted. Thanks anyway!", status=409)
        if _same_name(name, row["worker"]):
            raise ChatError("That's your own shift.", status=409)
        if any(c["kind"] == VOLUNTEER and c["callout_id"] == post["callout_id"] and _same_name(c["author"], name)
               for c in chat):
            raise ChatError("You already offered. Your General Manager will confirm.", status=409)
        return _add({"author": name, "kind": VOLUNTEER, "text": "I can help!",
                     "callout_id": post["callout_id"], "reply_to": post_id}, chat_path)


# ---------- What the pages show ----------

def team_view(chat_path=CHAT_FILE, callouts_path=None, staff_path=STAFF_FILE):
    """Everything on the team chat page, oldest first. Each GM post says if it's still open."""
    callouts_path = callouts_path or gm.CALLOUTS_FILE
    status = {gm.callout_id(r): r for r in gm.read_callouts(callouts_path)}
    chat = read_chat(chat_path)
    posts = []
    for p in chat:
        item = {k: p[k] for k in ("id", "posted_at", "author", "to", "kind", "text", "reply_to")}
        if p["kind"] in (HELP, ASK):
            row = status.get(p["callout_id"])
            item["open"] = bool(row and row["status"] in OPEN_FOR_BACKUP)
            item["covered_by"] = row["covered_by"] if row and row["status"] == gm.STATUS_COVERED else ""
            # Everyone who offered for this call-out, from any of its posts (one offer each).
            item["volunteers"] = [c["author"] for c in chat
                                  if c["kind"] == VOLUNTEER and c["callout_id"] == p["callout_id"]]
        posts.append(item)
    return {"staff": [p["name"] for p in load_staff(staff_path)], "posts": posts}


def team_view_for(viewer="", chat_path=CHAT_FILE, callouts_path=None, staff_path=STAFF_FILE):
    """The team chat as one staff member sees it. This is what the /team page shows.

    Who offered to help is private between that person and the GM: everyone else sees the GM's
    post and the chat, but no "X offered" lines and no list of names. The viewer sees only
    their own offer ("you_offered"). team_view() above still has everything, for the GM side.
    """
    full = team_view(chat_path, callouts_path, staff_path)
    me = ""
    if viewer:
        me = next((n for n in full["staff"] if _same_name(n, str(viewer))), "")
    posts = []
    for p in full["posts"]:
        if p["kind"] == VOLUNTEER:
            if me and _same_name(p["author"], me):
                posts.append(dict({k: p[k] for k in ("id", "posted_at", "author", "kind", "reply_to")},
                                  to="", text="You offered to help. Only the General Manager can see this."))
            continue
        item = dict(p)
        if p["kind"] in (HELP, ASK):
            item["you_offered"] = bool(me) and any(_same_name(v, me) for v in p["volunteers"])
            del item["volunteers"]
        posts.append(item)
    return {"staff": full["staff"], "posts": posts}


def backup_view(row, schedule, replies_path, chat_path=CHAT_FILE, staff=None):
    """The backup panel on the GM card, or None when it shouldn't show."""
    if backup_closed_reason(row, schedule, replies_path):
        return None
    try:
        shift = find_shift(row["worker"], row["date"], row["start"], row["end"], schedule)
    except ShiftNotFoundError:
        return None
    staff = load_staff() if staff is None else staff
    cid = gm.callout_id(row)
    chat = [c for c in read_chat(chat_path) if c["callout_id"] == cid]
    volunteers = []
    for c in chat:
        if c["kind"] != VOLUNTEER:
            continue
        person = next((p for p in staff if _same_name(p["name"], c["author"])), None)
        if person is None:
            continue
        blocked, warnings = backup_warnings(person, shift, schedule)
        volunteers.append({"name": person["name"], "at": c["posted_at"], "blocked": blocked, "warnings": warnings,
                           "over_hours": over_hours(warnings)})
    import swap
    said_no = [r["coworker"] for r in swap.replies_for(cid, replies_path) if r["answer"] == swap.NO]
    on_shift = on_shift_options(shift, staff, schedule)
    for o in on_shift:
        o["said_no"] = any(_same_name(o["name"], n) for n in said_no)
    return {
        "help_draft": draft_help(row),
        "on_shift": on_shift,
        "posts": [{k: c[k] for k in ("posted_at", "to", "kind", "text")} for c in chat if c["kind"] in (HELP, ASK)],
        "volunteers": volunteers,
    }


# ---------- The GM gives the shift to a volunteer ----------

def give_shift(cid, name, path=None, chat_path=CHAT_FILE, schedule_path=SCHEDULE_FILE,
               staff_path=STAFF_FILE, replies_path=None, confirm_over_hours=False):
    """Put a team-chat volunteer on the call-out shift. Re-checks everything first.

    Refuses: someone who didn't tap "I can help" for this call-out, the worker who called out,
    or anyone already working at an overlapping time. Skipped softer rules are saved in
    backup_note so the GM can see later what they agreed to.
    Someone who would go over their max weekly hours needs a second, deliberate yes from the
    GM (confirm_over_hours=True); without it nothing changes (status 409, over_hours)."""
    import swap
    path = path or gm.CALLOUTS_FILE
    replies_path = replies_path or swap.REPLIES_FILE
    with gm._lock:
        callouts = gm.read_callouts(path)
        row = next((r for r in callouts if gm.callout_id(r) == cid), None)
        if row is None:
            raise ChatError("That call-out wasn't found. Reload the page.", status=404)
        schedule = load_schedule(schedule_path)
        reason = backup_closed_reason(row, schedule, replies_path)
        if reason:
            raise ChatError(reason, status=409)
        if not any(c["kind"] == VOLUNTEER and c["callout_id"] == cid and _same_name(c["author"], str(name or ""))
                   for c in read_chat(chat_path)):
            raise ChatError(f"{name} hasn't offered to help with this shift.", status=409)
        try:
            shift = find_shift(row["worker"], row["date"], row["start"], row["end"], schedule)
        except ShiftNotFoundError:
            raise ChatError(f"This shift isn't {row['worker']}'s on the schedule any more, "
                            "so nothing was changed.", status=409)
        person = next((p for p in load_staff(staff_path) if _same_name(p["name"], name)), None)
        if person is None:
            raise ChatError(f"{name} isn't on the staff list any more, so nothing was changed.", status=409)
        blocked, warnings = backup_warnings(person, shift, schedule)
        if blocked:
            raise ChatError(f"{person['name']} can't take this shift: {blocked}. Nothing was changed.", status=409)
        over = over_hours(warnings)
        if over and not confirm_over_hours:
            raise ChatError(f"{gm._first_name(person['name'])} {over} hours this week. Confirm first if you "
                            "still want to give them the shift. Nothing was changed.", status=409)

        swap._replace_worker(schedule_path, shift, person["name"])
        row["status"] = gm.STATUS_COVERED
        row["covered_by"] = person["name"]
        row["swap_decided_at"] = datetime.now().isoformat(timespec="seconds")
        row["backup_note"] = ("From the team chat." + (" Rules skipped: " + "; ".join(warnings) + "."
                                                       if warnings else "")
                              + (" The General Manager confirmed going over the hour limit." if over else ""))
        gm.write_callouts(callouts, path)
        return row


def with_backup(view, schedule=None, replies_path=None, chat_path=CHAT_FILE):
    """Add a "backup" entry (or None) to each call-out from gm.gm_view(). Reads only."""
    import swap
    replies_path = replies_path or swap.REPLIES_FILE
    schedule = load_schedule() if schedule is None else schedule
    staff = load_staff()
    for item in view:
        item["backup"] = backup_view(item, schedule, replies_path, chat_path, staff)
    return view
