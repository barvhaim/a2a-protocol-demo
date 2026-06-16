"""Flight-search specialist agent. Serves an A2A endpoint on :9001.

What students should notice:
    - The Agent Card (GET /.well-known/agent-card.json) — discovery.
    - The JSON-RPC endpoint (POST /) — the protocol surface.
    - Responses carry typed Parts: a TextPart (human summary) plus a DataPart
      (structured flight options) bundled into a single Artifact.
"""

from __future__ import annotations

import re

import uvicorn
from a2a.server.agent_execution.agent_executor import AgentExecutor
from a2a.server.agent_execution.context import RequestContext
from a2a.server.events.event_queue import EventQueue
# a2a.types exports a single `Part` proto with a `oneof content` field — no
# separate TextPart / DataPart classes. Use these helpers to build parts.
from a2a.helpers import (
    new_artifact,
    new_data_part,
    new_task_from_user_message,
    new_text_part,
)
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes.agent_card_routes import create_agent_card_routes
from a2a.server.routes.jsonrpc_routes import create_jsonrpc_routes
from a2a.server.tasks.inmemory_task_store import InMemoryTaskStore
from a2a.server.tasks.task_updater import TaskUpdater
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill
from starlette.applications import Starlette

from a2a_demo import mock_data

HOST = "localhost"
PORT = 9001
PUBLIC_URL = f"http://{HOST}:{PORT}"

AIRPORT_CODES = {"TLV", "FCO", "JFK", "LHR", "CDG", "BCN", "ATH"}


def build_agent_card() -> AgentCard:
    skill = AgentSkill(
        id="search_flights",
        name="Search Flights",
        description=(
            "Given an origin and destination (IATA codes preferred), returns "
            "candidate flights with airline, times, duration, and price."
        ),
        tags=["travel", "flights"],
        examples=[
            "Find flights from TLV to FCO next Monday",
            "Cheapest TLV to JFK option this week",
        ],
        input_modes=["text/plain"],
        output_modes=["text/plain", "application/json"],
    )
    return AgentCard(
        name="Flight Search Agent",
        description="A demo specialist agent that searches flights from canned data.",
        version="0.1.0",
        capabilities=AgentCapabilities(streaming=False, push_notifications=False),
        supported_interfaces=[
            AgentInterface(
                url=PUBLIC_URL,
                protocol_binding="JSONRPC",
                protocol_version="1.0",
            )
        ],
        default_input_modes=["text/plain"],
        default_output_modes=["text/plain", "application/json"],
        skills=[skill],
    )


def _extract_route(text: str) -> tuple[str, str]:
    codes = [c for c in re.findall(r"\b[A-Z]{3}\b", text.upper()) if c in AIRPORT_CODES]
    if len(codes) >= 2:
        return codes[0], codes[1]
    return mock_data.DEFAULT_ROUTE


def _summarize(origin: str, destination: str, flights: list[dict]) -> str:
    cheapest = min(flights, key=lambda f: f["price_usd"])
    lines = [f"Found {len(flights)} flight(s) {origin} → {destination}:"]
    for f in flights:
        lines.append(
            f"  • {f['airline']} {f['flight_no']}  "
            f"{f['depart']}–{f['arrive']}  ${f['price_usd']}"
        )
    lines.append(f"Cheapest: {cheapest['airline']} {cheapest['flight_no']} at ${cheapest['price_usd']}.")
    return "\n".join(lines)


class FlightAgentExecutor(AgentExecutor):
    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        # ──────────────────────────────────────────────────────────────────
        # ▶ AGENT LOGIC LIVES HERE ◀
        # This is the ONE seam to change if you want to wrap a different agent
        # (an LLM call, a real flight API, another A2A agent, a tool chain…).
        # Read the request from `context`, produce a result, and emit it as
        # the artifact below. Everything outside this method is A2A protocol
        # scaffolding (Agent Card, routes, task plumbing) and stays as-is.
        # ──────────────────────────────────────────────────────────────────
        user_text = context.get_user_input() or ""

        # --- replace this block with your agent's actual work ---
        (origin, destination), flights = mock_data.lookup(*_extract_route(user_text))
        # --- end agent work ---

        # Must enqueue a Task event BEFORE any TaskStatusUpdateEvent — otherwise
        # the framework raises InvalidAgentResponseError. TaskUpdater.submit()
        # alone is not enough; the Task itself has to land on the queue first.
        task = context.current_task or new_task_from_user_message(context.message)
        await event_queue.enqueue_event(task)

        updater = TaskUpdater(
            event_queue=event_queue,
            task_id=task.id,
            context_id=task.context_id,
        )
        await updater.start_work()

        artifact_payload = {
            "origin": origin,
            "destination": destination,
            "flights": flights,
        }
        await updater.add_artifact(
            parts=[
                new_text_part(_summarize(origin, destination, flights)),
                new_data_part(artifact_payload),
            ],
            name="flight_options",
        )
        await updater.complete()

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise NotImplementedError("cancel() not supported in this demo")


def build_app() -> Starlette:
    agent_card = build_agent_card()
    handler = DefaultRequestHandler(
        agent_executor=FlightAgentExecutor(),
        task_store=InMemoryTaskStore(),
        agent_card=agent_card,
    )
    routes = [
        *create_agent_card_routes(agent_card=agent_card),
        *create_jsonrpc_routes(request_handler=handler, rpc_url="/"),
    ]
    return Starlette(routes=routes)


app = build_app()


def main() -> None:
    print(f"[flight_agent] Listening on {PUBLIC_URL}")
    print(f"[flight_agent] Agent Card: {PUBLIC_URL}/.well-known/agent-card.json")
    uvicorn.run(app, host=HOST, port=PORT, log_level="info")


if __name__ == "__main__":
    main()
