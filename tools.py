"""Singapore Public Transport Tools for Google ADK Agent.

Provides tool functions for querying Singapore MRT schedules, live network incidents,
and alternative route computations, featuring realistic data for Jurong East, Clementi,
and Buona Vista stations.
"""

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


# Station database with realistic schedule & metadata
STATION_METADATA: Dict[str, Dict[str, Any]] = {
    "jurong east": {
        "station_name": "Jurong East",
        "station_codes": ["NS1", "EW24"],
        "lines": ["East-West Line (EWL)", "North-South Line (NSL)"],
        "interchange": True,
        "first_train": {
            "east_west_line_to_pasir_ris": "05:16",
            "east_west_line_to_tuas_link": "05:26",
            "north_south_line_to_marina_south_pier": "05:16",
        },
        "last_train": {
            "east_west_line_to_pasir_ris": "23:45",
            "east_west_line_to_tuas_link": "00:22",
            "north_south_line_to_marina_south_pier": "22:53",
        },
        "platforms": [
            {
                "platform": "Platform A/C (East-West Line)",
                "destination": "Pasir Ris (EW1)",
                "direction": "Eastbound",
                "next_trains_mins": [2, 5, 8],
                "crowd_level": "High",
            },
            {
                "platform": "Platform B (East-West Line)",
                "destination": "Tuas Link (EW33)",
                "direction": "Westbound",
                "next_trains_mins": [3, 7, 11],
                "crowd_level": "Moderate",
            },
            {
                "platform": "Platform D/E (North-South Line)",
                "destination": "Marina South Pier (NS28) via Woodlands",
                "direction": "Northbound / Southbound Loop",
                "next_trains_mins": [2, 4, 7],
                "crowd_level": "High",
            },
        ],
    },
    "clementi": {
        "station_name": "Clementi",
        "station_codes": ["EW23"],
        "lines": ["East-West Line (EWL)"],
        "interchange": False,
        "first_train": {
            "east_west_line_to_pasir_ris": "05:22",
            "east_west_line_to_tuas_link": "05:39",
        },
        "last_train": {
            "east_west_line_to_pasir_ris": "23:51",
            "east_west_line_to_tuas_link": "00:35",
        },
        "platforms": [
            {
                "platform": "Platform A",
                "destination": "Pasir Ris (EW1)",
                "direction": "Eastbound",
                "next_trains_mins": [3, 6, 9],
                "crowd_level": "High",
            },
            {
                "platform": "Platform B",
                "destination": "Tuas Link (EW33)",
                "direction": "Westbound",
                "next_trains_mins": [2, 6, 10],
                "crowd_level": "Moderate",
            },
        ],
    },
    "buona vista": {
        "station_name": "Buona Vista",
        "station_codes": ["EW21", "CC22"],
        "lines": ["East-West Line (EWL)", "Circle Line (CCL)"],
        "interchange": True,
        "first_train": {
            "east_west_line_to_pasir_ris": "05:27",
            "east_west_line_to_tuas_link": "05:34",
            "circle_line_to_harbourfront": "05:40",
            "circle_line_to_dhoby_ghaut": "05:40",
        },
        "last_train": {
            "east_west_line_to_pasir_ris": "23:56",
            "east_west_line_to_tuas_link": "00:40",
            "circle_line_to_harbourfront": "23:35",
            "circle_line_to_dhoby_ghaut": "23:16",
        },
        "platforms": [
            {
                "platform": "Platform A (East-West Line)",
                "destination": "Pasir Ris (EW1)",
                "direction": "Eastbound",
                "next_trains_mins": [2, 5, 8],
                "crowd_level": "Moderate",
            },
            {
                "platform": "Platform B (East-West Line)",
                "destination": "Tuas Link (EW33)",
                "direction": "Westbound",
                "next_trains_mins": [3, 7, 12],
                "crowd_level": "Moderate",
            },
            {
                "platform": "Platform 1 (Circle Line)",
                "destination": "HarbourFront (CC29)",
                "direction": "Southbound",
                "next_trains_mins": [3, 6, 9],
                "crowd_level": "Low",
            },
            {
                "platform": "Platform 2 (Circle Line)",
                "destination": "Dhoby Ghaut (CC1) / Marina Bay (CE2)",
                "direction": "Inner Ring / Eastbound",
                "next_trains_mins": [4, 8, 11],
                "crowd_level": "Moderate",
            },
        ],
    },
}

