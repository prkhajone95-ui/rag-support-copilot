"""Port of src/lib/agents/analyticsQuery.ts -- 3-iteration tool loop, forced 'none' on last."""

import json

from sqlalchemy.orm import Session

from app.agents.analytics_tools import (
    count_escalations_by_reason,
    get_avg_resolution_time,
    get_deflection_rate,
    get_trend,
)
from app.agents.anthropic_client import MODELS, anthropic

MAX_ITERATIONS = 3

TOOLS = [
    {
        "name": "count_escalations_by_reason",
        "description": "Count escalations grouped by reason over the last N days.",
        "input_schema": {
            "type": "object",
            "properties": {"days": {"type": "number", "description": "Lookback window in days."}},
            "required": ["days"],
        },
    },
    {
        "name": "get_deflection_rate",
        "description": (
            "Get the bot deflection rate (percentage of conversations resolved by the bot without "
            "escalation) over the last N days."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"days": {"type": "number", "description": "Lookback window in days."}},
            "required": ["days"],
        },
    },
    {
        "name": "get_avg_resolution_time",
        "description": (
            "Get average bot resolution time vs. average human resolution time, plus estimated "
            "time and cost saved, over the last N days."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"days": {"type": "number", "description": "Lookback window in days."}},
            "required": ["days"],
        },
    },
    {
        "name": "get_trend",
        "description": "Get a daily trend of bot-resolved vs. escalated conversation counts over the last N days.",
        "input_schema": {
            "type": "object",
            "properties": {"days": {"type": "number", "description": "Lookback window in days."}},
            "required": ["days"],
        },
    },
]

SYSTEM_PROMPT = (
    "You are an analytics assistant for the Loopline support dashboard. Answer questions about support "
    "metrics (deflection rate, escalations, resolution time, cost/time saved, daily trends) by calling the "
    "available tools to fetch real numbers, then respond with a short, concrete natural-language answer that "
    "cites the actual figures. Default to a 30-day window unless the question specifies otherwise. Once you "
    "have enough data, respond with plain text (no further tool calls)."
)


def _execute_tool(session: Session, name: str, input_: dict) -> object:
    days = input_.get("days") if isinstance(input_, dict) else None
    days = days if isinstance(days, (int, float)) else 30

    if name == "count_escalations_by_reason":
        return count_escalations_by_reason(session, days)
    if name == "get_deflection_rate":
        return get_deflection_rate(session, days)
    if name == "get_avg_resolution_time":
        return get_avg_resolution_time(session, days)
    if name == "get_trend":
        return get_trend(session, days)
    return {"error": f"Unknown tool: {name}"}


async def answer_metrics_question(session: Session, question: str) -> str:
    messages: list[dict] = [{"role": "user", "content": question}]

    for iteration in range(MAX_ITERATIONS):
        is_last_iteration = iteration == MAX_ITERATIONS - 1

        response = await anthropic.messages.create(
            model=MODELS["reasoning"],
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=messages,
            tools=TOOLS,
            tool_choice={"type": "none"} if is_last_iteration else {"type": "auto"},
        )

        tool_use_blocks = [b for b in response.content if b.type == "tool_use"]

        if len(tool_use_blocks) == 0:
            text_block = next((b for b in response.content if b.type == "text"), None)
            return text_block.text if text_block else "I wasn't able to determine an answer from the available metrics."

        messages.append({"role": "assistant", "content": response.content})

        tool_results = []
        for tool_use in tool_use_blocks:
            result = _execute_tool(session, tool_use.name, tool_use.input)
            tool_results.append(
                {"type": "tool_result", "tool_use_id": tool_use.id, "content": json.dumps(result)}
            )

        messages.append({"role": "user", "content": tool_results})

    return "I wasn't able to determine an answer within the allotted number of steps."
