"""Shift-swap engine: the scheduling rules, written as plain code.

This file only READS data/staff.csv and data/schedule.csv. It never writes to
them. Changing the schedule is the GM's job, and that approval step comes later.

Main functions:
  find_shift(worker, date, start, end)  -> the exact shift, or ShiftNotFoundError
  find_covers(shift)                    -> up to 3 coworkers who could cover it, with reasons
  evaluate_all(shift)                   -> every coworker, with why they passed or failed

Run `python3 swap_engine.py` to see an example on the synthetic data.
"""

import csv
from datetime import date as Date, timedelta
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"
STAFF_FILE = DATA_DIR / "staff.csv"
SCHEDULE_FILE = DATA_DIR / "schedule.csv"
MAX_COVERS = 3


class ShiftNotFoundError(Exception):
    """Raised when no shift matches the request exactly. We never guess."""


# ---------- Reading the CSV files ----------

def _read_csv(path):
    """Read a CSV into a list of dicts, skipping comment lines that start with '#'."""
    with open(path, newline="", encoding="utf-8") as f:  # "r" = read-only
        lines = [line for line in f if not line.lstrip().startswith("#")]
    return list(csv.DictReader(lines))


def _to_minutes(hhmm):
    """'14:30' -> 870 (minutes after midnight). Makes times easy to compare."""
    hours, minutes = hhmm.strip().split(":")
    return int(hours) * 60 + int(minutes)

def _time12(hhmm):
    """'14:00' -> '2 PM', '07:30' -> '7:30 AM'."""
    h, m = (int(x) for x in hhmm.split(":"))
    return f"{h % 12 or 12}{f':{m:02d}' if m else ''} {'PM' if h >= 12 else 'AM'}"


def _span(start, end):
    """'14:00', '18:00' -> '2 PM to 6 PM'."""
    return f"{_time12(start)} to {_time12(end)}"


def _time12(hhmm):
    """'14:00' -> '2 PM', '07:30' -> '7:30 AM'."""
    h, m = (int(x) for x in hhmm.split(":"))
    return f"{h % 12 or 12}{f':{m:02d}' if m else ''} {'PM' if h >= 12 else 'AM'}"


def _span(start, end):
    """'14:00', '18:00' -> '2 PM to 6 PM'."""
    return f"{_time12(start)} to {_time12(end)}"


def _same_name(a, b):
    """Compare names ignoring capital letters and extra spaces."""
    return " ".join(a.split()).casefold() == " ".join(b.split()).casefold()


def _parse_availability(text):
    """'Mon 07:00-15:00; Sat 10:00-18:00' -> {'Mon': [(420, 900)], 'Sat': [(600, 1080)]}"""
    windows = {}
    for chunk in text.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        day, times = chunk.split()
        start, end = times.split("-")
        windows.setdefault(day, []).append((_to_minutes(start), _to_minutes(end)))
    return windows


def load_staff(path=STAFF_FILE):
    staff = []
    for row in _read_csv(path):
        staff.append({
            "name": row["name"].strip(),
            "positions": [p.strip().lower() for p in row["positions"].split(";") if p.strip()],
            "max_hours": float(row["max_hours_per_week"]),
            "availability": _parse_availability(row["availability"]),
        })
    return staff


def load_schedule(path=SCHEDULE_FILE):
    return [{k: v.strip() for k, v in row.items()} for row in _read_csv(path)]


# ---------- Small helpers ----------

def _shift_hours(shift):
    return (_to_minutes(shift["end"]) - _to_minutes(shift["start"])) / 60


def _overlaps(shift_a, shift_b):
    """True if two shifts on the same day share any time. 10-14 and 14-18 do NOT overlap."""
    if shift_a["date"] != shift_b["date"]:
        return False
    return (_to_minutes(shift_a["start"]) < _to_minutes(shift_b["end"])
            and _to_minutes(shift_b["start"]) < _to_minutes(shift_a["end"]))


def _week_hours(name, shift_date, schedule):
    """Hours this person is already scheduled in the Mon-Sun week containing shift_date."""
    d = Date.fromisoformat(shift_date)
    monday = d - timedelta(days=d.weekday())
    sunday = monday + timedelta(days=6)
    total = 0.0
    for s in schedule:
        if _same_name(s["worker"], name) and monday <= Date.fromisoformat(s["date"]) <= sunday:
            total += _shift_hours(s)
    return total


def _fmt(hours):
    return f"{hours:g}"


# ---------- Main functions ----------

