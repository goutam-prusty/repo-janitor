"""Repo Janitor command line interface."""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .config import Settings, load_settings
from .errors import ConfigError, JanitorError, SecurityError
from .knowledge_loader import missing_files, update_knowledge_file
from .llm_client import UsageTracker
from .llm_router import ProviderStateStore, build_generator
from .reviewer import build_reviewer
from .logger import RunHistory, setup_logging
from .repository_manager import validate_repository
from .runner import Runner
from .scheduler import Scheduler, in_window, next_window_start
from .state import State

DEFAULT_CONFIG = "config/settings.yaml"


def load_dotenv(path: Path) -> None:
    """Minimal .env reader (KEY=VALUE). Existing environment variables win."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m app.main", description="Repo Janitor: local GitHub maintenance agent")
    p.add_argument("--config", default=os.environ.get("REPO_JANITOR_CONFIG", DEFAULT_CONFIG), help="path to settings.yaml")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--status", action="store_true", help="show mode, scheduler, budget and stop state")
    g.add_argument("--dry-run", action="store_true", help="one run that only displays the proposed diff")
    g.add_argument("--run-once", action="store_true", help="one run in the configured mode (--mode overrides)")
    g.add_argument("--start-scheduler", action="store_true", help="run the Monday-Friday scheduler in the foreground")
    g.add_argument("--stop", action="store_true", help="emergency stop: halts runs and the scheduler")
    g.add_argument("--resume", action="store_true", help="clear the emergency stop")
    g.add_argument("--show-logs", action="store_true", help="tail the log file")
    g.add_argument("--summary", action="store_true", help="recent successful and failed runs")
    g.add_argument("--validate-config", action="store_true", help="validate settings, repositories and knowledge")
    g.add_argument("--list-repositories", action="store_true", help="list repositories and their safety status")
    g.add_argument("--show-usage", action="store_true", help="LLM requests/tokens today")
    g.add_argument("--check-llm", action="store_true", help="ONE tiny real LLM request (no repo content) to verify connectivity")
    g.add_argument("--audit-exposure", action="store_true", help="scan logs/state/LLM audit for secrets and sensitive files")
    g.add_argument("--verify-commands", metavar="REPO", help="check a repo's commands, scripts and path globs against its real clone")
    g.add_argument("--confirm-push", metavar="REPO", help="one-time confirmation of fork and identity before first push")
    g.add_argument("--update-knowledge", nargs=3, metavar=("PROJECT", "FILE", "SOURCE"),
                   help="human-only: replace a knowledge file with the contents of SOURCE")
    p.add_argument("--mode", choices=("dry_run", "assisted", "autonomous"), help="override execution.mode for this run")
    p.add_argument("--repo", help="restrict a run to one configured repository name")
    p.add_argument("--lines", type=int, default=40, help="lines for --show-logs / rows for --summary")
    p.add_argument("--version", action="version", version=__version__)
    return p


def _settings(args) -> Settings:
    cfg = Path(args.config)
    load_dotenv(cfg.resolve().parent.parent / ".env")
    return load_settings(cfg)


def _approve(diff: str, info: dict) -> bool:
    print(f"Commit message : {info['commit_message']}\nFiles          : {', '.join(info['files'])}")
    print(f"Lines          : +{info['added']} -{info['deleted']}\nTests          : {info['tests']}")
    if info.get("review"):
        print(f"Review         : {info['review']}  (advisory only)")
    return input("Commit and push this change? Type 'yes' to approve: ").strip().lower() == "yes"


def make_runner(settings: Settings, echo=print) -> Runner:
    state = State(settings.state_dir)
    history = RunHistory(settings.log_dir)
    llm_cfg = settings.raw["llm"]
    tracker = UsageTracker(state, llm_cfg["daily_request_budget"], llm_cfg["max_requests_per_run"])
    llm = build_generator(settings, state, tracker)                 # LLMClient unless llm.routing.enabled
    reviewer = build_reviewer(settings, state, tracker)            # None unless llm.reviewer.enabled; same tracker
    return Runner(settings, state, history, llm=llm, approve=_approve, echo=echo, reviewer=reviewer)


def cmd_validate(settings: Settings) -> int:
    ok = True
    print(f"settings OK (mode={settings.mode}); {len(settings.repositories)} repositories configured")
    for r in settings.repositories:
        miss = missing_files(settings.knowledge_dir, r.knowledge_dir)
        flag = "enabled" if r.enabled else "disabled"
        print(f"  {r.name:14} {flag:9} knowledge={'complete' if not miss else 'MISSING ' + str(len(miss))}")
        ok &= not miss
        if r.enabled:
            st = validate_repository(settings, r)
            for p in st.problems:
                print(f"    ! {p}")
            ok &= st.ok
    return 0 if ok else 1


def cmd_list(settings: Settings) -> int:
    for r in settings.repositories:
        st = validate_repository(settings, r, require_clean=False)
        state = "OK" if st.ok else "; ".join(st.problems)
        print(f"{r.name:14} enabled={str(r.enabled):5} fork={r.fork:32} upstream={r.upstream:28} path={r.path or '-'}\n"
              f"{'':14} status: {state}")
    return 0


def cmd_status(settings: Settings) -> int:
    state = State(settings.state_dir)
    st = state.load()
    now = datetime.now(timezone.utc)
    print(f"Repo Janitor {__version__}\nmode            : {settings.mode}\nscheduler       : "
          f"{'enabled' if settings.get('scheduler', 'enabled') else 'disabled'}")
    print(f"emergency stop  : {'ACTIVE' if state.stop_requested() else 'clear'}")
    print(f"in window now   : {in_window(settings, now)}   next window: {next_window_start(settings, now):%Y-%m-%d %H:%M %Z}")
    print(f"tasks today     : {st.get('daily', {}).get('count', 0)}/{settings.get('execution', 'max_tasks_per_day')}")
    print(f"next planned run: {st.get('scheduler', {}).get('next_run', '-')}")
    print(f"first-push confirmed for: {', '.join(st.get('confirmed_pushes', {})) or 'none'}")
    return 0


def cmd_usage(settings: Settings) -> int:
    llm = settings.raw["llm"]
    state = State(settings.state_dir)
    out = UsageTracker(state, llm["daily_request_budget"], llm["max_requests_per_run"]).summary()
    if settings.routing_enabled or settings.reviewer_enabled:
        out["providers"] = ProviderStateStore(state).snapshot()
    print(json.dumps(out, indent=2))
    return 0


def cmd_summary(settings: Settings, n: int) -> int:
    rows = RunHistory(settings.log_dir).recent(n)
    if not rows:
        print("no runs recorded yet")
    for r in rows:
        t = (r.get("task") or {}).get("title", "-")
        print(f"{r['timestamp']}  {r.get('repository', '-'):12} {r.get('outcome', '?'):45} {t[:50]}")
        if r.get("commit"):
            print(f"{'':16}commit {r['commit'][:10]} push={r.get('push')}")
        if r.get("error"):
            print(f"{'':16}error: {r['error'][:140]}")
    return 0


def cmd_confirm_push(settings: Settings, name: str) -> int:
    repo = next((r for r in settings.repositories if r.name == name), None)
    if repo is None:
        print(f"unknown repository: {name}")
        return 2
    st = validate_repository(settings, repo, require_clean=False, require_knowledge=False)
    if not st.ok:
        print("repository failed validation:\n  " + "\n  ".join(st.problems))
        return 1
    g = settings.raw["git"]
    print(f"Repository : {repo.name}\nFork       : https://github.com/{repo.fork}  (pushes go to branches '{g['branch_prefix']}*')")
    print(f"Upstream   : https://github.com/{repo.upstream}  (never pushed to)\nIdentity   : {g['automation_name']} <{g['automation_email']}>")
    if input("Type 'yes' if the fork and identity are correct: ").strip().lower() != "yes":
        print("not confirmed")
        return 1
    state = State(settings.state_dir)
    d = state.load()
    d.setdefault("confirmed_pushes", {})[repo.name] = {"fork": repo.fork, "identity": g["automation_email"],
                                                      "ts": datetime.now(timezone.utc).isoformat()}
    state.save(d)
    print("confirmed")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        settings = _settings(args)
        setup_logging(settings.log_dir, console=not args.show_logs)
        state = State(settings.state_dir)
        if args.validate_config:
            return cmd_validate(settings)
        if args.list_repositories:
            return cmd_list(settings)
        if args.status:
            return cmd_status(settings)
        if args.show_usage:
            return cmd_usage(settings)
        if args.summary:
            return cmd_summary(settings, args.lines)
        if args.show_logs:
            f = settings.log_dir / "repo_janitor.log"
            print("\n".join(f.read_text(encoding="utf-8").splitlines()[-args.lines:]) if f.exists() else "no log yet")
            return 0
        if args.stop:
            state.request_stop("--stop")
            print("emergency stop set; running scheduler will exit and no run will start until --resume")
            return 0
        if args.resume:
            state.clear_stop()
            print("emergency stop cleared")
            return 0
        if args.confirm_push:
            return cmd_confirm_push(settings, args.confirm_push)
        if args.check_llm:
            from .diagnostics import check_llm
            print(json.dumps(check_llm(settings), indent=2))
            return 0
        if args.audit_exposure:
            from .diagnostics import audit_exposure
            findings, info = audit_exposure(settings)
            print(json.dumps(info))
            for f in findings:
                print(f"EXPOSURE  {f.where}: {f.problem}")
            print("PASS: nothing exposed" if not findings else f"FAIL: {len(findings)} finding(s)")
            return 1 if findings else 0
        if args.verify_commands:
            from .diagnostics import verify_commands
            repo = next((r for r in settings.repositories if r.name == args.verify_commands), None)
            if repo is None:
                print(f"unknown repository: {args.verify_commands}")
                return 2
            rows = verify_commands(repo, settings)
            for status, subject, detail in rows:
                print(f"{status:5} {subject}\n      {detail}")
            return 1 if any(r[0] == "FAIL" for r in rows) else 0
        if args.update_knowledge:
            project, fname, src = args.update_knowledge
            p = update_knowledge_file(settings.knowledge_dir, project, fname, Path(src).read_text(encoding="utf-8"))
            print(f"updated {p}")
            return 0
        if args.dry_run or args.run_once:
            mode = "dry_run" if args.dry_run else (args.mode or settings.mode)
            rec = make_runner(settings).run_once(mode=mode, only_repo=args.repo)
            print(f"\nresult: {rec['outcome']}")
            for k in ("repository", "problems", "reason", "error", "commit", "push"):
                if rec.get(k):
                    print(f"  {k}: {rec[k]}")
            return 0 if not rec["outcome"].startswith(("error", "security_stop")) else 1
        if args.start_scheduler:
            runner = make_runner(settings)
            mode = args.mode or settings.mode
            Scheduler(settings, state, lambda: runner.run_once(mode=mode)).loop()
            return 0
    except (ConfigError, SecurityError, JanitorError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("interrupted")
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
