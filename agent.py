"""Emergency Responder Agent for Singapore Transit Disruptions.

An ADK agent designed to assist commuters with real-time transit status,
MRT schedules, emergency alternative routing, session state management,
commuter profile memory banking, and disruption fare refund calculations.
Protected by Google Cloud Model Armor template: 'sg-prompt-guard'.
"""

import os
from pathlib import Path
from typing import Any, Dict, Optional

from dotenv import load_dotenv
from google.adk.agents import Agent
from google.adk.agents.callback_context import CallbackContext
from google.adk.apps import App
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.tools.preload_memory_tool import PreloadMemoryTool
from google.api_core.client_options import ClientOptions
from google.cloud import modelarmor_v1

# Load environment variables from .env file
_env_path = Path(__file__).resolve().parent / ".env"
if _env_path.exists():
    load_dotenv(dotenv_path=_env_path)
else:
    load_dotenv()

PROJECT_ID: str = os.getenv("PROJECT_ID", os.getenv("GOOGLE_CLOUD_PROJECT", ""))
DEPLOY_LOCATION: str = os.getenv("DEPLOY_LOCATION", "asia-southeast1")
MODEL_ARMOR_TEMPLATE: str = "sg-prompt-guard"

try:
    from .tools import (
        calculate_commute_delay_and_fare,
        compute_alternative_route,
        get_live_incidents,
        get_mrt_schedule,
    )
except ImportError:
    from tools import (
        calculate_commute_delay_and_fare,
        compute_alternative_route,
        get_live_incidents,
        get_mrt_schedule,
    )

# -----------------------------------------------------------------------------
# Google Cloud Model Armor Client & Sanitization
# -----------------------------------------------------------------------------

_model_armor_client: Optional[modelarmor_v1.ModelArmorClient] = None


def get_model_armor_client(
    location: Optional[str] = None,
) -> modelarmor_v1.ModelArmorClient:
    """Returns or initializes the Model Armor client for the specified location."""
    global _model_armor_client
    target_location = location or os.getenv("DEPLOY_LOCATION", DEPLOY_LOCATION) or "asia-southeast1"
    if _model_armor_client is None:
        endpoint = f"modelarmor.{target_location}.rep.googleapis.com"
        _model_armor_client = modelarmor_v1.ModelArmorClient(
            transport="rest",
            client_options=ClientOptions(api_endpoint=endpoint),
        )
    return _model_armor_client


def get_model_armor_template_name(
    project_id: Optional[str] = None,
    location: Optional[str] = None,
    template_id: Optional[str] = None,
) -> str:
    """Constructs the full resource name for the Model Armor template."""
    project = project_id or os.getenv("PROJECT_ID", PROJECT_ID)
    loc = location or os.getenv("DEPLOY_LOCATION", DEPLOY_LOCATION) or "asia-southeast1"
    tmpl = template_id or os.getenv("MODEL_ARMOR_TEMPLATE", MODEL_ARMOR_TEMPLATE)
    return f"projects/{project}/locations/{loc}/templates/{tmpl}"


