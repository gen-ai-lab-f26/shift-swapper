"""Turn a worker's own call-out message into the exact shift(s) it could mean.

Example: Ava writes "so sorry, can't do sat 2-6" -> her Sat 2026-12-12 14:00-18:00 shift.

Plain rules, no AI and no installs (works on Python 3.9+). It never decides on
its own: the page always shows the worker what it found and they confirm it.

Main function:
  understand(worker, message, schedule=None, today=None) -> dict with
    status:     "one_match"  exactly one of their shifts fits the message
                "several"    more than one fits, the worker must pick
                "no_match"   the message has clues, but none of their shifts fit
                "no_clues"   no day, date or time found in the message
    understood: plain-English summary of the clues it found, e.g. "Saturday, 2 PM to 6 PM"
    matches:    the shifts that fit (schedule rows)
    close:      for "no_match", their shifts on the day or date mentioned (if any)
    shifts:     all of this worker's shifts, for picking from a list instead
"""

import re
from datetime import date as Date, datetime, time as Time, timedelta

from swap_engine import _same_name, _to_minutes, load_schedule

DAY_WORDS = [
    ("Mon", r"mon|monday|mondays"),
    ("Tue", r"tue|tues|tuesday|tuesdays"),
    ("Wed", r"wed|weds|wednesday|wednesdays"),
    ("Thu", r"thu|thur|thurs|thursday|thursdays"),
    ("Fri", r"fri|friday|fridays"),
    ("Sat", r"sat|saturday|saturdays"),
    ("Sun", r"sun|sunday|sundays"),
]
DAY_NAMES = {"Mon": "Monday", "Tue": "Tuesday", "Wed": "Wednesday", "Thu": "Thursday",
             "Fri": "Friday", "Sat": "Saturday", "Sun": "Sunday"}
MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}

# A clock time: "2", "2pm", "2 pm", "2:30", "14:00", "2p"
TIME = r"(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.|a|p)?"
RANGE_RE = re.compile(r"\b" + TIME + r"\s*(?:-|–|—|to|till|til|until)\s*" + TIME + r"\b")
SINGLE_RE = re.compile(r"\b(?:at|from|my)\s+" + TIME + r"\b|\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b")

# "Which one, counting from now": "my next shift" is 1, "the one after that" is 2.
# Checked in this order, so "not the next one but the one after that" counts as 2.
NTH_WORDS = [
    (3, r"\b(third|3rd)\s+(upcoming\s+)?(shift|one)\b"),
    (2, r"\b(one|shift)\s+after\s+(that|next|the\s+next(\s+one)?|my\s+next(\s+one)?)\b"
        r"|\b(shift|one)\s+after\s+next\b"
        r"|\b(second|2nd)\s+(upcoming\s+)?(shift|one)\b"
        r"|\bnot\s+(my\s+|the\s+)?next\s+(one|shift)\b"),
    (1, r"\b(my|the)\s+next\s+([a-z]+\s+)?(shift|one)\b|\bnext\s+shift\b"
        r"|\b(my|the)\s+upcoming\s+([a-z]+\s+)?(shift|one)\b"),
]


def _possible_minutes(hour, minute, ampm):
    """All the clock times a written time could mean, in minutes after midnight.
    '2' could be 2 AM or 2 PM, so both are kept; '2pm' or '14:00' is just one."""
    hour, minute = int(hour), int(minute or 0)
    if hour > 23 or minute > 59:
        return set()
    if ampm:
        if hour > 12:
            return set()
        hour = hour % 12 + (12 if ampm.startswith("p") else 0)
        return {hour * 60 + minute}
    if hour == 0 or hour > 12:
        return {hour * 60 + minute}
    return {(hour % 12) * 60 + minute, (hour % 12 + 12) * 60 + minute}


def _fmt_time(minutes_set):
    """{840} -> '2 PM'; {120, 840} -> '2'."""
    m = min(minutes_set)
    h, mm = divmod(m, 60)
    text = str(h % 12 or 12) + (":%02d" % mm if mm else "")
    return text + (" PM" if h >= 12 else " AM") if len(minutes_set) == 1 else text


