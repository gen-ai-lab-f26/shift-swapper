"""The one place Shift Swapper talks to an AI model (through OpenRouter).

Python standard library only (urllib), Python 3.9+. No installs.

Setup: put your key in a file called .env next to this file (never upload .env):
    OPENROUTER_API_KEY=sk-or-...
Optional lines in .env:
    OPENROUTER_MODEL=google/gemini-3.7-flash   (which model to use)
    SHIFT_SWAPPER_AI=off                       (turn the AI off; the app uses its plain rules)

Main function:
  ask_json(system, user) -> dict, or None if anything at all goes wrong.

The app must work the same with no key, no internet, a slow AI or a confused AI.
So ask_json never raises: on any problem it returns None, notes why in last_error
(never the key), and the caller falls back to the plain rules.
"""

import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "google/gemini-3.7-flash"
TIMEOUT_SECONDS = 8
MAX_TOKENS = 1000
# After the AI fails (offline, slow, bad key), skip it for this long so pages stay fast.
COOL_OFF_SECONDS = 60
ENV_FILE = Path(__file__).parent / ".env"

last_error = ""
last_reply = ""  # the start of the last reply, for debugging
_off_until = 0.0


def _read_env(path=ENV_FILE):
    """KEY=value lines from .env. Lines starting with # are skipped."""
    values = {}
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        return values
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def settings(path=ENV_FILE):
    """(key, model, turned_on). The real environment wins over .env."""
    env = _read_env(path)
    key = os.environ.get("OPENROUTER_API_KEY") or env.get("OPENROUTER_API_KEY", "")
    model = os.environ.get("OPENROUTER_MODEL") or env.get("OPENROUTER_MODEL") or DEFAULT_MODEL
    switch = (os.environ.get("SHIFT_SWAPPER_AI") or env.get("SHIFT_SWAPPER_AI") or "on").lower()
    if "replace-with-your-key" in key:  # still the example value from .env.example
        key = ""
    return key, model, switch not in ("off", "0", "false", "no")


def is_ready():
    key, _, on = settings()
    return bool(key) and on


def parse_json_reply(text):
    """Pull one JSON object out of a model reply. Returns a dict or None.

    Models sometimes wrap JSON in ```json fences or add a sentence around it.
    """
    if not isinstance(text, str):
        return None
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.I | re.M).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        data = json.loads(text[start:end + 1])
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def _post(body, key, timeout):
    """Send one request to OpenRouter. Returns (reply text or None, finish_reason)."""
    req = urllib.request.Request(
        URL, data=json.dumps(body).encode("utf-8"), method="POST",
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
            "X-Title": "Shift Swapper (class project)",
        })
    with urllib.request.urlopen(req, timeout=timeout) as res:
        data = json.loads(res.read().decode("utf-8"))
    choice = data["choices"][0]
    return choice["message"].get("content"), choice.get("finish_reason") or ""


def _chat(system, user, timeout, max_tokens):
    """One call to the model. Returns its reply text, or None on any problem (see last_error)."""
    global last_error, last_reply, _off_until
    last_reply = ""
    key, model, on = settings()
    if not on:
        last_error = "AI is turned off in .env"
        return None
    if not key:
        last_error = "no OPENROUTER_API_KEY in .env"
        return None
    if time.time() < _off_until:
        return None  # it failed a moment ago; last_error still says why
    body = {
        "model": model,
        "temperature": 0,
        # Room for "thinking" models: their hidden reasoning counts toward this limit, and a
        # limit that's too small cuts the real answer off (or leaves it empty).
        "max_tokens": max_tokens,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
    }
    try:
        reply, finish = _post(body, key, timeout)
    except urllib.error.HTTPError as e:
        last_error = f"OpenRouter said HTTP {e.code}"
        _off_until = time.time() + COOL_OFF_SECONDS
        return None
    except Exception as e:  # offline, timeout, odd reply shape: all mean "use the rules"
        last_error = f"AI not reachable ({type(e).__name__})"
        _off_until = time.time() + COOL_OFF_SECONDS
        return None
    last_reply = (reply or "")[:300]  # for checks and debugging; never holds the key
    if not reply or not reply.strip():
        last_error = f"AI reply was empty (finish_reason: {finish or 'unknown'})"
        return None
    if finish == "length":
        last_error = "AI reply was cut off (ran out of tokens)"
        return None
    last_error = ""
    return reply


def ask_json(system, user, timeout=TIMEOUT_SECONDS, max_tokens=MAX_TOKENS):
    """Ask the model and get back a JSON object (dict), or None on any problem."""
    global last_error
    reply = _chat(system, user, timeout, max_tokens)
    if reply is None:
        return None
    data = parse_json_reply(reply)
    if data is None:
        last_error = "AI reply wasn't valid JSON"
    return data


def clean_text_reply(text):
    """A plain-text reply, tidied: no ```fences```, no wrapping quotes, one line."""
    if not isinstance(text, str):
        return None
    text = re.sub(r"^```[a-z]*|```$", "", text.strip(), flags=re.I | re.M).strip()
    text = " ".join(text.split())
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        text = text[1:-1].strip()
    return text or None


def ask_text(system, user, timeout=TIMEOUT_SECONDS, max_tokens=MAX_TOKENS):
    """Ask the model for plain text (a message draft), or None on any problem.
    Drafts are plain text, not JSON, so quotes like "I can help" can't break them."""
    return clean_text_reply(_chat(system, user, timeout, max_tokens))


if __name__ == "__main__":
    key, model, on = settings()
    print("Key found in .env:", "yes" if key else "no")  # never print the key itself
    print("Model:", model)
    print("AI switched on:", "yes" if on else "no")
    if key and on:
        out = ask_json('Reply with JSON only: {"ok": true}', "Are you there?")
        print("Test call:", "worked" if out else "failed: " + last_error)
