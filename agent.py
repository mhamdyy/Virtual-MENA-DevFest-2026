"""Emergency Responder Agent for Singapore Transit Disruptions.

An ADK agent designed to assist commuters with real-time transit status,
MRT schedules, emergency alternative routing, session state management,
commuter profile memory banking, and disruption fare refund calculations.
"""

from typing import Any, Dict, Optional
from google.adk.agents import Agent
from google.adk.agents.callback_context import CallbackContext
from google.adk.apps import App
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.tools.preload_memory_tool import PreloadMemoryTool

try:
    from .guardrails import sanitize_input
    from .tools import (
        calculate_commute_delay_and_fare,
        compute_alternative_route,
        get_live_incidents,
        get_mrt_schedule,
    )
except ImportError:
    from guardrails import sanitize_input
    from tools import (
        calculate_commute_delay_and_fare,
        compute_alternative_route,
        get_live_incidents,
        get_mrt_schedule,
    )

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
    user prompt text.
    """
    # Sanitize incoming user content if available
    if callback_context.user_content and getattr(callback_context.user_content, "parts", None):
        for part in callback_context.user_content.parts:
            if getattr(part, "text", None):
                part.text = sanitize_input(part.text)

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

    Ensures that prompt injection attempts are blocked with a ValueError and
    sensitive Singapore NRIC/FIN numbers are redacted in LLM request contents.
    """
    if llm_request and getattr(llm_request, "contents", None):
        for content in llm_request.contents:
            if getattr(content, "parts", None):
                # Sanitize messages from user or without explicit role
                if getattr(content, "role", "user") == "user":
                    for part in content.parts:
                        if getattr(part, "text", None):
                            part.text = sanitize_input(part.text)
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
    "sanitize_input",
]
