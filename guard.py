"""Two things that protect the children's keys and tell the teacher what happens:
- Limits: how many Gemini calls one visitor, and one whole website, may make per hour.
- ActivityLog: one line for every action, in the Render log and (if set up) in a private Google Sheet.
No IP addresses are kept: a visitor is a short random code for one browser visit."""

import hashlib
import json
import os
import queue
import threading
import time
from collections import defaultdict, deque
from datetime import datetime
from zoneinfo import ZoneInfo

PER_VISITOR = int(os.environ.get("LIMIT_PER_VISITOR_HOUR", "40"))    # Gemini calls per visitor per hour
PER_SITE = int(os.environ.get("LIMIT_PER_SITE_HOUR", "400"))         # Gemini calls per website per hour
TIMEZONE = ZoneInfo(os.environ.get("LOG_TIMEZONE", "Europe/Amsterdam"))
HEADER = ["time", "site", "visitor", "visitor's name", "tab", "asked", "result", "answer (start)"]


def visitor_code(request):
    """A short code for one browser visit (the same code for all actions of that visit)."""
    session = getattr(request, "session_hash", None) or "unknown"
    return hashlib.sha256(session.encode()).hexdigest()[:6]


class Limits:
    def __init__(self, per_visitor=PER_VISITOR, per_site=PER_SITE):
        self.per_visitor, self.per_site = per_visitor, per_site
        self.calls = defaultdict(deque)          # (site, visitor) or (site,) -> times of the calls
        self.lock = threading.Lock()

    def _used(self, key, now):
        times = self.calls[key]
        while times and now - times[0] > 3600:
            times.popleft()
        return times

    def allow(self, site, visitor, cost):
        """True and counted, or False with a friendly message."""
        now = time.time()
        with self.lock:
            mine, everyone = self._used((site, visitor), now), self._used((site,), now)
            if len(everyone) + cost > self.per_site:
                return False, "⏳ This website has had many visitors in the last hour. Please try again later."
            if len(mine) + cost > self.per_visitor:
                return False, "⏳ You have used the AI a lot in the last hour. Please come back a bit later!"
            for _ in range(cost):
                mine.append(now)
                everyone.append(now)
            return True, ""


class ActivityLog:
    def __init__(self):
        self.rows = queue.Queue()
        self.sheet = None
        sheet_id = os.environ.get("LOG_SHEET_ID", "").strip()
        account = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
        if sheet_id and account:
            try:
                import gspread
                client = gspread.service_account_from_dict(json.loads(account))
                self.sheet = client.open_by_key(sheet_id).sheet1
                if not self.sheet.row_values(1):
                    self.sheet.append_row(HEADER, value_input_option="RAW")
                print("📒 Activity log: Google Sheet connected", flush=True)
            except Exception as error:
                print(f"⚠️ Activity log: the Google Sheet does not work ({type(error).__name__}: {error}). "
                      "Logging only to the Render log.", flush=True)
                self.sheet = None
        else:
            print("📒 Activity log: only in the Render log (LOG_SHEET_ID / GOOGLE_SERVICE_ACCOUNT_JSON not set)",
                  flush=True)
        threading.Thread(target=self._writer, daemon=True).start()

    def add(self, site, visitor, name, tab, asked="", result="", answer=""):
        row = [datetime.now(TIMEZONE).strftime("%Y-%m-%d %H:%M:%S"), site, visitor,
               (name or "").strip()[:40], tab, str(asked or "")[:500], str(result or "")[:200],
               str(answer or "")[:300]]
        print("📒 " + json.dumps(dict(zip(HEADER, row)), ensure_ascii=False), flush=True)
        if self.sheet is not None:
            self.rows.put(row)

    def _writer(self):
        """Write to the Sheet in the background, a few rows at a time: visitors never wait for it."""
        while True:
            rows = [self.rows.get()]
            time.sleep(3)
            while not self.rows.empty():
                rows.append(self.rows.get())
            for attempt in range(3):
                try:
                    self.sheet.append_rows(rows, value_input_option="RAW")   # RAW: a "=..." text stays text
                    break
                except Exception as error:
                    print(f"⚠️ Activity log: Sheet write failed ({error}), try {attempt + 1} of 3", flush=True)
                    time.sleep(10)