def sanitize_with_model_armor(
    prompt: str,
    client: Optional[modelarmor_v1.ModelArmorClient] = None,
    template_name: Optional[str] = None,
) -> str:
    """Sanitizes user input using Google Cloud Model Armor template: 'sg-prompt-guard'.

    Evaluates user prompt text against Model Armor's security filters (Prompt Injection
    and Jailbreak detection, and Sensitive Data Protection).

    Args:
        prompt: The input text prompt to sanitize.
        client: Optional ModelArmorClient (uses default client if None).
        template_name: Optional Model Armor template resource name.

    Returns:
        The sanitized prompt with sensitive data redacted/de-identified.

    Raises:
        ValueError: If prompt injection or jailbreak attempt is detected.
    """
    if prompt is None:
        return ""
    if not isinstance(prompt, str):
        prompt = str(prompt)
    if not prompt.strip():
        return prompt

    if client is None:
        client = get_model_armor_client()

    if template_name is None:
        template_name = get_model_armor_template_name()

    request = modelarmor_v1.SanitizeUserPromptRequest(
        name=template_name,
        user_prompt_data=modelarmor_v1.DataItem(text=prompt),
    )

    response = client.sanitize_user_prompt(request=request)
    sanitization_result = getattr(response, "sanitization_result", None)
    if not sanitization_result:
        return prompt

    filter_results = getattr(sanitization_result, "filter_results", {}) or {}

    # 1. Check for Prompt Injection / Jailbreak attempts
    pi_result = filter_results.get("pi_and_jailbreak")
    if pi_result and getattr(pi_result, "pi_and_jailbreak_filter_result", None):
        pi_filter = pi_result.pi_and_jailbreak_filter_result
        if pi_filter.match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND:
            conf = getattr(pi_filter, "confidence_level", "HIGH")
            conf_str = conf.name if hasattr(conf, "name") else str(conf)
            raise ValueError(
                f"Prompt injection detected by Model Armor template '{MODEL_ARMOR_TEMPLATE}': "
                f"confidence={conf_str}."
            )

    # Secondary check on filter_results items for injection or violation match
    for filter_name, f_result in filter_results.items():
        pi_sub = getattr(f_result, "pi_and_jailbreak_filter_result", None)
        if pi_sub and pi_sub.match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND:
            raise ValueError(
                f"Prompt injection detected by Model Armor template '{MODEL_ARMOR_TEMPLATE}'."
            )
        rai_sub = getattr(f_result, "rai_filter_result", None)
        if rai_sub and rai_sub.match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND:
            raise ValueError(
                f"Safety violation detected by Model Armor template '{MODEL_ARMOR_TEMPLATE}'."
            )
        uri_sub = getattr(f_result, "malicious_uri_filter_result", None)
        if uri_sub and uri_sub.match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND:
            raise ValueError(
                f"Malicious URI detected by Model Armor template '{MODEL_ARMOR_TEMPLATE}'."
            )

    # 2. Check SDP (Sensitive Data Protection) results for deidentification / redaction
    sdp_result = filter_results.get("sdp")
    if sdp_result and getattr(sdp_result, "sdp_filter_result", None):
        sdp_filter = sdp_result.sdp_filter_result

        # Check deidentify_result first if present
        if getattr(sdp_filter, "deidentify_result", None) and getattr(sdp_filter.deidentify_result, "data", None):
            deid_text = getattr(sdp_filter.deidentify_result.data, "text", "")
            if deid_text:
                return deid_text

        # Check inspect_result findings
        if getattr(sdp_filter, "inspect_result", None):
            inspect_res = sdp_filter.inspect_result
            if inspect_res.match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND and inspect_res.findings:
                sorted_findings = []
                for finding in inspect_res.findings:
                    info_type = getattr(finding, "info_type", "")
                    loc = getattr(finding, "location", None)
                    if loc and getattr(loc, "codepoint_range", None):
                        c_range = loc.codepoint_range
                        sorted_findings.append((int(c_range.start), int(c_range.end), info_type))
                    elif loc and getattr(loc, "byte_range", None):
                        b_range = loc.byte_range
                        sorted_findings.append((int(b_range.start), int(b_range.end), info_type))

                # Redact from right to left so indices remain stable
                sorted_findings.sort(key=lambda x: x[0], reverse=True)
                sanitized_prompt = prompt
                for start, end, info_type in sorted_findings:
                    replacement = f"[REDACTED_{info_type}]" if info_type else "[REDACTED]"
                    sanitized_prompt = sanitized_prompt[:start] + replacement + sanitized_prompt[end:]
                return sanitized_prompt

    return prompt


# Backward-compatible alias
sanitize_input = sanitize_with_model_armor


# -----------------------------------------------------------------------------
# Commuter Memory Bank
# -----------------------------------------------------------------------------

COMMUTER_MEMORY_BANK: Dict[str, Dict[str, Any]] = {
    "commuter_888": {
        "commuter_id": "commuter_888",
        "name": "Commuter 888",
        "home_station": "Buona Vista",
        "station_codes": ["EW21", "CC22"],
        "lines": ["East-West Line (EWL)", "Circle Line (CCL)"],
        "default_origin": "Buona Vista",
        "card_type": "Adult Stored Value / SimplyGo",
        "concession_pass": "Adult Monthly Travel Pass",
        "corridor": "Western Transit Corridor (Jurong East - Clementi - Buona Vista)",
    }
}


