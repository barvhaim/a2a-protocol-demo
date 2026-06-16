"""Travel-planner client agent.

This is intentionally NOT an LLM. The planner deterministically extracts an
origin and destination from the user's prompt, discovers the flight agent via
its Agent Card, and delegates the search via A2A. Keeping orchestration
deterministic means the live demo never depends on a model call — students
focus on the protocol, not the prompt engineering.
"""

from __future__ import annotations

import asyncio
import re
import sys
import uuid

import httpx
from a2a.client import A2ACardResolver, ClientConfig, ClientFactory
from a2a.types import (
    Message,
    Part,
    Role,
    SendMessageConfiguration,
    SendMessageRequest,
)
from google.protobuf.json_format import MessageToDict

from a2a_demo import logging_utils as log

FLIGHT_AGENT_URL = "http://localhost:9001"

CITY_TO_IATA = {
    "tel aviv": "TLV",
    "tlv": "TLV",
    "rome": "FCO",
    "fco": "FCO",
    "new york": "JFK",
    "nyc": "JFK",
    "jfk": "JFK",
    "london": "LHR",
    "lhr": "LHR",
}

DEFAULT_PROMPT = "Plan a 3-day trip from TLV to Rome next week."


def extract_route(prompt: str) -> tuple[str, str]:
    text = prompt.lower()
    found: list[str] = []
    for phrase, code in CITY_TO_IATA.items():
        if phrase in text and code not in found:
            found.append(code)
        if len(found) >= 2:
            break
    if len(found) >= 2:
        return found[0], found[1]
    return "TLV", "FCO"


def extract_days(prompt: str) -> int:
    m = re.search(r"(\d+)\s*[- ]?day", prompt.lower())
    return int(m.group(1)) if m else 3


def build_user_message(origin: str, destination: str) -> Message:
    text = f"Find candidate flights from {origin} to {destination}."
    return Message(
        message_id=str(uuid.uuid4()),
        role=Role.ROLE_USER,
        parts=[Part(text=text)],
    )


def synthesize_plan(prompt: str, origin: str, destination: str, flight_payload: dict) -> str:
    flights = flight_payload.get("flights", [])
    if not flights:
        return f"No flights found from {origin} to {destination}."
    cheapest = min(flights, key=lambda f: f.get("price_usd", 1e9))
    days = extract_days(prompt)
    return (
        f"Trip plan ({days} days, {origin} → {destination}):\n"
        f"  1. Outbound on {cheapest['airline']} {cheapest['flight_no']} "
        f"at {cheapest['depart']} (${int(cheapest['price_usd'])}).\n"
        f"  2. Hotel near city center for {days - 1} nights.\n"
        f"  3. Return flight on day {days}.\n"
        f"(Hotel + return-flight specialists are out of scope for this demo.)"
    )


def extract_flight_data(stream_events: list) -> dict:
    """Pull the structured flight DataPart out of a Task's artifacts."""
    for event in stream_events:
        which = event.WhichOneof("payload")
        if which == "task":
            task = event.task
            for artifact in task.artifacts:
                for part in artifact.parts:
                    if part.WhichOneof("content") == "data":
                        return MessageToDict(part.data, preserving_proto_field_name=True)
    return {}


async def run(prompt: str) -> None:
    log.info(f'User prompt: "{prompt}"')

    origin, destination = extract_route(prompt)
    log.info(f"Planner extracted route: {origin} → {destination}")

    async with httpx.AsyncClient(timeout=30) as http:
        # 1. DISCOVER ──────────────────────────────────────────────────────
        resolver = A2ACardResolver(httpx_client=http, base_url=FLIGHT_AGENT_URL)
        try:
            agent_card = await resolver.get_agent_card()
        except Exception as exc:
            log.error(
                f"Could not fetch Agent Card from {FLIGHT_AGENT_URL}\n"
                f"Is the flight agent running?\n\n{exc}"
            )
            return
        log.log_step(
            "DISCOVER",
            agent_card,
            hint=f"GET {FLIGHT_AGENT_URL}/.well-known/agent-card.json",
        )

        # 2. REQUEST ──────────────────────────────────────────────────────
        factory = ClientFactory(ClientConfig(httpx_client=http, streaming=False))
        client = factory.create(agent_card)

        request = SendMessageRequest(
            message=build_user_message(origin, destination),
            configuration=SendMessageConfiguration(
                accepted_output_modes=["text/plain", "application/json"],
            ),
        )
        log.log_step(
            "REQUEST",
            request,
            hint=f"POST {FLIGHT_AGENT_URL}/  (JSON-RPC method: message/send)",
        )

        # 3. RESPONSE ─────────────────────────────────────────────────────
        events = []
        async for event in client.send_message(request):
            events.append(event)
        for i, event in enumerate(events):
            log.log_step(
                "RESPONSE",
                event,
                hint=f"StreamResponse event #{i + 1}, payload={event.WhichOneof('payload')}",
            )

        # 4. PLAN ─────────────────────────────────────────────────────────
        flight_data = extract_flight_data(events)
        log.log_step(
            "PLAN",
            flight_data,
            hint="Planner reads the artifact's DataPart and synthesizes the trip.",
        )
        log.success(synthesize_plan(prompt, origin, destination, flight_data))


def main() -> None:
    prompt = " ".join(sys.argv[1:]) or DEFAULT_PROMPT
    asyncio.run(run(prompt))


if __name__ == "__main__":
    main()
