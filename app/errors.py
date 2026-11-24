class JanitorError(Exception):
    """Base class for expected, reportable failures."""


class ConfigError(JanitorError):
    pass


class SecurityError(JanitorError):
    """A security validation failed. Execution must stop."""


class ProposalError(JanitorError):
    """The LLM proposal is invalid or violates policy."""


class BudgetExceeded(JanitorError):
    """LLM request/day budget exhausted. Never fall back to another model."""


class ProviderUnavailable(BudgetExceeded):
    """One provider hit a hard quota/billing stop or a temporary rate limit and no fallback is permitted.

    A BudgetExceeded subclass so existing handlers treat it as "stop and wait", but distinguishable from a *global*
    per-run/daily budget stop, which affects every provider.
    """


class EmergencyStop(SecurityError):
    pass
