"""Emergency Responder Agent for Singapore Transit Disruptions.

An ADK agent designed to assist commuters with real-time transit status,
MRT schedules, and emergency alternative routing across Singapore's transport network.
"""

from google.adk.agents import Agent
from google.adk.apps import App

try:
    from .tools import (
        compute_alternative_route,
        get_live_incidents,
        get_mrt_schedule,
    )
except ImportError:
    from tools import (
        compute_alternative_route,
        get_live_incidents,
        get_mrt_schedule,
    )

INSTRUCTION = """You are the Singapore Transport Emergency Responder Agent, dedicated to assisting commuters navigate rail and bus networks during daily rush hours, signal faults, track delays, and transit emergencies.

Your primary focus is the western corridor including Jurong East (NS1/EW24), Clementi (EW23), and Buona Vista (EW21/CC22) stations, but you handle transit queries across Singapore.

Guidelines:
1. When a user asks about rail status, delays, track faults, or general travel viability, consult `get_live_incidents` to assess network health.
2. When users ask for train arrival times, platform information, frequency, or operating hours for a station, invoke `get_mrt_schedule`.
3. When travel between two points is disrupted or when the commuter requests alternative travel plans, call `compute_alternative_route` to offer standard transit vs. bridging bus or trunk bus options.
4. Always provide actionable guidance: mention specific boarding locations (e.g. interchange berths, bus stop codes), line names, transfer points, and estimated travel times.
5. Keep your tone calm, reassuring, safety-oriented, and concise.
"""

root_agent = Agent(
    name="emergency_responder",
    model="gemini-3.8-flash",
    description="Emergency responder assistant for Singapore public transport, train schedules, live rail incidents, and alternative route planning.",
    instruction=INSTRUCTION,
    tools=[
        get_mrt_schedule,
        get_live_incidents,
        compute_alternative_route,
    ],
)

app = App(
    name="sg_rush_hour",
    root_agent=root_agent,
)

__all__ = ["root_agent", "app"]
