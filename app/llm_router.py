"""Optional multi-provider routing with a deliberately narrow fallback policy.

Only providers listed explicitly under `llm.providers` and referenced by `llm.routing.order` (or
`llm.reviewer.providers`) are ever used. No discovery, no arbitrary endpoints.

Fallback to the next provider happens ONLY for:
  * service unavailability (HTTP 5xx, timeouts, connection failures), and
  * a temporary rate limit (HTTP 429 that is not a billing / paid-quota / daily-quota stop).

It never happens for: HTTP 401/403, billing or hard/daily quota exhaustion, invalid model or malformed requests,
secret-scan or prompt-size failures, invalid responses, or any global (daily / per-run) budget limit.

Budgets: every network attempt (first try, retry, fallback, generation, review) goes through the ONE shared
`UsageTracker`. `tracker.check()` runs before every attempt, so a global limit stops all providers immediately, and
every attempt that reached the network is recorded whether it succeeded or failed. Provider-specific rate-limit and
quota state is stored per provider id (never credentials, URLs or response text) and resets each day.
"""
from __future__ import annotations

import os
import time
import urllib.error
from dataclasses import dataclass, field
from datetime import date

from .config import ProviderSpec, Settings
from .errors import ConfigError, JanitorError, ProviderUnavailable
from .llm_client import LLMClient, LLMResult, UsageTracker, _RateLimited, _ServerError, check_prompt
from .logger import get_logger
from .state import State

RETRY_SLEEP_CAP_SECONDS = 10          # short, bounded pause between retries on the SAME provider; none when switching
_AUTH_STATUSES = (401, 402, 403)      # never fall back, even if an SDK words them as a "quota" problem


class ProviderStateStore:
    """Per-provider, per-day rate-limit / quota state kept in the shared state file.

    Layout: state["provider_state"] = {"date": "YYYY-MM-DD",
                                       "providers": {id: {"exhausted": bool, "reason": str, "cooldown_until": float}}}
    Only ids, booleans, fixed reason tags and timestamps are stored.
    """
    KEY = "provider_state"

    def __init__(self, state: State):
        self.state = state

    def _load(self) -> dict:
        d = self.state.load().get(self.KEY)
        today = date.today().isoformat()
        if not isinstance(d, dict) or d.get("date") != today or not isinstance(d.get("providers"), dict):
            return {"date": today, "providers": {}}
        return d

    def _entry(self, pid: str) -> dict:
        e = self._load()["providers"].get(pid)
        return e if isinstance(e, dict) else {}

    def is_exhausted(self, pid: str) -> bool:
        return self._entry(pid).get("exhausted") is True

    def cooldown_remaining(self, pid: str) -> float:
        try:
            return max(0.0, float(self._entry(pid).get("cooldown_until", 0)) - time.time())
        except (TypeError, ValueError):
            return 0.0

    def _write(self, pid: str, **fields) -> None:
        d = self._load()
        d["providers"][pid] = {**self._entry(pid), **fields}
        self.state.update(**{self.KEY: d})

    def mark_exhausted(self, pid: str, reason: str) -> None:
        self._write(pid, exhausted=True, reason=reason)

    def mark_cooldown(self, pid: str, seconds: float) -> None:
        self._write(pid, cooldown_until=time.time() + max(1.0, min(float(seconds), 3600.0)), reason="rate_limited")

    def snapshot(self) -> dict:
        out = {}
        for pid in self._load()["providers"]:
            out[pid] = {"exhausted": self.is_exhausted(pid), "cooldown_remaining_s": round(self.cooldown_remaining(pid))}
        return out


@dataclass
class RoutePlan:
    eligible: list[ProviderSpec] = field(default_factory=list)
    skipped: list[tuple[str, str]] = field(default_factory=list)     # (provider id, reason)

    def explain(self) -> str:
        return "; ".join(f"{pid}: {why}" for pid, why in self.skipped) or "no providers configured"