def find_clues(message, today=None):
    """Pull the day, date and time clues out of a message."""
    today = today or Date.today()
    text = " " + message.lower().replace("’", "'") + " "
    clues = {"days": set(), "dates": set(), "start": None, "end": None, "part": None, "nth": None}

    # Dates first, then blank them out so "12/12" isn't read as a time.
    def take_date(month, day):
        try:
            clues["dates"].add(Date(today.year, month, day).isoformat())
        except ValueError:
            pass

    for m in re.finditer(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b", text):
        take_date(MONTHS[m.group(1)], int(m.group(2)))
    text = re.sub(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2}(?:st|nd|rd|th)?\b", " ", text)
    for m in re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/\d{2,4})?\b", text):
        take_date(int(m.group(1)), int(m.group(2)))
    text = re.sub(r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b", " ", text)
    for m in re.finditer(r"\bthe\s+(\d{1,2})(?:st|nd|rd|th)\b", text):
        take_date(today.month, int(m.group(1)))
    text = re.sub(r"\bthe\s+\d{1,2}(?:st|nd|rd|th)\b", " ", text)

    if re.search(r"\btoday\b|\btonight\b|\bthis (morning|afternoon|evening)\b", text):
        clues["dates"].add(today.isoformat())
    if re.search(r"\btomorrow\b|\btmrw\b|\btmr\b|\btomorow\b", text):
        clues["dates"].add((today + timedelta(days=1)).isoformat())

    for day, pattern in DAY_WORDS:
        if re.search(r"\b(?:" + pattern + r")\b", text):
            clues["days"].add(day)

    m = RANGE_RE.search(text)
    if m:
        h1, m1, ap1, h2, m2, ap2 = m.groups()
        ap1, ap2 = (ap1 or "")[:1], (ap2 or "")[:1]
        clues["start"] = _possible_minutes(h1, m1, ap1) or None
        clues["end"] = _possible_minutes(h2, m2, ap2) or None
    else:
        m = SINGLE_RE.search(text)
        if m:
            g = m.groups()
            hour, minute, ampm = (g[0], g[1], g[2]) if g[0] else (g[3], g[4], g[5])
            clues["start"] = _possible_minutes(hour, minute, (ampm or "")[:1]) or None

    for n, pattern in NTH_WORDS:
        if re.search(pattern, text):
            clues["nth"] = n
            break

    if re.search(r"\bmorning\b|\bopen(ing)?\b", text):
        clues["part"] = "morning"
    elif re.search(r"\bafternoon\b|\bevening\b|\bnight\b|\btonight\b|\bclos(e|ing)\b", text):
        clues["part"] = "later"
    return clues


def _fits(shift, clues):
    if clues["days"] and shift["day"] not in clues["days"]:
        return False
    if clues["dates"] and shift["date"] not in clues["dates"]:
        return False
    if clues["start"] and _to_minutes(shift["start"]) not in clues["start"]:
        return False
    if clues["end"] and _to_minutes(shift["end"]) not in clues["end"]:
        return False
    if clues["part"] == "morning" and _to_minutes(shift["start"]) >= 12 * 60:
        return False
    if clues["part"] == "later" and _to_minutes(shift["start"]) < 11 * 60:
        return False
    return True


def _start_time(shift):
    return datetime.combine(Date.fromisoformat(shift["date"]), Time.fromisoformat(shift["start"]))


def pick_nth(mine, clues, now):
    """For "my next shift" / "the one after that": the shift it points to, counting only
    shifts that haven't started yet (a shift happening right now isn't "upcoming").
    [] when there's no such clue or not enough shifts are left."""
    if not clues.get("nth"):
        return []
    upcoming = sorted((s for s in mine if _start_time(s) > now and _fits(s, clues)), key=_start_time)
    return [upcoming[clues["nth"] - 1]] if len(upcoming) >= clues["nth"] else []


def resolve_now(today=None, now=None):
    """The moment "next" counts from. With only a date (as the checks pass), the whole day counts."""
    if now is not None:
        return now
    if today is not None:
        return datetime.combine(today, Time(0, 0))
    return datetime.now()


NTH_TEXT = {1: "your next shift", 2: "the shift after your next one", 3: "your third shift from now"}


def describe_clues(clues):
    parts = []
    if clues.get("nth"):
        parts.append(NTH_TEXT[clues["nth"]])
    for iso in sorted(clues["dates"]):
        d = Date.fromisoformat(iso)
        parts.append(d.strftime("%A, %b ") + str(d.day))
    parts += [DAY_NAMES[d] for d, _ in DAY_WORDS if d in clues["days"]]
    if clues["start"] and clues["end"]:
        parts.append(_fmt_time(clues["start"]) + " to " + _fmt_time(clues["end"]))
    elif clues["start"]:
        parts.append("starting at " + _fmt_time(clues["start"]))
    if clues["part"]:
        parts.append("a morning shift" if clues["part"] == "morning" else "an afternoon or evening shift")
    return ", ".join(parts)


def understand(worker, message, schedule=None, today=None, now=None):
    schedule = load_schedule() if schedule is None else schedule
    now = resolve_now(today, now)
    today = today or now.date()
    mine = sorted((s for s in schedule if _same_name(s["worker"], worker)),
                  key=lambda s: (s["date"], s["start"]))
    clues = find_clues(message, today)
    has_clues = bool(clues["days"] or clues["dates"] or clues["start"] or clues["end"] or clues["part"]
                     or clues["nth"])
    if clues["nth"]:
        matches = pick_nth(mine, clues, now)
    else:
        matches = [s for s in mine if _fits(s, clues)] if has_clues else []
    if not has_clues:
        status = "no_clues"
    elif len(matches) == 1:
        status = "one_match"
    elif matches:
        status = "several"
    else:
        status = "no_match"
    close = []
    if status == "no_match" and (clues["days"] or clues["dates"]):
        day_only = dict(clues, start=None, end=None, part=None)
        close = [s for s in mine if _fits(s, day_only)]
    return {"status": status, "understood": describe_clues(clues), "matches": matches,
            "close": close, "shifts": mine}


if __name__ == "__main__":
    for who, msg in [
        ("Ava (synthetic)", "so sorry, can't do sat 2-6"),
        ("Jade (synthetic)", "I am sick, can't work my 2-8pm shift on Tuesday"),
        ("Ava (synthetic)", "I'm sick and can't come in"),
        ("Ava (synthetic)", "can't make my 7am shift"),
    ]:
        r = understand(who, msg)
        print(f"{who}: {msg!r}\n  -> {r['status']} | understood: {r['understood'] or '-'} | "
              f"matches: {[(s['day'], s['start'], s['end']) for s in r['matches']]}\n")