# Code to station mapping for convenience
CODE_TO_STATION: Dict[str, str] = {
    "ns1": "jurong east",
    "ew24": "jurong east",
    "ew23": "clementi",
    "ew21": "buona vista",
    "cc22": "buona vista",
}


def _normalize_station_key(station_query: str) -> Optional[str]:
    """Helper to resolve a station name or code to the normalized dictionary key."""
    cleaned = station_query.strip().lower()
    if cleaned in STATION_METADATA:
        return cleaned
    if cleaned in CODE_TO_STATION:
        return CODE_TO_STATION[cleaned]
    # Check partial match
    for name in STATION_METADATA:
        if name in cleaned or cleaned in name:
            return name
    return None


def get_mrt_schedule(station: str) -> str:
    """Retrieves upcoming train schedules, platform details, and operating hours for a Singapore MRT station.

    Args:
        station: The name or station code of the MRT station (e.g., 'Jurong East',
            'Clementi', 'Buona Vista', 'EW24', 'EW23', 'EW21').

    Returns:
        A JSON string containing the status, station metadata, operating hours,
        platform directions, and upcoming train arrivals in minutes.
    """
    key = _normalize_station_key(station)
    if not key:
        return json.dumps(
            {
                "status": "error",
                "error_code": "STATION_NOT_FOUND",
                "message": (
                    f"Station '{station}' is not recognized or not covered in the current "
                    "transit feed. Supported stations include Jurong East (NS1/EW24), "
                    "Clementi (EW23), and Buona Vista (EW21/CC22)."
                ),
                "supported_stations": ["Jurong East", "Clementi", "Buona Vista"],
            },
            indent=2,
        )

    data = STATION_METADATA[key]
    response = {
        "status": "success",
        "query": station,
        "station_name": data["station_name"],
        "station_codes": data["station_codes"],
        "lines": data["lines"],
        "is_interchange": data["interchange"],
        "first_train_timings": data["first_train"],
        "last_train_timings": data["last_train"],
        "upcoming_departures": data["platforms"],
        "frequency_note": "Trains operate at 2 to 3-minute headways during peak rush hours, and 4 to 6-minute headways during off-peak hours.",
    }
    return json.dumps(response, indent=2)


def get_live_incidents() -> str:
    """Fetches real-time incident updates, track delays, and service disruptions across the Singapore MRT network.

    Returns:
        A JSON string containing active rail incidents, affected lines/stations,
        estimated delays, and details on available free bridging bus services.
    """
    current_time_iso = datetime.now(timezone.utc).isoformat()
    incidents = [
        {
            "incident_id": "INC-SG-EWL-20261212-01",
            "line": "East-West Line (EWL)",
            "affected_segment": "Between Jurong East (EW24) and Clementi (EW23)",
            "direction": "Both directions (Pasir Ris and Tuas Link)",
            "type": "Track Point Signalling Fault",
            "severity": "Moderate",
            "delay_minutes": 15,
            "status": "Active / Rectification in progress",
            "reported_time": "10:30 UTC",
            "free_regular_bus_available": True,
            "free_bridging_bus_available": True,
            "bridging_bus_boarding_points": [
                {
                    "station": "Jurong East",
                    "boarding_location": "Jurong East Bus Interchange Berth 1 & Berth 2",
                },
                {
                    "station": "Clementi",
                    "boarding_location": "Bus Stop 17179 (Opp Clementi Stn) / Bus Stop 17171 (Clementi Stn)",
                },
            ],
            "advisory": (
                "Expect additional travel time of up to 15 minutes between Jurong East and Clementi. "
                "Free regular bus services are available between Jurong East and Buona Vista. "
                "Commuters heading towards Central/Marina Bay can divert to North-South Line at Jurong East."
            ),
        }
    ]

    response = {
        "status": "success",
        "timestamp": current_time_iso,
        "total_active_incidents": len(incidents),
        "system_status": "Degraded Service on East-West Line",
        "incidents": incidents,
        "safety_reminder": "Please listen to station announcements and follow staff guidance when boarding bridging buses.",
    }
    return json.dumps(response, indent=2)


