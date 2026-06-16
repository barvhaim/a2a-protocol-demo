# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Purpose

A 10–15 minute classroom demo of the A2A protocol for a multi-agent systems course. Two independent agent processes talk over HTTP/JSON-RPC. **Pedagogy is the design constraint** — keep the protocol surface visible, and don't add complexity that distracts from it. In particular: do not introduce LLM calls, async streaming, or extra agents unless the user explicitly asks. The current single planner ↔ flight-agent shape is deliberate.

## Common commands

```bash
uv sync                                                    # install deps
uv run python -m a2a_demo.flight_agent                     # terminal A: serves :9001
uv run python -m a2a_demo.planner "<free-text prompt>"     # terminal B: client run
curl -s http://localhost:9001/.well-known/agent-card.json | jq   # inspect Agent Card
```

No test suite, linter, or formatter is configured. Smoke-test by running both processes end-to-end and confirming the four log banners (DISCOVER → REQUEST → RESPONSE → PLAN) all print.

## Architecture

Two processes, no shared state:

- **`flight_agent.py`** (server, `:9001`) — builds an `AgentCard`, mounts SDK-provided routes (`create_agent_card_routes` + `create_jsonrpc_routes`) on a Starlette app, and runs `FlightAgentExecutor` against `DefaultRequestHandler` + `InMemoryTaskStore`. Returns canned data from `mock_data.py` keyed by route.
- **`planner.py`** (client) — uses `A2ACardResolver` to fetch the card, then `ClientFactory.create(card)` to build an A2A `Client`, then `client.send_message(...)` and iterates the resulting `StreamResponse` events. **Intentionally not an LLM**: deterministic keyword matching for origin/destination keeps the demo reproducible on stage.
- **`logging_utils.py`** — the four banners (`DISCOVER`/`REQUEST`/`RESPONSE`/`PLAN`) are not just logging; they are the slides. Each step in `planner.run()` corresponds to one banner.

## SDK quirks (a2a-sdk 1.0.3)

These are easy to trip on and have already been fixed in the current code — preserve the patterns:

1. **`a2a.types` are protobuf, not pydantic.** A single `Part` message has a `oneof content` (`text` / `raw` / `url` / `data`). There are no `TextPart` / `DataPart` classes. Build parts via `a2a.helpers.new_text_part(...)` and `new_data_part(...)`. Read them with `part.WhichOneof("content")`.
2. **Executors must enqueue a `Task` event before any `TaskStatusUpdateEvent`** — otherwise the framework raises `InvalidAgentResponseError: Agent should enqueue Task before TaskStatusUpdateEvent event`. Pattern: `task = context.current_task or new_task_from_user_message(context.message); await event_queue.enqueue_event(task)`, *then* construct `TaskUpdater` and call `start_work()` / `add_artifact()` / `complete()`.
3. **`A2AStarletteApplication` does not exist in this SDK version.** Compose the app yourself: `Starlette(routes=[*create_agent_card_routes(...), *create_jsonrpc_routes(...)])`.
4. **Protobuf `Struct`/`Value` coerces all numbers to float.** A `price_usd: 312` round-trips as `312.0`. The planner casts to `int(...)` when displaying — keep that or expect `312.0` in user-facing strings.