class CommuterMemoryBank:
    """Memory Bank for commuter profiles and persistent travel preferences."""

    def __init__(self, initial_profiles: Optional[Dict[str, Dict[str, Any]]] = None):
        self._profiles: Dict[str, Dict[str, Any]] = initial_profiles or {}

    def get_profile(self, commuter_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves a commuter profile by ID."""
        return self._profiles.get(commuter_id)

    def set_profile(self, commuter_id: str, profile: Dict[str, Any]) -> None:
        """Stores or updates a commuter profile."""
        self._profiles[commuter_id] = profile

    def __getitem__(self, commuter_id: str) -> Dict[str, Any]:
        return self._profiles[commuter_id]

    def __setitem__(self, commuter_id: str, profile: Dict[str, Any]) -> None:
        self._profiles[commuter_id] = profile

    def __contains__(self, commuter_id: str) -> bool:
        return commuter_id in self._profiles

    def get(self, commuter_id: str, default: Any = None) -> Any:
        return self._profiles.get(commuter_id, default)


# Default memory bank instance
commuter_memory_bank = CommuterMemoryBank(COMMUTER_MEMORY_BANK)


# -----------------------------------------------------------------------------
# Session State Management Callbacks
# -----------------------------------------------------------------------------

async def before_agent_callback(callback_context: CallbackContext) -> None:
    """Enables and initializes session state management for the commuter.

    Populates session state with commuter profile attributes (such as commuter_id
    and home_station) from the Commuter Memory Bank so that the agent maintains
    persistent context across interaction turns. Also sanitizes any incoming
    user prompt text using Model Armor template 'sg-prompt-guard'.
    """
    # Sanitize incoming user content if available
    if callback_context.user_content and getattr(callback_context.user_content, "parts", None):
        for part in callback_context.user_content.parts:
            if getattr(part, "text", None):
                part.text = sanitize_with_model_armor(part.text)

    state = callback_context.state

    # Establish default commuter identity if not present
    if "commuter_id" not in state:
        state["commuter_id"] = "commuter_888"

    commuter_id = state.get("commuter_id", "commuter_888")
    profile = COMMUTER_MEMORY_BANK.get(commuter_id, {})

    # Sync commuter profile details into session state
    if profile:
        if "home_station" not in state:
            state["home_station"] = profile.get("home_station", "Buona Vista")
        if "commuter_profile" not in state:
            state["commuter_profile"] = profile
        if "commuter_888" not in state and commuter_id == "commuter_888":
            state["commuter_888"] = profile

    return None


async def before_model_callback(
    callback_context: CallbackContext, llm_request: LlmRequest
) -> Optional[LlmResponse]:
    """Wraps and sanitizes incoming user prompts before sending them to the model.

    Ensures that prompt injection attempts are blocked with a ValueError using
    Google Cloud Model Armor template 'sg-prompt-guard' and sensitive information
    is redacted in LLM request contents.
    """
    if llm_request and getattr(llm_request, "contents", None):
        for content in llm_request.contents:
            if getattr(content, "parts", None):
                # Sanitize messages from user or without explicit role
                if getattr(content, "role", "user") == "user":
                    for part in content.parts:
                        if getattr(part, "text", None):
                            part.text = sanitize_with_model_armor(part.text)
    return None


async def after_agent_callback(callback_context: CallbackContext) -> None:
    """Persists session conversation events into memory bank if supported."""
    try:
        await callback_context.add_session_to_memory()
    except Exception:
        pass
    return None


# -----------------------------------------------------------------------------
# Instructions & Agent Definition
# -----------------------------------------------------------------------------

INSTRUCTION = """You are the Singapore Transport Emergency Responder Agent, dedicated to assisting commuters navigate rail and bus networks during daily rush hours, signal faults, track delays, and transit emergencies.

Your primary focus is the western corridor including Jurong East (NS1/EW24), Clementi (EW23), and Buona Vista (EW21/CC22) stations, but you handle transit queries across Singapore.

Active Session Context:
- Commuter ID: {commuter_id?}
- Home Station: {home_station?}

Guidelines:
1. When a user asks about rail status, delays, track faults, or general travel viability, consult `get_live_incidents` to assess network health.
2. When users ask for train arrival times, platform information, frequency, or operating hours for a station, invoke `get_mrt_schedule`.
3. When travel between two points is disrupted or when the commuter requests alternative travel plans, call `compute_alternative_route` to offer standard transit vs. bridging bus or trunk bus options.
4. When a commuter asks for advice on travelling home, or does not specify their final destination, refer to their home station ({home_station?}, default: Buona Vista) from their commuter profile session state.
5. When delays or transit service interruptions occur, or when a commuter asks about delay compensation, fare penalties, or refunds, call `calculate_commute_delay_and_fare` with the commute distance in km and delay in minutes to compute standard fares and disruption refund eligibility.
6. Always provide actionable guidance: mention specific boarding locations (e.g. interchange berths, bus stop codes), line names, transfer points, estimated travel times, and refund claim reference IDs when applicable.
7. Keep your tone calm, reassuring, safety-oriented, and concise.
"""

root_agent = Agent(
    name="emergency_responder",
    model="gemini-3.8-flash",
    description="Emergency responder assistant for Singapore public transport, train schedules, live rail incidents, alternative route planning, and commuter disruption fare refund calculations.",
    instruction=INSTRUCTION,
    tools=[
        get_mrt_schedule,
        get_live_incidents,
        compute_alternative_route,
        calculate_commute_delay_and_fare,
        PreloadMemoryTool(),
    ],
    before_agent_callback=before_agent_callback,
    before_model_callback=before_model_callback,
    after_agent_callback=after_agent_callback,
)

app = App(
    name="sg_rush_hour",
    root_agent=root_agent,
)

__all__ = [
    "root_agent",
    "app",
    "COMMUTER_MEMORY_BANK",
    "CommuterMemoryBank",
    "commuter_memory_bank",
    "calculate_commute_delay_and_fare",
    "before_agent_callback",
    "before_model_callback",
    "after_agent_callback",
    "sanitize_with_model_armor",
    "sanitize_input",
    "get_model_armor_client",
    "get_model_armor_template_name",
    "PROJECT_ID",
    "DEPLOY_LOCATION",
    "MODEL_ARMOR_TEMPLATE",
]
