"""The GM's staff view: this week's schedule, everyone's availability, and what they're trained for.

Used by app.py (the /gm/staff page) and check_redesign.py. Python standard library only (3.9+).
READ ONLY: it reads data/staff.csv, data/schedule.csv and data/callouts.csv and never writes.

roster_view() returns one entry per staff member with:
  - positions: what they're trained to do (barista, register, kitchen)
  - max_hours and hours: their weekly limit and how many hours they're scheduled this week
  - availability: the times they said they can work, per day
  - shifts: their shifts this week. Each shift says if it's outside their stated availability,
    if they called out of it (and the call-out is still open), or if they're covering it for someone.
"""

from datetime import date as Date, timedelta

import gm
from swap_engine import SCHEDULE_FILE, STAFF_FILE, _same_name, _shift_hours, _to_minutes, load_schedule, load_staff

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
OPEN = (gm.STATUS_NEW, gm.STATUS_APPROVED, gm.STATUS_YES, gm.STATUS_NO_COVER)


def _hhmm(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _week(schedule):
    """The Mon-Sun week of the schedule (the week of its first shift). [] if there are no shifts."""
    if not schedule:
        return []
    first = min(Date.fromisoformat(s["date"]) for s in schedule)
    monday = first - timedelta(days=first.weekday())
    return [{"date": (monday + timedelta(days=i)).isoformat(), "day": DAYS[i]} for i in range(7)]


def _inside(person, shift):
    start, end = _to_minutes(shift["start"]), _to_minutes(shift["end"])
    return any(a <= start and end <= b for a, b in person["availability"].get(shift["day"], []))


def roster_view(staff_path=STAFF_FILE, schedule_path=SCHEDULE_FILE, callouts_path=None):
    """Everything on the GM's staff page. Reads only."""
    callouts_path = callouts_path or gm.CALLOUTS_FILE
    staff = load_staff(staff_path)
    schedule = load_schedule(schedule_path)
    callouts = gm.read_callouts(callouts_path)
    week = _week(schedule)
    days_in_week = {d["date"] for d in week}

    def same_shift(c, s):
        return c["date"] == s["date"] and c["start"] == s["start"] and c["end"] == s["end"] \
            and c["position"] == s["position"]

    people = []
    for person in staff:
        shifts = []
        for s in sorted(schedule, key=lambda s: (s["date"], s["start"])):
            if not _same_name(s["worker"], person["name"]) or s["date"] not in days_in_week:
                continue
            called_out = next((c for c in callouts if same_shift(c, s) and _same_name(c["worker"], person["name"])
                               and c["status"] in OPEN), None)
            covering = next((c for c in callouts if same_shift(c, s) and c["status"] == gm.STATUS_COVERED
                             and _same_name(c.get("covered_by", ""), person["name"])), None)
            shifts.append({
                **{k: s[k] for k in ("date", "day", "start", "end", "position")},
                "hours": _shift_hours(s),
                "outside_availability": not _inside(person, s),
                "trained": s["position"].lower() in person["positions"],
                "called_out": called_out["status"] if called_out else "",
                "covering_for": covering["worker"] if covering else "",
            })
        people.append({
            "name": person["name"],
            "positions": person["positions"],
            "max_hours": person["max_hours"],
            "hours": sum(s["hours"] for s in shifts),
            "availability": {day: [[_hhmm(a), _hhmm(b)] for a, b in person["availability"].get(day, [])]
                             for day in DAYS},
            "shifts": shifts,
        })
    positions = sorted({p for person in staff for p in person["positions"]})
    return {"week": week, "positions": positions, "people": people}
