"""AI step 2: the AI writes friendlier drafts of the GM's messages. The GM still edits and approves.

    cover_ask(row, shift, covers)  -> (text, by, note)  the message to the suggested covers
    team_post(row)                 -> (text, by, note)  the "can anyone cover?" team-chat post
    with_ai_drafts(view)           -> the GM page data, with AI drafts swapped in

by is "ai" or "rules". When the AI is off, slow or writes something unsafe, the fixed
template from gm.py / teamchat.py is used instead and note says why.

Safety rules, all checked in code before the GM ever sees an AI draft:
  - The AI is never told the worker's private "why" or their own message. It only gets
    the shift (day, time, position) and the first names it is allowed to use.
  - Even so, every draft is checked (check_draft) and thrown out if it:
      mentions the private "why" or a common reason word (sick, family, school, ...),
      names a staff member who isn't one of the suggested covers (or, in a coworker ask,
      the worker who called out), leaves out a cover's name, the day or the time,
      has a link, email address or phone number, is empty or too long,
      or (coworker ask) doesn't tell people to reply YES.
  - The AI never picks who covers: the names come from swap_engine, unchanged.
  - Nothing is sent. The GM reads, edits and approves the draft as before.
"""

import re
from datetime import date as Date

import ai_client
import gm
import teamchat
from swap_engine import load_staff

MAX_DRAFT = 450
# Writing takes the AI longer than reading. Drafts are made once per call-out and remembered.
DRAFT_TIMEOUT = 15
# Words that would give away why someone called out. A draft with any of them is thrown out.
REASON_WORDS = [
    "sick", "ill", "illness", "flu", "covid", "cold", "fever", "doctor", "hospital", "dentist",
    "family", "funeral", "grandma", "grandpa", "mom", "dad", "kid", "kids", "child", "baby",
    "school", "exam", "exams", "class", "classes", "car", "transit", "bus", "train",
    "emergency", "personal", "injury", "injured", "hurt", "pregnant", "therapy", "mental",
    "reason", "because", "why",
]
_COMMON = {"shift", "work", "cover", "today", "tomorrow", "tonight", "morning", "evening",
           "can't", "cant", "make", "sorry", "please", "thanks", "with", "have", "that", "this",
           "would", "rather", "say", "not", "the", "and"}

COVER_SYSTEM = (
    "You write short, warm text messages for a cafe general manager (GM). Write ONE message "
    "from the GM to the coworkers named, asking if one of them can cover a shift. Use only "
    "the facts given. Rules: greet the coworkers by the first names given; say whose shift "
    "it is using the first name given; give the day, date, start and end time and position "
    "exactly as given; ask them to reply YES if they can; say the first YES gets it and the "
    "General Manager will confirm before the schedule changes. Never give or guess a reason for the "
    "call-out. No links, phone numbers or emoji. Under 60 words.\n"
    "Reply with the message text only: no quotes around it, no notes, no JSON."
)
TEAM_SYSTEM = (
    "You write short, warm posts for a cafe general manager (GM) to the whole team chat. "
    "Write ONE post asking if anyone can cover a shift. Use only the facts given. Rules: do "
    "NOT name the person who called out (you aren't told who) and never give or guess a "
    "reason; give the day, date, start and end time and position exactly as given; ask "
    'people to tap "I can help" if they can; say the General Manager will confirm before the schedule '
    "changes. No links, phone numbers or emoji. Under 50 words.\n"
    "Reply with the post text only: no quotes around it, no notes, no JSON."
)

_cache = {}  # one AI draft per call-out, so the page doesn't call the AI on every refresh


def _first(name):
    return gm._first_name(name)


def _when(shift):
    d = Date.fromisoformat(shift["date"])
    return f"{d:%A} {d:%b} {d.day}", f"{gm._time12(shift['start'])} to {gm._time12(shift['end'])}"


def _words(text):
    return re.findall(r"[a-z']+", text.lower())


def private_words(reason):
    """The worker's own 'why', split into words worth looking for, plus common reason words."""
    own = {w for w in _words(reason or "") if len(w) >= 4 and w not in _COMMON}
    return set(REASON_WORDS) | own


