"""Singapore Rush Hour Transit Assistant Package.

Exposes the emergency_responder agent, app, Commuter Memory Bank,
and calculation tools for ADK Web and CLI tools.
"""

try:
    from .agent import (
        COMMUTER_MEMORY_BANK,
        CommuterMemoryBank,
        app,
        calculate_commute_delay_and_fare,
        commuter_memory_bank,
        root_agent,
    )
    from .guardrails import (
        PROMPT_INJECTION_KEYWORDS,
        check_prompt_injection,
        sanitize_input,
    )
except ImportError:
    from agent import (
        COMMUTER_MEMORY_BANK,
        CommuterMemoryBank,
        app,
        calculate_commute_delay_and_fare,
        commuter_memory_bank,
        root_agent,
    )
    from guardrails import (
        PROMPT_INJECTION_KEYWORDS,
        check_prompt_injection,
        sanitize_input,
    )

__all__ = [
    "root_agent",
    "app",
    "COMMUTER_MEMORY_BANK",
    "CommuterMemoryBank",
    "commuter_memory_bank",
    "calculate_commute_delay_and_fare",
    "sanitize_input",
    "check_prompt_injection",
    "PROMPT_INJECTION_KEYWORDS",
]
