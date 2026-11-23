"""Simulate scheduler restarts WITHOUT starting the scheduler or running anything.

Usage:  python scripts/phase2_scheduler_probe.py <config/settings.yaml> <step>
Steps (run in this order, each as its own process = a "reboot"):
  plan | restart_same_day | late_wake | weekend_off | after_window
It uses a simulated clock on a Monday and writes only to the scheduler section of state/state.json.
Use a throw-away copy of your config (separate state_dir) so your real state is untouched.
"""
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.config import load_settings  # noqa: E402
from app.scheduler import Scheduler, day_window, in_window  # noqa: E402
from app.state import State  # noqa: E402

STEPS = ("plan", "restart_same_day", "late_wake", "weekend_off", "after_window")
if len(sys.argv) != 3 or sys.argv[2] not in STEPS:
    print(__doc__)
    sys.exit(0 if len(sys.argv) == 1 or sys.argv[1] in ("-h", "--help") else 2)
cfg, step = Path(sys.argv[1]), sys.argv[2]
s = load_settings(cfg)
tz = ZoneInfo(s.get("application", "timezone", default="UTC"))
ran: list[int] = []
mk = lambda now: Scheduler(s, State(s.state_dir), lambda: ran.append(1), sleep=lambda _: None, clock=lambda: now)
monday = date(2026, 11, 23)
start, end = day_window(s, monday)
saved = lambda: State(s.state_dir).load().get("scheduler", {})

if step == "plan":
    now = start + timedelta(minutes=1)
    did = mk(now).tick()
    print(f"window {start:%H:%M}-{end:%H:%M}; tick ran={did}; next_run={saved()['next_run'][11:16]}")
elif step == "restart_same_day":
    now = start + timedelta(minutes=21)
    planned = saved()["next_run"]
    did = mk(now).tick()
    print(f"reboot at {now:%H:%M}, planned {planned[11:16]}: due slot ran={did}; next_run={saved()['next_run'][11:16]}")
elif step == "late_wake":
    planned = datetime.fromisoformat(saved()["next_run"])
    now = planned + timedelta(minutes=7)
    print(f"wake at {now:%H:%M} (planned {planned:%H:%M}): ran={mk(now).tick()}")
elif step == "weekend_off":
    now = datetime(2026, 11, 28, 14, 0, tzinfo=tz)
    did = mk(now).tick()
    print(f"Saturday power-on: ran={did}; next_run={saved()['next_run'][:16]}")
elif step == "after_window":
    now = datetime(2026, 11, 27, 23, 0, tzinfo=tz)
    did = mk(now).tick()
    print(f"Friday 23:00: ran={did}; next_run={saved()['next_run'][:16]}")
else:
    sys.exit(f"unknown step {step}")
print("runner invoked in this process:", len(ran), "time(s) (a simulated stand-in; no repository was touched)")