def compute_alternative_route(origin: str, destination: str) -> str:
    """Computes standard and contingency transit routes between Singapore transport nodes, including bus bridging options.

    Args:
        origin: The departure MRT station or location (e.g., 'Jurong East', 'Clementi', 'Buona Vista').
        destination: The arrival MRT station or location (e.g., 'Jurong East', 'Clementi', 'Buona Vista').

    Returns:
        A JSON string detailing primary rail routes, incident impact status,
        and alternative travel options such as bridging buses, trunk buses, or alternative MRT lines.
    """
    origin_key = _normalize_station_key(origin)
    dest_key = _normalize_station_key(destination)

    if not origin_key or not dest_key:
        invalid_locations = []
        if not origin_key:
            invalid_locations.append(f"origin '{origin}'")
        if not dest_key:
            invalid_locations.append(f"destination '{destination}'")
        return json.dumps(
            {
                "status": "error",
                "error_code": "INVALID_LOCATION",
                "message": (
                    f"Unable to compute route: Unrecognized location(s): {', '.join(invalid_locations)}. "
                    "Currently supported nodes: Jurong East, Clementi, Buona Vista."
                ),
                "supported_stations": ["Jurong East", "Clementi", "Buona Vista"],
            },
            indent=2,
        )

    if origin_key == dest_key:
        station_name = STATION_METADATA[origin_key]["station_name"]
        return json.dumps(
            {
                "status": "success",
                "origin": station_name,
                "destination": station_name,
                "same_station": True,
                "message": "Origin and destination are the same station. No transit required.",
                "routes": [],
            },
            indent=2,
        )

    origin_name = STATION_METADATA[origin_key]["station_name"]
    dest_name = STATION_METADATA[dest_key]["station_name"]

    # Pre-defined routing options with realistic distances, trunk buses, and bridging details
    routing_catalog: Dict[str, Dict[str, Any]] = {
        "jurong east->clementi": {
            "distance_km": 4.2,
            "standard_mrt": {
                "route_type": "Direct MRT (East-West Line)",
                "duration_minutes": 5,
                "stops": 1,
                "path": ["Jurong East (EW24)", "Clementi (EW23)"],
                "affected_by_incident": True,
                "estimated_delay_minutes": 15,
                "adjusted_duration_minutes": 20,
            },
            "alternative_options": [
                {
                    "option_id": "ALT-1",
                    "mode": "Free Bridging Bus",
                    "title": "SMRT Free Bridging Bus Service",
                    "duration_minutes": 18,
                    "fare": "Free (during disruption)",
                    "boarding": "Jurong East Bus Interchange Berth 1",
                    "alighting": "Clementi Stn Exit A (Bus Stop 17171)",
                    "frequency_mins": 3,
                },
                {
                    "option_id": "ALT-2",
                    "mode": "Public Trunk Bus",
                    "title": "Bus Service 52 or 105",
                    "duration_minutes": 22,
                    "fare": "Standard public transport fare",
                    "boarding": "Jurong East Bus Interchange",
                    "alighting": "Clementi Stn Exit B (Bus Stop 17179)",
                    "bus_services": ["52", "105", "185"],
                },
            ],
        },
        "clementi->jurong east": {
            "distance_km": 4.2,
            "standard_mrt": {
                "route_type": "Direct MRT (East-West Line)",
                "duration_minutes": 5,
                "stops": 1,
                "path": ["Clementi (EW23)", "Jurong East (EW24)"],
                "affected_by_incident": True,
                "estimated_delay_minutes": 15,
                "adjusted_duration_minutes": 20,
            },
            "alternative_options": [
                {
                    "option_id": "ALT-1",
                    "mode": "Free Bridging Bus",
                    "title": "SMRT Free Bridging Bus Service",
                    "duration_minutes": 18,
                    "fare": "Free (during disruption)",
                    "boarding": "Clementi Stn Exit B (Bus Stop 17179)",
                    "alighting": "Jurong East Bus Interchange",
                    "frequency_mins": 3,
                },
                {
                    "option_id": "ALT-2",
                    "mode": "Public Trunk Bus",
                    "title": "Bus Service 52 or 105",
                    "duration_minutes": 22,
                    "fare": "Standard public transport fare",
                    "boarding": "Clementi Stn Exit B",
                    "alighting": "Jurong East Bus Interchange",
                    "bus_services": ["52", "105", "185"],
                },
            ],
        },
        "clementi->buona vista": {
            "distance_km": 3.8,
            "standard_mrt": {
                "route_type": "Direct MRT (East-West Line)",
                "duration_minutes": 4,
                "stops": 2,
                "intermediate_stations": ["Dover (EW22)"],
                "path": ["Clementi (EW23)", "Dover (EW22)", "Buona Vista (EW21)"],
                "affected_by_incident": False,
                "estimated_delay_minutes": 0,
                "adjusted_duration_minutes": 4,
            },
            "alternative_options": [
                {
                    "option_id": "ALT-1",
                    "mode": "Public Trunk Bus",
                    "title": "Direct Trunk Bus 14 or 106",
                    "duration_minutes": 16,
                    "fare": "Standard public transport fare",
                    "boarding": "Clementi Stn Exit A (Bus Stop 17171)",
                    "alighting": "Buona Vista Stn Exit C (Bus Stop 11361)",
                    "bus_services": ["14", "106", "185"],
                }
            ],
        },
        "buona vista->clementi": {
            "distance_km": 3.8,
            "standard_mrt": {
                "route_type": "Direct MRT (East-West Line)",
                "duration_minutes": 4,
                "stops": 2,
                "intermediate_stations": ["Dover (EW22)"],
                "path": ["Buona Vista (EW21)", "Dover (EW22)", "Clementi (EW23)"],
                "affected_by_incident": False,
                "estimated_delay_minutes": 0,
                "adjusted_duration_minutes": 4,
            },
            "alternative_options": [
                {
                    "option_id": "ALT-1",
                    "mode": "Public Trunk Bus",
                    "title": "Direct Trunk Bus 14, 106, or 185",
                    "duration_minutes": 16,
                    "fare": "Standard public transport fare",
                    "boarding": "Buona Vista Stn Exit D (Bus Stop 11369)",
                    "alighting": "Clementi Stn Exit B (Bus Stop 17179)",
                    "bus_services": ["14", "106", "185"],
                }
            ],
        },
        "jurong east->buona vista": {
            "distance_km": 8.0,
            "standard_mrt": {
                "route_type": "Direct MRT (East-West Line)",
                "duration_minutes": 9,
                "stops": 3,
                "intermediate_stations": ["Clementi (EW23)", "Dover (EW22)"],
                "path": ["Jurong East (EW24)", "Clementi (EW23)", "Dover (EW22)", "Buona Vista (EW21)"],
                "affected_by_incident": True,
                "estimated_delay_minutes": 15,
                "adjusted_duration_minutes": 24,
            },
            "alternative_options": [
                {
                    "option_id": "ALT-1",
                    "mode": "Multi-Modal (Bridging Bus + MRT)",
                    "title": "Bridging Bus to Clementi, then East-West Line to Buona Vista",
                    "duration_minutes": 25,
                    "fare": "Free bridging bus + Standard MRT fare from Clementi",
                    "steps": [
                        "Board free bridging bus at Jurong East Bus Interchange to Clementi",
                        "Transfer to East-West Line at Clementi MRT Station towards Pasir Ris",
                        "Alight at Buona Vista (2 stops from Clementi)",
                    ],
                },
                {
                    "option_id": "ALT-2",
                    "mode": "Direct Express/Trunk Bus",
                    "title": "Bus Service 105 or 106",
                    "duration_minutes": 32,
                    "fare": "Standard public transport fare",
                    "boarding": "Jurong East Bus Interchange",
                    "alighting": "Buona Vista Stn Exit C / Commonwealth Ave West",
                    "bus_services": ["105", "106"],
                },
                {
                    "option_id": "ALT-3",
                    "mode": "Alternative Rail Transfer",
                    "title": "North-South Line to Circle Line via Bishan",
                    "duration_minutes": 45,
                    "fare": "Standard MRT fare",
                    "steps": [
                        "Board North-South Line at Jurong East towards Marina South Pier via Woodlands",
                        "Transfer at Bishan (NS17/CC15) to Circle Line towards HarbourFront",
                        "Alight at Buona Vista (CC22)",
                    ],
                },
            ],
        },
        "buona vista->jurong east": {
            "distance_km": 8.0,
            "standard_mrt": {
                "route_type": "Direct MRT (East-West Line)",
                "duration_minutes": 9,
                "stops": 3,
                "intermediate_stations": ["Dover (EW22)", "Clementi (EW23)"],
                "path": ["Buona Vista (EW21)", "Dover (EW22)", "Clementi (EW23)", "Jurong East (EW24)"],
                "affected_by_incident": True,
                "estimated_delay_minutes": 15,
                "adjusted_duration_minutes": 24,
            },
            "alternative_options": [
                {
                    "option_id": "ALT-1",
                    "mode": "Multi-Modal (MRT + Bridging Bus)",
                    "title": "East-West Line to Clementi, then Free Bridging Bus to Jurong East",
                    "duration_minutes": 25,
                    "fare": "Standard MRT fare + Free bridging bus from Clementi",
                    "steps": [
                        "Take East-West Line from Buona Vista towards Tuas Link",
                        "Alight at Clementi (2 stops)",
                        "Transfer to free bridging bus at Clementi Stn Exit B to Jurong East",
                    ],
                },
                {
                    "option_id": "ALT-2",
                    "mode": "Direct Trunk Bus",
                    "title": "Bus Service 105 or 106",
                    "duration_minutes": 32,
                    "fare": "Standard public transport fare",
                    "boarding": "Opp Buona Vista Stn (Bus Stop 11369)",
                    "alighting": "Jurong East Bus Interchange",
                    "bus_services": ["105", "106"],
                },
            ],
        },
    }

    pair_key = f"{origin_key}->{dest_key}"
    route_data = routing_catalog.get(pair_key)

    if not route_data:
        return json.dumps(
            {
                "status": "partial_success",
                "origin": origin_name,
                "destination": dest_name,
                "message": f"Direct route details not mapped between {origin_name} and {dest_name}.",
                "routes": [],
            },
            indent=2,
        )

    response = {
        "status": "success",
        "origin": origin_name,
        "destination": dest_name,
        "straight_line_approx_km": route_data["distance_km"],
        "primary_mrt_route": route_data["standard_mrt"],
        "recommended_alternatives": route_data["alternative_options"],
        "commuter_tip": (
            "During active disruptions on the East-West Line, alternative bus routes or bridging "
            "buses may reduce crowding and unpredictability compared to waiting on platforms."
        ),
    }
    return json.dumps(response, indent=2)