def find_shift(worker, date, start, end, schedule=None):
    """Return the one shift that matches worker, date, start and end exactly.

    date is 'YYYY-MM-DD'; start and end are 'HH:MM' (24-hour clock).
    If nothing matches exactly, raise ShiftNotFoundError. No guessing.
    """
    if schedule is None:
        schedule = load_schedule()
    matches = [
        s for s in schedule
        if _same_name(s["worker"], worker)
        and s["date"] == date.strip()
        and s["start"] == start.strip()
        and s["end"] == end.strip()
    ]
    if not matches:
        raise ShiftNotFoundError(
            f"Shift not found: no shift for '{worker}' on {date} from {start} to {end}. "
            "Check the name, the date (YYYY-MM-DD) and the times (HH:MM, 24-hour)."
        )
    return dict(matches[0])


def evaluate_candidate(person, shift, schedule):
    """Check one coworker against every rule. Returns (passed_reasons, failed_reasons)."""
    passed, failed = [], []
    day = shift["day"]
    start, end = _to_minutes(shift["start"]), _to_minutes(shift["end"])
    position = shift["position"].lower()

    # Rule 1: not the person asking for cover
    if _same_name(person["name"], shift["worker"]):
        failed.append("is the person asking for cover")
        return passed, failed

    # Rule 2: not already working at an overlapping time that day
    clash = [s for s in schedule if _same_name(s["worker"], person["name"]) and _overlaps(s, shift)]
    if clash:
        c = clash[0]
        failed.append(f"already working {_span(c['start'], c['end'])} ({c['position']}) that day")
    else:
        passed.append(f"no other shift overlapping {_span(shift['start'], shift['end'])} on {day}")

    # Rule 3: trained for the position
    if position in person["positions"]:
        passed.append(f"trained for {position}")
    else:
        failed.append(f"not trained for {position} (trained for: {', '.join(person['positions'])})")

    # Rule 4: available for the WHOLE shift (one availability window must cover it)
    windows = person["availability"].get(day, [])
    if any(w_start <= start and end <= w_end for w_start, w_end in windows):
        passed.append(f"available {day} {_span(shift['start'], shift['end'])}")
    elif windows:
        listed = ", ".join(_span(f"{w[0]//60:02d}:{w[0]%60:02d}", f"{w[1]//60:02d}:{w[1]%60:02d}") for w in windows)
        failed.append(f"only available {day} {listed}, not the whole shift")
    else:
        failed.append(f"not available on {day}")

    # Rule 5: stays at or under max weekly hours
    current = _week_hours(person["name"], shift["date"], schedule)
    after = current + _shift_hours(shift)
    if after <= person["max_hours"]:
        passed.append(f"would work {_fmt(after)} of max {_fmt(person['max_hours'])} hours this week")
    else:
        failed.append(f"would work {_fmt(after)} hours, over max of {_fmt(person['max_hours'])}")

    return passed, failed


def evaluate_all(shift, staff=None, schedule=None):
    """Every coworker with their result. Useful for checks and for explaining decisions."""
    staff = load_staff() if staff is None else staff
    schedule = load_schedule() if schedule is None else schedule
    results = []
    for person in staff:
        passed, failed = evaluate_candidate(person, shift, schedule)
        results.append({
            "name": person["name"],
            "qualified": not failed,
            "passed": passed,
            "failed": failed,
            "current_hours": _week_hours(person["name"], shift["date"], schedule),
        })
    return results


def find_covers(shift, staff=None, schedule=None, limit=MAX_COVERS):
    """Up to `limit` coworkers who pass every rule, with the reasons they qualified.

    If more than `limit` qualify, people with the fewest hours that week come first
    (ties broken by name), so extra shifts get spread around.
    """
    qualified = [r for r in evaluate_all(shift, staff, schedule) if r["qualified"]]
    qualified.sort(key=lambda r: (r["current_hours"], r["name"].casefold()))
    return [{"name": r["name"], "reasons": r["passed"]} for r in qualified[:limit]]


# ---------- Example run ----------

if __name__ == "__main__":
    request = ("Ava (synthetic)", "2026-12-12", "14:00", "18:00")
    print(f"Request: {request[0]} can't work {request[1]} {request[2]}-{request[3]}\n")
    try:
        shift = find_shift(*request)
    except ShiftNotFoundError as e:
        print(e)
    else:
        print(f"Found shift: {shift['day']} {shift['date']} {shift['start']}-{shift['end']}, "
              f"{shift['position']}\n")
        covers = find_covers(shift)
        if not covers:
            print("No coworker passes every rule for this shift.")
        for i, c in enumerate(covers, 1):
            print(f"{i}. {c['name']}")
            for reason in c["reasons"]:
                print(f"     - {reason}")