class RoutedLLMClient:
    """Calls the configured providers in order under the fallback policy. Same `complete()` shape as LLMClient."""

    def __init__(self, llm_cfg: dict, specs: dict[str, ProviderSpec], order: list[str], tracker: UsageTracker,
                 state: State, fallback: dict, role: str = "generator"):
        if not order:
            raise ConfigError(f"no providers configured for the {role}")
        self.llm_cfg, self.specs, self.order = llm_cfg, specs, list(order)
        self.tracker, self.fb, self.role = tracker, dict(fallback), role
        self.pstate = ProviderStateStore(state)
        self.log = get_logger()
        self._clients: dict[tuple[str, int], LLMClient] = {}

    # ---- planning ------------------------------------------------------
    def plan(self, exclude_families: frozenset[str] | set[str] = frozenset()) -> RoutePlan:
        """Which configured providers could be used right now, and why the others could not."""
        plan = RoutePlan()
        for pid in self.order:
            spec = self.specs[pid]
            if spec.family in exclude_families:
                plan.skipped.append((pid, "same provider as the generator (not independent)"))
            elif not os.environ.get(spec.api_key_env):
                plan.skipped.append((pid, f"environment variable {spec.api_key_env} is not set"))
            elif self.pstate.is_exhausted(pid):
                plan.skipped.append((pid, "hard quota / billing limit reached today"))
            elif self.pstate.cooldown_remaining(pid) > 0:
                plan.skipped.append((pid, "cooling down after a temporary rate limit"))
            else:
                plan.eligible.append(spec)
        return plan

    # ---- public --------------------------------------------------------
    def complete(self, system: str, prompt: str, *, exclude_families: frozenset[str] | set[str] = frozenset(),
                 max_tokens: int | None = None) -> LLMResult:
        check_prompt(system, prompt, int(self.llm_cfg["max_input_chars"]))     # no request, nothing counted
        fb = self.fb
        candidates = [self.specs[i] for i in self.order if self.specs[i].family not in exclude_families]
        if not candidates:
            raise ProviderUnavailable(f"no eligible provider for the {self.role} (all configured providers are excluded)")
        start = candidates[0]
        # The preferred provider decides. A hard quota stop or a missing key there is NOT a reason to switch.
        if self.pstate.is_exhausted(start.id):
            raise ProviderUnavailable(f"provider '{start.id}' reached a hard quota / billing limit today; "
                                      f"not falling back to another provider")
        if not os.environ.get(start.api_key_env):
            raise ConfigError(f"environment variable {start.api_key_env} is not set")

        total, failures = 0, []
        for spec in candidates:
            if spec is not start and (self.pstate.is_exhausted(spec.id) or not os.environ.get(spec.api_key_env)):
                continue                                         # not a viable fallback target
            if self.pstate.cooldown_remaining(spec.id) > 0:
                if spec is start and not fb["on_temporary_rate_limit"]:
                    raise ProviderUnavailable(f"provider '{spec.id}' is cooling down after a temporary rate limit")
                failures.append(f"{spec.id}: cooling down")
                continue
            attempts = 0
            while attempts < int(fb["attempts_per_provider"]) and total < int(fb["max_total_attempts"]):
                self.tracker.check()               # GLOBAL budgets and the global quota flag: raises for every provider
                attempts, total = attempts + 1, total + 1
                try:
                    res = self._client(spec, max_tokens)._call(system, prompt)
                except ConfigError:
                    raise                                        # raised before any request was made: nothing to count
                except _RateLimited as rl:
                    self.tracker.record()
                    self._on_rate_limited(spec, rl)              # raises unless fallback is permitted
                    failures.append(f"{spec.id}: rate limited")
                    break
                except JanitorError as e:                        # HTTP 4xx and friends: counted, never a fallback case
                    self.tracker.record()
                    raise JanitorError(f"{e} (provider '{spec.id}'; not falling back)") from None
                except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                    self.tracker.record()
                    what = f"HTTP {e.status}" if isinstance(e, _ServerError) else type(e).__name__
                    if attempts < int(fb["attempts_per_provider"]) and total < int(fb["max_total_attempts"]):
                        time.sleep(min(2 ** attempts, RETRY_SLEEP_CAP_SECONDS))
                        continue
                    failures.append(f"{spec.id}: {what}")
                    if not fb["on_service_unavailable"]:
                        raise JanitorError(f"LLM request failed: {what} (provider '{spec.id}'; fallback is disabled)") from None
                    break
                except Exception as e:                           # unparsable / unexpected response: counted, no fallback
                    self.tracker.record()
                    raise JanitorError(f"LLM response from provider '{spec.id}' was invalid ({type(e).__name__}); "
                                       f"not falling back") from None
                self.tracker.record(res.prompt_tokens, res.completion_tokens)
                res.provider_id, res.model, res.provider_family = spec.id, spec.model, spec.family
                res.fallbacks = tuple(f.split(":")[0] for f in failures)
                self.log.info("llm ok role=%s provider_id=%s model=%s prompt_tokens=%s completion_tokens=%s fallbacks=%s",
                              self.role, spec.id, spec.model, res.prompt_tokens, res.completion_tokens, len(failures))
                return res
            if total >= int(fb["max_total_attempts"]):
                break
        if failures and all(f.endswith(": rate limited") or f.endswith(": cooling down") for f in failures):
            raise ProviderUnavailable("every eligible provider is temporarily rate limited: " + "; ".join(failures))
        raise JanitorError("LLM request failed on every permitted provider: " + "; ".join(failures or ["no attempt made"]))

    # ---- internals -----------------------------------------------------
    def _on_rate_limited(self, spec: ProviderSpec, rl: _RateLimited) -> None:
        """Decide what a 429 means. Returns only when falling back to the next provider is permitted."""
        if rl.status in _AUTH_STATUSES:
            raise JanitorError(f"provider '{spec.id}' rejected the request (HTTP {rl.status}); not falling back")
        if rl.hard or rl.non_temporary:
            self.pstate.mark_exhausted(spec.id, "hard_quota")
            raise ProviderUnavailable(f"provider '{spec.id}' reported a hard quota / billing / daily limit; "
                                      f"not falling back to another provider")
        if not rl.temporary:
            # Fail closed: the 429 was not clearly identified as a retryable rate limit. No fallback, no cooldown (a
            # cooldown would make later requests skip this provider and move on, which is a fallback by another name).
            raise ProviderUnavailable(f"provider '{spec.id}' returned an unclassified rate-limit / quota response; "
                                      f"treating it as non-temporary and not falling back")
        cooldown = rl.retry_after if rl.retry_after else self.fb["rate_limit_cooldown_seconds"]
        self.pstate.mark_cooldown(spec.id, cooldown)
        if not self.fb["on_temporary_rate_limit"]:
            raise ProviderUnavailable(f"provider '{spec.id}' is temporarily rate limited; fallback is disabled")

    def _client(self, spec: ProviderSpec, max_tokens: int | None) -> LLMClient:
        key = (spec.id, max_tokens or 0)
        if key not in self._clients:
            cfg = {**self.llm_cfg, "provider": spec.provider, "model": spec.model, "api_key_env": spec.api_key_env,
                   "base_url": spec.base_url, "max_retries": 1}
            if max_tokens:
                cfg["max_tokens"] = min(int(cfg["max_tokens"]), int(max_tokens))
            self._clients[key] = LLMClient(cfg, self.tracker)    # reads the key from the environment, holds no copy in config
        return self._clients[key]


def build_generator(settings: Settings, state: State, tracker: UsageTracker):
    """Single-provider LLMClient by default (unchanged); a RoutedLLMClient only when llm.routing.enabled is true."""
    llm_cfg = settings.raw["llm"]
    if not settings.routing_enabled:
        return LLMClient(llm_cfg, tracker)
    routing = llm_cfg["routing"]
    client = RoutedLLMClient(llm_cfg, settings.provider_specs, routing["order"], tracker, state, routing["fallback"])
    first = settings.provider_specs[routing["order"][0]]
    if not os.environ.get(first.api_key_env):
        raise ConfigError(f"environment variable {first.api_key_env} is not set")
    return client