class JsonResponse(str):
    """String subclass that represents JSON and also supports mapping access."""

    def __new__(cls, data: Dict[str, Any]):
        s = json.dumps(data, indent=2)
        instance = super().__new__(cls, s)
        instance._data = data
        return instance

    def __getitem__(self, key):
        if isinstance(key, str):
            return self._data[key]
        return super().__getitem__(key)

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def to_dict(self) -> Dict[str, Any]:
        return dict(self._data)


def calculate_commute_delay_and_fare(
    distance_km: float,
    bus_delay_mins: float,
    tool_context: Optional[Any] = None,
) -> str:
    """Calculates commute delay impact and fare refund eligibility during disruptions.

    Evaluates journey distance and bus/transit delay duration to compute standard
    Singapore public transport fares, refund compensation amounts according to transit
    disruption guidelines, and adjusted travel durations.

    Args:
        distance_km: Commute travel distance in kilometers.
        bus_delay_mins: Recorded or estimated bus/transit delay duration in minutes.
        tool_context: Optional ADK tool execution context for session state updates.

    Returns:
        JSON string containing fare, refund amount, delay analysis, and reference code.
    """
    try:
        dist = max(0.0, float(distance_km))
        delay = max(0.0, float(bus_delay_mins))
    except (ValueError, TypeError):
        return json.dumps(
            {
                "status": "error",
                "message": "Invalid input: distance_km and bus_delay_mins must be numerical values.",
            },
            indent=2,
        )

    # Standard distance-based fare calculation (SGD)
    # Singapore standard card fare: base ~$1.09 up to 3.2km + incremental distance tiers up to ~$2.37
    if dist <= 3.2:
        standard_fare = 1.09
    else:
        standard_fare = round(min(2.37, 1.09 + (dist - 3.2) * 0.065), 2)

    # Delay severity and disruption refund calculation
    # Major delays (>= 30 mins) qualify for 100% full fare refund
    # Moderate delays (15 to 29 mins) qualify for 50% fare refund
    # Minor delays (5 to 14 mins) qualify for 20% courtesy fare credit
    # Delays < 5 mins are within normal traffic variance (0% refund)
    if delay >= 30.0:
        refund_pct = 100
        refund_amount = standard_fare
        eligibility = "Eligible for 100% Full Disruption Fare Refund"
        severity = "Severe / Major Disruption"
    elif delay >= 15.0:
        refund_pct = 50
        refund_amount = round(standard_fare * 0.50, 2)
        eligibility = "Eligible for 50% Partial Disruption Fare Refund"
        severity = "Moderate Delay"
    elif delay >= 5.0:
        refund_pct = 20
        refund_amount = round(standard_fare * 0.20, 2)
        eligibility = "Eligible for 20% Courtesy Delay Credit"
        severity = "Minor Delay"
    else:
        refund_pct = 0
        refund_amount = 0.00
        eligibility = "Not Eligible for Refund (Within Normal Variance)"
        severity = "Negligible Delay"

    net_fare = round(max(0.0, standard_fare - refund_amount), 2)
    normal_time_mins = max(1, int(round(dist * 2.5)))
    total_time_mins = normal_time_mins + int(round(delay))
    refund_ref_id = f"REF-SG-{int(dist * 10):03d}-{int(delay):03d}-888"

    result_payload = {
        "status": "success",
        "distance_km": dist,
        "bus_delay_mins": delay,
        "delay_mins": delay,
        "severity": severity,
        "standard_fare_sgd": standard_fare,
        "standard_fare": standard_fare,
        "refund_percentage": refund_pct,
        "refund_amount_sgd": refund_amount,
        "refund_sgd": refund_amount,
        "refund_amount": refund_amount,
        "net_fare_sgd": net_fare,
        "net_fare": net_fare,
        "refund_eligibility": eligibility,
        "eligibility_status": eligibility,
        "refund_reference_id": refund_ref_id,
        "estimated_normal_time_mins": normal_time_mins,
        "total_estimated_time_mins": total_time_mins,
        "policy_note": (
            "Singapore Public Transport Disruption Policy: Delays exceeding 15 minutes "
            "qualify for partial refund credits; delays exceeding 30 minutes qualify for full fare refunds."
        ),
        "claim_instructions": (
            f"Present reference ID '{refund_ref_id}' at passenger service centers or "
            "submit via the SimplyGo transit portal for automatic fare crediting."
        ),
    }

    # Record into session state if tool_context is provided
    if tool_context is not None and hasattr(tool_context, "state") and tool_context.state is not None:
        try:
            tool_context.state["last_refund_calculation"] = result_payload
            tool_context.state["last_refund_reference_id"] = refund_ref_id
            tool_context.state["last_refund_amount_sgd"] = refund_amount
        except Exception:
            pass

    return JsonResponse(result_payload)


__all__ = [
    "get_mrt_schedule",
    "get_live_incidents",
    "compute_alternative_route",
    "calculate_commute_delay_and_fare",
    "JsonResponse",
]
