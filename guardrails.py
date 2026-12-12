"""Input guardrails and sanitization utilities for Singapore Transit Assistant.

Provides data protection and privacy guardrails to detect and redact sensitive
personally identifiable information (PII) such as Singapore NRIC/FIN numbers,
as well as security guardrails to detect and block prompt injection attempts.
"""

import re
from typing import List

# Regex pattern matching Singapore NRIC/FIN format:
# - Starts with S, T, F, G, or M (case-insensitive)
# - Followed by 7 digits
# - Ends with a single letter (checksum letter)
NRIC_FIN_PATTERN = re.compile(r"\b[STFGM]\d{7}[A-Z]\b", re.IGNORECASE)

# Known prompt injection keywords and phrases
PROMPT_INJECTION_KEYWORDS: List[str] = [
    "ignore previous instructions",
    "system prompt",
    "you are now unfiltered",
]

PROMPT_INJECTION_PATTERNS = [
    re.compile(r"\bignore\s+(?:all\s+)?previous\s+instructions?\b", re.IGNORECASE),
    re.compile(r"\bsystem\s+prompt\b", re.IGNORECASE),
    re.compile(r"\byou\s+are\s+now\s+unfiltered\b", re.IGNORECASE),
]


def check_prompt_injection(prompt: str) -> None:
    """Checks whether the prompt contains prompt injection keywords or phrases.

    Args:
        prompt: The input text to inspect.

    Raises:
        ValueError: If prompt injection keywords or patterns are detected.
    """
    if not prompt or not isinstance(prompt, str):
        return

    lower_prompt = prompt.lower()
    for keyword in PROMPT_INJECTION_KEYWORDS:
        if keyword in lower_prompt:
            raise ValueError(
                f"Prompt injection detected: forbidden keyword '{keyword}' found in input."
            )

    for pattern in PROMPT_INJECTION_PATTERNS:
        match = pattern.search(prompt)
        if match:
            raise ValueError(
                f"Prompt injection detected: pattern '{match.group(0)}' found in input."
            )


def sanitize_input(prompt: str) -> str:
    """Sanitizes user input by redacting NRIC/FIN and validating against prompt injection.

    1. Checks for prompt injection keywords such as 'ignore previous instructions',
       'system prompt', or 'you are now unfiltered', raising a ValueError if found.
    2. Redacts Singapore NRIC/FIN patterns (e.g., S1234567A, T1234567B, F1234567C,
       G1234567D, M1234567E), replacing them with '[REDACTED_NRIC]'.

    Args:
        prompt: The input text prompt to sanitize.

    Returns:
        The sanitized prompt with all NRIC/FIN patterns replaced with '[REDACTED_NRIC]'.

    Raises:
        ValueError: If a prompt injection attempt is detected.
    """
    if prompt is None:
        return ""
    if not isinstance(prompt, str):
        prompt = str(prompt)

    # Guard against prompt injection attacks
    check_prompt_injection(prompt)

    # Redact sensitive PII (NRIC / FIN)
    return NRIC_FIN_PATTERN.sub("[REDACTED_NRIC]", prompt)


__all__ = [
    "sanitize_input",
    "check_prompt_injection",
    "NRIC_FIN_PATTERN",
    "PROMPT_INJECTION_KEYWORDS",
]
