"""Lightweight local scheduler: Mon-Fri window, randomised start, jittered interval, safe restarts."""
from __future__ import annotations

import random
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .config import Settings, WEEKDAYS
from .logger import get_logger
from .state import State


def _tz(settings: Settings) -> ZoneInfo:
    return ZoneInfo(settings.get("application", "timezone", default="UTC"))


def working_day(settings: Settings, d: date) -> bool:
    days = {str(x).lower() for x in settings.get("scheduler", "working_days", default=[])}
    return WEEKDAYS[d.weekday()] in days


def day_window(settings: Settings, d: date) -> tuple[datetime, datetime]:
    """Window for a day. The random start offset is seeded by the date, so a restart gives the same window."""
    sch = settings.raw["scheduler"]
    h, m = (int(x) for x in str(sch["window_start"]).split(":"))
    tz = _tz(settings)
    base = datetime(d.year, d.month, d.day, h, m, tzinfo=tz)
    offset = random.Random(f"window-{d.isoformat()}").randint(0, int(sch["window_start_jitter_minutes"]))
    start = base + timedelta(minutes=offset)
    return start, start + timedelta(hours=int(sch["daily_window_hours"]))


def in_window(settings: Settings, now: datetime) -> bool:
    now = now.astimezone(_tz(settings))
    if not working_day(settings, now.date()):
        return False
    start, end = day_window(settings, now.date())
    return start <= now < end


def next_window_start(settings: Settings, now: datetime) -> datetime:
    now = now.astimezone(_tz(settings))
    d = now.date()
    for i in range(0, 15):
        day = d + timedelta(days=i)
        if working_day(settings, day):
            start, end = day_window(settings, day)
            if now < end:
                return max(start, now) if i == 0 and now >= start else start
    raise ValueError("no working days configured")


def next_run_after(settings: Settings, last_run: datetime | None, now: datetime, rng: random.Random | None = None) -> datetime:
    """When should the next opportunity occur?"""
    rng = rng or random.Random()
    sch = settings.raw["scheduler"]
    now = now.astimezone(_tz(settings))
    if not in_window(settings, now):
        return next_window_start(settings, now)
    if last_run is None or last_run.astimezone(_tz(settings)).date() != now.date():
        cand = now + timedelta(seconds=rng.randint(5, 60))  # first opportunity of the day
    else:
        gap = rng.uniform(sch["minimum_interval_minutes"], sch["maximum_interval_minutes"]) \
            + rng.uniform(0, sch["jitter_minutes"])
        cand = max(last_run.astimezone(_tz(settings)) + timedelta(minutes=gap), now)
    return cand if in_window(settings, cand) else next_window_start(settings, cand)


class Scheduler:
    def __init__(self, settings: Settings, state: State, run_callable, sleep=time.sleep, clock=None):
        self.s, self.state, self.run = settings, state, run_callable
        self.sleep = sleep
        self.clock = clock or (lambda: datetime.now(_tz(settings)))
        self.log = get_logger()

    def plan_next(self, now: datetime) -> datetime:
        st = self.state.load()
        saved = st.get("scheduler", {})
        last = datetime.fromisoformat(saved["last_run"]) if saved.get("last_run") else None
        nxt = datetime.fromisoformat(saved["next_run"]) if saved.get("next_run") else None
        # Restart recovery: keep a still-valid planned time; otherwise recompute (computer was off / window passed).
        if nxt and nxt > now and in_window(self.s, nxt):
            return nxt
        if nxt and nxt <= now and in_window(self.s, now) and (now - nxt) < timedelta(minutes=30):
            return nxt  # due (woke slightly late): run now instead of pushing the plan forward again
        return next_run_after(self.s, last, now)

    def _save(self, **kw) -> None:
        d = self.state.load().get("scheduler", {})
        d.update({k: v.isoformat() if isinstance(v, datetime) else v for k, v in kw.items()})
        self.state.update(scheduler=d)

    def tick(self) -> bool:
        """Run once if the planned time arrived. Returns True if a run happened."""
        now = self.clock()
        nxt = self.plan_next(now)
        self._save(next_run=nxt)
        if now < nxt:
            return False
        if not in_window(self.s, now):
            return False
        self.log.info("scheduler: starting run")
        self.run()
        done = self.clock()
        self._save(last_run=done, next_run=next_run_after(self.s, done, done))
        return True

    def loop(self, max_ticks: int | None = None) -> None:
        if not self.s.get("scheduler", "enabled"):
            raise SystemExit("scheduler.enabled is false in settings.yaml; enable it first")
        ticks = 0
        while max_ticks is None or ticks < max_ticks:
            ticks += 1
            if self.state.stop_requested():
                self.log.warning("emergency stop active; scheduler exiting")
                return
            self.tick()
            self.sleep(20)
