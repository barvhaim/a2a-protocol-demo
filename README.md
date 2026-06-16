# a2a-demo — A live A2A protocol demo for a multi-agent systems class

> Built for an **AI Agents course** — a live, in-class walkthrough of the A2A
> protocol for a multi-agent systems module.

A 10–15 minute classroom demo of the [A2A protocol](https://a2a-protocol.org/)
using the official `a2a-sdk`. Two independent agents talk over HTTP/JSON-RPC:

- **Flight agent** (specialist) — serves an Agent Card on
  `/.well-known/agent-card.json` and answers `message/send` requests with a
  Task whose artifact carries a TextPart (human summary) and a DataPart
  (structured flight options).
- **Planner agent** (client) — discovers the flight agent via its Agent Card,
  delegates the search via A2A, and synthesizes a final trip plan.

LLM responses are **fully mocked** — no API keys, no rate limits, no surprises
on stage.

## Setup

```bash
uv sync
```

Python 3.11+, `a2a-sdk[http-server]`, `uvicorn`, `httpx`, `rich`.

## Running the demo

**Terminal A** — start the flight agent on `:9001`:

```bash
uv run python -m a2a_demo.flight_agent
```

**Terminal B** — (optional) inspect the Agent Card live:

```bash
curl -s http://localhost:9001/.well-known/agent-card.json | jq
```

**Terminal B** — run the planner:

```bash
uv run python -m a2a_demo.planner "Plan a 3-day trip from TLV to Rome next week."
```

## What students should watch for

The planner prints four banners, in order. Each one is a step in the A2A flow:

1. **DISCOVER** — the Agent Card, fetched from
   `/.well-known/agent-card.json`. Anchor the **A2A vs MCP** distinction here:
   this is an *agent advertising itself as a peer*, not a tool manifest.
2. **REQUEST** — the JSON-RPC `message/send` payload going out. Note the
   `Message` with typed `Part`s.
3. **RESPONSE** — the `Task` returned, with `artifacts` carrying a `TextPart`
   *and* a `DataPart` in the same artifact.
4. **PLAN** — the planner reads the structured `DataPart` and produces the
   final trip plan.

## Why no LLM?

The planner deterministically extracts origin/destination by keyword match,
and the flight agent returns canned data. That's a feature: it keeps focus on
the **protocol** — discovery, message format, task lifecycle, typed parts —
rather than on prompt engineering.

## Talking points for cross-framework interop

The same `AgentCard` shape and JSON-RPC surface would let a CrewAI or
LangGraph agent participate unchanged. A2A is the *wire contract*; what
framework runs underneath is invisible to the caller.

## Implementation notes (for anyone modifying the code)

Two `a2a-sdk` (1.0.3) quirks that are easy to trip on:

1. **`a2a.types` are protobuf, not pydantic.** There is a single `Part` message
   with a `oneof content` field — no separate `TextPart` / `DataPart` classes.
   Construct parts via the SDK helpers in `a2a.helpers`:
   `new_text_part(text)`, `new_data_part(dict)`, `new_artifact(parts, name)`.

2. **An `AgentExecutor` must enqueue a `Task` event before any status updates.**
   Calling `TaskUpdater.submit()` first raises
   `InvalidAgentResponseError: Agent should enqueue Task before TaskStatusUpdateEvent event`.
   The correct pattern (used in `flight_agent.py`):

   ```python
   task = context.current_task or new_task_from_user_message(context.message)
   await event_queue.enqueue_event(task)
   updater = TaskUpdater(event_queue, task_id=task.id, context_id=task.context_id)
   await updater.start_work()
   await updater.add_artifact(parts=[...], name="...")
   await updater.complete()
   ```