def check_draft(text, shift, must_names, allowed_names, all_names, reason="", need=""):
    """'' if the draft is safe to show the GM, otherwise what's wrong with it."""
    if not isinstance(text, str) or not text.strip():
        return "draft is empty"
    if len(text) > MAX_DRAFT:
        return "draft is too long"
    low = text.lower()
    words = set(_words(text))
    leaked = sorted(words & private_words(reason))
    if reason and reason.strip().lower() in low:
        leaked.append(reason.strip().lower())
    if leaked:
        return f"draft gives away the private why ({', '.join(leaked)})"
    if re.search(r"https?:|www\.|\.com\b|@|\d{3}[-. )]+\d{3}[-. ]+\d{4}|\d{6,}", low):
        return "draft has a link, email or phone number"
    for name in must_names:
        if name.lower() not in words:
            return f"draft leaves out {name}"
    allowed = {n.lower() for n in allowed_names}
    for name in all_names:
        if name.lower() in words and name.lower() not in allowed:
            return f"draft names {name}, who wasn't picked"
    day, _ = _when(shift)
    if day.split()[0][:3].lower() not in low:
        return "draft leaves out the day"
    hour = gm._time12(shift["start"]).split()[0].split(":")[0]
    if not re.search(r"\b" + re.escape(hour) + r"\b", low):
        return "draft leaves out the start time"
    if need and need.lower() not in low:
        return f"draft doesn't say \"{need}\""
    return ""


def _ask_ai(system, facts, ask):
    """(text, note). The AI answers in plain text. A dict like {"message": "..."} also works."""
    ask = ask or (lambda system, user: ai_client.ask_text(system, user, timeout=DRAFT_TIMEOUT))
    try:
        data = ask(system, facts)
    except Exception:
        data = None
    if isinstance(data, dict):
        data = data.get("message")
    if data is None:
        return None, ai_client.last_error or "AI gave no answer"
    text = ai_client.clean_text_reply(data)
    if text is None:
        return None, "AI answer had no message"
    return text, ""


def cover_ask(row, shift, covers, ask=None, staff=None):
    """The message to the suggested covers. Template if the AI's draft isn't safe."""
    template = gm.draft_message(shift, covers)
    if not covers:
        return template, "rules", ""
    staff = load_staff() if staff is None else staff
    names = [_first(c["name"]) for c in covers]
    caller = _first(shift["worker"])
    day, time = _when(shift)
    facts = (f"Coworkers to ask (first names): {', '.join(names)}\n"
             f"Whose shift: {caller}\nDay and date: {day}\nTime: {time}\n"
             f"Position: {shift['position']}")
    text, note = _ask_ai(COVER_SYSTEM, facts, ask)
    if text is None:
        return template, "rules", note
    problem = check_draft(text, shift, names, names + [caller],
                          [_first(p["name"]) for p in staff], row.get("reason", ""), need="YES")
    if problem:
        return template, "rules", problem
    return text, "ai", ""


def team_post(row, ask=None, staff=None):
    """The all-staff 'can anyone cover?' post. No worker name, no reason."""
    template = teamchat.draft_help(row)
    staff = load_staff() if staff is None else staff
    day, time = _when(row)
    facts = f"Day and date: {day}\nTime: {time}\nPosition: {row['position']}"
    text, note = _ask_ai(TEAM_SYSTEM, facts, ask)
    if text is None:
        return template, "rules", note
    problem = check_draft(text, row, [], [], [_first(p["name"]) for p in staff],
                          row.get("reason", ""), need="I can help")
    if problem:
        return template, "rules", problem
    return text, "ai", ""


def _keep(result):
    """Remember an AI draft, or a template used because the AI's draft was unsafe.
    Don't remember 'AI was offline': it can try again on a later page load."""
    _, by, note = result
    return by == "ai" or note.startswith("draft")


def with_ai_drafts(view, ask=None, staff=None):
    """Swap AI drafts into the GM page data. Adds draft_by / help_draft_by ("ai" or "rules")."""
    staff = load_staff() if staff is None else staff
    for item in view:
        item["draft_by"] = "rules"
        if item.get("status") == gm.STATUS_NEW and item.get("draft") and item.get("covers"):
            key = ("ask", item["id"], tuple(c["name"] for c in item["covers"]), item.get("reason", ""))
            result = _cache.get(key) or cover_ask(item, item, item["covers"], ask, staff)
            if _keep(result):
                _cache[key] = result
            item["draft"], item["draft_by"], item["draft_note"] = result
        backup = item.get("backup")
        if backup and backup.get("help_draft"):
            key = ("team", item["id"], item.get("reason", ""))
            result = _cache.get(key) or team_post(item, ask, staff)
            if _keep(result):
                _cache[key] = result
            backup["help_draft"], backup["help_draft_by"], backup["help_draft_note"] = result
    return view
