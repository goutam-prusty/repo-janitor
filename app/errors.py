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


class EmergencyStop(SecurityError):
    pass
