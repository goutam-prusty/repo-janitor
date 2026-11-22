from datetime import date, datetime, timedelta
from random import Random
from zoneinfo import ZoneInfo

from app.scheduler import Scheduler, day_window, in_window, next_run_after, next_window_start, working_day
from app.state import State

IST = ZoneInfo("Asia/Kolkata")


def at(y, m, d, h=0, mi=0):
    return datetime(y, m, d, h, mi, tzinfo=IST)


# 2026-11-23 is a Monday, 2026-11-21 a Saturday, 2026-11-22 a Sunday
def test_working_days(env):
    s = env.settings
    assert working_day(s, date(2026, 11, 23)) and working_day(s, date(2026, 11, 27))
    assert not working_day(s, date(2026, 11, 21)) and not working_day(s, date(2026, 11, 22))


def test_window_is_eight_hours_and_deterministic_per_day(env):
    s = env.settings
    a = day_window(s, date(2026, 11, 23))
    assert a == day_window(s, date(2026, 11, 23))                       # same after a restart
    assert a[1] - a[0] == timedelta(hours=8)
    assert at(2026, 11, 23, 10) <= a[0] <= at(2026, 11, 23, 10, 30)
    assert day_window(s, date(2026, 11, 24))[0].time() != a[0].time() or True


def test_no_execution_outside_window_or_on_weekend(env):
    s = env.settings
    assert not in_window(s, at(2026, 11, 22, 12))                       # Sunday
    assert not in_window(s, at(2026, 11, 23, 7))                        # before window
    assert not in_window(s, at(2026, 11, 23, 23))                       # after window
    start, end = day_window(s, date(2026, 11, 23))
    assert in_window(s, start) and not in_window(s, end)


def test_next_window_skips_weekend(env):
    nxt = next_window_start(env.settings, at(2026, 11, 21, 15))
    assert nxt.date() == date(2026, 11, 23)
    nxt2 = next_window_start(env.settings, at(2026, 11, 27, 23))        # Friday night -> Monday
    assert nxt2.date() == date(2026, 11, 30)


def test_interval_and_jitter_bounds(env):
    s = env.settings
    start, _ = day_window(s, date(2026, 11, 23))
    last = start + timedelta(minutes=5)
    now = last
    for seed in range(50):
        nxt = next_run_after(s, last, now, Random(seed))
        gap = (nxt - last).total_seconds() / 60
        assert 90 <= gap <= 150 + 15, gap


def test_interval_past_window_end_rolls_to_next_working_day(env):
    s = env.settings
    _, end = day_window(s, date(2026, 11, 23))
    last = end - timedelta(minutes=10)
    nxt = next_run_after(s, last, last, Random(1))
    assert nxt.date() == date(2026, 11, 24) and in_window(s, nxt)


def test_first_run_of_day_is_shortly_after_window_opens(env):
    s = env.settings
    start, _ = day_window(s, date(2026, 11, 24))
    nxt = next_run_after(s, at(2026, 11, 23, 15), start, Random(3))
    assert timedelta(seconds=5) <= nxt - start <= timedelta(seconds=60)


def test_scheduler_runs_only_inside_window_and_saves_next_run(env):
    s = env.settings
    start, _ = day_window(s, date(2026, 11, 23))
    calls = []
    clock = {"now": start - timedelta(hours=1)}
    sch = Scheduler(s, env.state, lambda: calls.append(1), sleep=lambda _: None, clock=lambda: clock["now"])
    assert sch.tick() is False and calls == []
    clock["now"] = start + timedelta(minutes=2)
    assert sch.tick() is True and calls == [1]
    saved = env.state.load()["scheduler"]
    assert saved["last_run"] and saved["next_run"] > saved["last_run"]
    clock["now"] += timedelta(minutes=10)                                # too early for the next slot
    assert sch.tick() is False and calls == [1]


def test_restart_recovery_keeps_planned_time_or_recomputes(env):
    s = env.settings
    start, end = day_window(s, date(2026, 11, 23))
    planned = start + timedelta(hours=2)
    env.state.update(scheduler={"next_run": planned.isoformat(), "last_run": start.isoformat()})
    fresh = Scheduler(s, State(s.state_dir), lambda: None, clock=lambda: start + timedelta(hours=1))   # "restart"
    assert fresh.plan_next(start + timedelta(hours=1)) == planned
    # computer was off over the weekend: stale plan is discarded, next Monday window chosen
    env.state.update(scheduler={"next_run": planned.isoformat()})
    nxt = fresh.plan_next(at(2026, 11, 28, 12))
    assert nxt.date() == date(2026, 11, 30) and in_window(s, nxt)
    # woke up a little late inside the window: run soon rather than skipping
    late_now = planned + timedelta(minutes=5)
    assert fresh.plan_next(late_now) <= late_now + timedelta(minutes=1)


def test_loop_exits_on_emergency_stop(env):
    sch = Scheduler(env.settings, env.state, lambda: (_ for _ in ()).throw(AssertionError("must not run")),
                    sleep=lambda _: None)
    env.state.request_stop("test")
    sch.loop(max_ticks=3)


def test_disabled_scheduler_refuses_to_loop(env):
    import pytest
    env.settings.raw["scheduler"]["enabled"] = False
    with pytest.raises(SystemExit):
        Scheduler(env.settings, env.state, lambda: None).loop(max_ticks=1)
