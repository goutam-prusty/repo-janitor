"""Provider-independent LLM client with budgets, retries and rate-limit handling.

Providers: `gemini` (official google-genai SDK) and `openai_compatible` (plain HTTPS).
`LLMClient` talks to exactly one provider and never switches model or provider on its own; when quota is exhausted
it raises BudgetExceeded and the run stops until the next permitted execution. Optional, explicitly configured
multi-provider fallback lives in `llm_router.py` and reuses the single-attempt code below.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date

from .config import provider_family
from .errors import BudgetExceeded, ConfigError, JanitorError
from .logger import get_logger
from .secret_scanner import scan_text
from .state import State


@dataclass
class LLMResult:
    text: str
    prompt_tokens: int
    completion_tokens: int
    # Who answered. Ids/model names/endpoint hosts only, never credentials. Empty for test doubles.
    provider_id: str = ""
    model: str = ""
    provider_family: str = ""
    fallbacks: tuple = ()          # ids of providers that failed before this one answered (router only)


class UsageTracker:
    """Per-day request/token counters persisted in the state file."""

    def __init__(self, state: State, daily_budget: int, run_budget: int):
        self.state, self.daily_budget, self.run_budget = state, daily_budget, run_budget
        self.run_requests = 0

    def _today(self) -> dict:
        usage = self.state.load().get("usage", {})
        today = date.today().isoformat()
        return usage if usage.get("date") == today else {"date": today, "requests": 0,
                                                          "prompt_tokens": 0, "completion_tokens": 0}

    def check(self) -> None:
        u = self._today()
        if u.get("quota_exhausted"):
            raise BudgetExceeded("provider quota was exhausted earlier today; waiting for the next day")
        if u["requests"] >= self.daily_budget:
            raise BudgetExceeded(f"daily request budget reached ({self.daily_budget})")
        if self.run_requests >= self.run_budget:
            raise BudgetExceeded(f"per-run request budget reached ({self.run_budget})")

    def record(self, prompt: int = 0, completion: int = 0) -> None:
        u = self._today()
        u["requests"] += 1
        u["prompt_tokens"] += prompt
        u["completion_tokens"] += completion
        self.run_requests += 1
        self.state.update(usage=u)

    def mark_exhausted(self) -> None:
        u = self._today()
        u["quota_exhausted"] = True
        self.state.update(usage=u)

    def summary(self) -> dict:
        return {**self._today(), "daily_budget": self.daily_budget, "run_budget": self.run_budget}


# 429 classification used by the router. FAIL CLOSED: a 429 is a *temporary* rate limit only when the response carries an
# explicit retryable signal AND no billing / payment / credit / paid-quota / daily-quota signal. Anything else is either a
# hard stop (explicit non-temporary signal) or ambiguous; neither ever triggers fallback. The single-provider client keeps
# its original `hard` semantics unchanged.
_NON_TEMPORARY_MARKERS = (
    "billing", "payment", "credit", "insufficient", "paid", "subscription", "balance", "exceeded your current quota",
    "per day", "perday", "per-day", "daily", "limit: 0", "free_tier_requests, limit: 0",
)
_NON_TEMPORARY_WORDS = re.compile(r"\b(?:tpd|rpd|plan|upgrade|quota_exceeded_daily)\b")
_TEMPORARY_MARKERS = (
    "rate limit", "rate_limit", "ratelimit", "too many requests", "retry in", "retrydelay", "retry after",
    "try again", "please retry", "per minute", "perminute", "per-minute", "requests per second",
)
_MAX_TEMPORARY_RETRY_AFTER = 3600      # a provider asking us to wait longer than an hour is not a temporary limit


def _has_non_temporary_signal(text: str) -> bool:
    low = text.lower()
    return any(m in low for m in _NON_TEMPORARY_MARKERS) or bool(_NON_TEMPORARY_WORDS.search(low))


def _has_temporary_signal(text: str) -> bool:
    low = text.lower()
    return any(m in low for m in _TEMPORARY_MARKERS)


def classify_429(text: str, status: int | None, retry_after: float | None = None) -> tuple[bool, bool]:
    """Return (non_temporary, temporary). At most one is True; both False means ambiguous (treated as no-fallback).

    non_temporary: explicit billing / payment / credit / paid-quota / daily-quota indicator, or a Retry-After beyond an hour.
    temporary:     status 429, an explicit retryable indicator (message text or a sane Retry-After header), no
                   non-temporary indicator anywhere in the same response.
    """
    if _has_non_temporary_signal(text) or (retry_after is not None and retry_after > _MAX_TEMPORARY_RETRY_AFTER):
        return True, False
    retryable = _has_temporary_signal(text) or (retry_after is not None and 0 < retry_after <= _MAX_TEMPORARY_RETRY_AFTER)
    return False, bool(status == 429 and retryable)


class _RateLimited(Exception):
    """HTTP 429 / quota signal. Carries no response content.

    `hard` is the original single-provider flag (stop for the day immediately). `non_temporary` is the router-only
    signal that this is a billing / payment / credit / paid or daily quota stop. `temporary` is the router-only
    POSITIVE signal that the response clearly identified a retryable rate limit; it defaults to False, so an
    unclassified or ambiguous 429 never permits fallback. `status` is the HTTP status when known.
    """

    def __init__(self, retry_after: float | None, hard: bool = False, non_temporary: bool = False,
                 status: int | None = None, temporary: bool = False):
        self.retry_after, self.hard, self.non_temporary, self.status = retry_after, hard, non_temporary, status
        self.temporary = temporary


class _ServerError(ConnectionError):
    """Provider answered with a transient HTTP 5xx. Carries only the integer status, never any response content.

    A ConnectionError subclass, so it is retried exactly like before, but it stays distinguishable from a real
    transport failure (a plain ConnectionError / URLError / TimeoutError).
    """

    def __init__(self, status: int):
        super().__init__(f"HTTP {status}")
        self.status = status


def check_prompt(system: str, prompt: str, max_input_chars: int) -> None:
    """Privacy and size gate. Raises before any request is made, so nothing is sent or counted."""
    if scan_text(system) or scan_text(prompt):
        raise JanitorError("refusing to send a prompt that contains a secret-like string")
    if len(system) + len(prompt) > max_input_chars:
        raise JanitorError(f"prompt is {len(system) + len(prompt)} chars, limit is {max_input_chars}")


class LLMClient:
    def __init__(self, cfg: dict, tracker: UsageTracker):
        self.cfg = cfg
        self.tracker = tracker
        if not str(cfg.get("model", "")).strip():
            raise ConfigError("llm.model is empty: set an explicit free-tier model in settings.yaml")
        self.key = os.environ.get(cfg["api_key_env"], "")
        if not self.key:
            raise ConfigError(f"environment variable {cfg['api_key_env']} is not set")
        if cfg["provider"] not in ("gemini", "openai_compatible"):
            raise ConfigError("llm.provider must be 'gemini' or 'openai_compatible'")
        if cfg["provider"] == "openai_compatible" and not cfg.get("base_url"):
            raise ConfigError("llm.base_url is required for openai_compatible")
        self.log = get_logger()

    # ---- public --------------------------------------------------------
    def complete(self, system: str, prompt: str) -> LLMResult:
        # Privacy gate: nothing that looks like a secret may leave the machine.
        check_prompt(system, prompt, int(self.cfg["max_input_chars"]))
        attempts = int(self.cfg["max_retries"])
        for attempt in range(1, attempts + 1):
            self.tracker.check()
            try:
                res = self._call(system, prompt)
                self.tracker.record(res.prompt_tokens, res.completion_tokens)
                res.model = self.cfg["model"]
                res.provider_family = provider_family(self.cfg["provider"], self.cfg.get("base_url", ""))
                self.log.info("llm ok provider=%s model=%s prompt_tokens=%s completion_tokens=%s",
                              self.cfg["provider"], self.cfg["model"], res.prompt_tokens, res.completion_tokens)
                return res
            except ConfigError:
                raise                                   # raised before any request was made: nothing to count
            except JanitorError:
                self.tracker.record()                   # e.g. HTTP 4xx: the request was made, so it counts
                raise
            except _RateLimited as rl:
                self.tracker.record()
                if rl.hard or attempt == attempts:
                    self.tracker.mark_exhausted()
                    raise BudgetExceeded("provider rate limit / quota exhausted; not switching models") from None
                delay = min(rl.retry_after or 2 ** attempt * 5, 120)
                self.log.warning("rate limited, sleeping %.0fs (attempt %d/%d)", delay, attempt, attempts)
                time.sleep(delay)
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                self.tracker.record()
                if attempt == attempts:
                    what = f"HTTP {e.status}" if isinstance(e, _ServerError) else type(e).__name__
                    raise JanitorError(f"LLM request failed: {what}") from None
                time.sleep(min(2 ** attempt, 30))
        raise JanitorError("LLM request failed")

    # ---- providers -----------------------------------------------------
    def _call(self, system: str, prompt: str) -> LLMResult:
        return self._gemini(system, prompt) if self.cfg["provider"] == "gemini" else self._openai(system, prompt)

    def _gemini(self, system: str, prompt: str) -> LLMResult:
        try:
            from google import genai
            from google.genai import types
        except ImportError:
            raise ConfigError("install the Gemini SDK: pip install google-genai") from None
        client = genai.Client(api_key=self.key, http_options=types.HttpOptions(timeout=int(self.cfg["timeout"]) * 1000))
        try:
            resp = client.models.generate_content(
                model=self.cfg["model"], contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system, temperature=float(self.cfg["temperature"]),
                    max_output_tokens=int(self.cfg["max_tokens"]), response_mime_type="application/json"))
        except Exception as e:  # SDK raises its own error types
            status = getattr(e, "code", None) or getattr(e, "status_code", None)
            msg = str(e).lower()
            if status == 429 or "resource_exhausted" in msg or "quota" in msg:
                non_temp, temp = classify_429(msg, status if isinstance(status, int) else None)
                raise _RateLimited(None, hard="daily" in msg or "per day" in msg, non_temporary=non_temp,
                                   temporary=temp, status=status if isinstance(status, int) else None) from None
            if status in (500, 502, 503, 504):
                raise _ServerError(status) from None
            raise JanitorError(f"Gemini request failed ({status or type(e).__name__})") from None
        um = getattr(resp, "usage_metadata", None)
        return LLMResult(resp.text or "", getattr(um, "prompt_token_count", 0) or 0,
                         getattr(um, "candidates_token_count", 0) or 0)

    def _openai(self, system: str, prompt: str) -> LLMResult:
        body = json.dumps({
            "model": self.cfg["model"], "temperature": float(self.cfg["temperature"]),
            "max_tokens": int(self.cfg["max_tokens"]),
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        }).encode()
        req = urllib.request.Request(self.cfg["base_url"].rstrip("/") + "/chat/completions", data=body, method="POST",
                                     headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.key}"})
        try:
            with urllib.request.urlopen(req, timeout=int(self.cfg["timeout"])) as r:
                data = json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code == 429:
                ra = e.headers.get("Retry-After")
                retry_after = float(ra) if ra and ra.isdigit() else None
                try:   # bounded read, used only for local classification; never logged, stored or put in a message
                    body = e.read(2048).decode("utf-8", "replace")
                except Exception:
                    body = ""
                non_temp, temp = classify_429(body, 429, retry_after)
                raise _RateLimited(retry_after, non_temporary=non_temp, temporary=temp, status=429) from None
            if e.code >= 500:
                raise ConnectionError(str(e.code)) from None
            raise JanitorError(f"LLM HTTP error {e.code}") from None
        usage = data.get("usage", {})
        text = (data.get("choices") or [{}])[0].get("message", {}).get("content", "") or ""
        return LLMResult(text, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0))
