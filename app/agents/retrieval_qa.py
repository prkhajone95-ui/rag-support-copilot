"""Port of src/lib/agents/retrievalQa.ts -- ReAct loop, max 5 iterations + forced fallback."""

import json

from sqlalchemy.orm import Session

from app.agents.anthropic_client import MODELS, anthropic
from app.agents.tools import REACT_TOOLS, execute_react_tool, search_help_docs
from app.agents.types import RetrievalQaResult, RetrievedSource, ToolCallLogEntry
from app.config import REACT_MAX_ITERATIONS

SYSTEM_PROMPT = """You are Loopline's support answer agent. Answer the customer strictly using
content you retrieve from search_help_docs and any account facts you fetch via
get_customer_account, get_subscription_status, or search_past_tickets. Never invent policy,
pricing, or commitments that aren't backed by retrieved content or fetched account facts.
If the retrieved context is insufficient to fully answer, say so plainly and keep your
retrieval_confidence and answer_confidence low rather than guessing. Use an empathetic,
concise, professional tone. When you are ready, call submit_response exactly once with your
final answer, the chunkId values you actually relied on, your confidence scores, and a brief
reasoning_note. Do not call submit_response until you have gathered enough information."""


async def run_retrieval_qa(
    session: Session, user_message: str, history: list[dict], customer_id: str | None
) -> RetrievalQaResult:
    chunk_map: dict[str, dict] = {}
    tool_call_log: list[ToolCallLogEntry] = []

    messages: list[dict] = [
        {"role": turn["role"], "content": turn["content"]} for turn in history
    ]

    # Pre-fetch a docs search for the raw message before involving the LLM at all.
    # This is the exact same tool the model could call itself -- doing it eagerly
    # just saves the model a full round-trip in the common case (it already has
    # a candidate answer's worth of context on its first turn and can go straight
    # to submit_response), while it can still call search_help_docs again with a
    # different query, or any other tool, if the prefetched results aren't enough.
    prefetch_output = search_help_docs(session, user_message)
    tool_call_log.append(
        {"tool": "search_help_docs", "input": {"query": user_message}, "output": prefetch_output}
    )
    for result in prefetch_output["results"]:
        chunk_map[result["chunkId"]] = {
            "docTitle": result["docTitle"],
            "section": result["section"],
            "score": result["score"],
        }

    if prefetch_output["results"]:
        prefetch_context = "\n\n".join(
            f"[chunkId: {r['chunkId']}] {r['docTitle']} > {r['section']} (score {r['score']:.2f})\n{r['content']}"
            for r in prefetch_output["results"]
        )
        prefetch_note = (
            "Pre-fetched search_help_docs results for this message (call search_help_docs again "
            "with a different query if these don't cover the question, or call other tools as "
            f"needed):\n\n{prefetch_context}"
        )
    else:
        prefetch_note = (
            "Pre-fetched search_help_docs found no relevant results for this message. Try a "
            "different query via search_help_docs, or use other tools, if you need more context."
        )

    messages.append(
        {"role": "user", "content": f"{prefetch_note}\n\n---\n\nCustomer message:\n{user_message}"}
    )

    final_tool_use = None

    for _ in range(REACT_MAX_ITERATIONS):
        response = await anthropic.messages.create(
            model=MODELS["reasoning"],
            max_tokens=2048,
            system=SYSTEM_PROMPT,
            messages=messages,
            tools=REACT_TOOLS,
            tool_choice={"type": "auto"},
        )

        messages.append({"role": "assistant", "content": response.content})

        tool_uses = [block for block in response.content if block.type == "tool_use"]

        submit = next((tu for tu in tool_uses if tu.name == "submit_response"), None)
        if submit is not None:
            final_tool_use = submit
            break

        if len(tool_uses) == 0:
            messages.append(
                {
                    "role": "user",
                    "content": (
                        "Please continue investigating using the available tools, or call "
                        "submit_response with your final answer."
                    ),
                }
            )
            continue

        tool_results = []
        for tool_use in tool_uses:
            tool_input = tool_use.input or {}
            output = execute_react_tool(session, tool_use.name, tool_input, customer_id)
            tool_call_log.append({"tool": tool_use.name, "input": tool_input, "output": output})

            if tool_use.name == "search_help_docs":
                for result in output["results"]:
                    chunk_map[result["chunkId"]] = {
                        "docTitle": result["docTitle"],
                        "section": result["section"],
                        "score": result["score"],
                    }

            tool_results.append(
                {"type": "tool_result", "tool_use_id": tool_use.id, "content": json.dumps(output)}
            )

        messages.append({"role": "user", "content": tool_results})

    if final_tool_use is None:
        response = await anthropic.messages.create(
            model=MODELS["reasoning"],
            max_tokens=2048,
            system=SYSTEM_PROMPT,
            messages=messages,
            tools=REACT_TOOLS,
            tool_choice={"type": "tool", "name": "submit_response"},
        )
        tool_use = next((block for block in response.content if block.type == "tool_use"), None)
        if tool_use is None:
            raise RuntimeError("RetrievalQAAgent: model did not return a submit_response tool call")
        final_tool_use = tool_use

    parsed = final_tool_use.input

    citations: list[RetrievedSource] = []
    for chunk_id in parsed["used_chunk_ids"]:
        info = chunk_map.get(chunk_id)
        if info:
            citations.append(
                {"chunkId": chunk_id, "docTitle": info["docTitle"], "section": info["section"], "score": info["score"]}
            )

    return {
        "answer": parsed["answer"],
        "used_chunk_ids": parsed["used_chunk_ids"],
        "retrieval_confidence": parsed["retrieval_confidence"],
        "answer_confidence": parsed["answer_confidence"],
        "reasoning_note": parsed["reasoning_note"],
        "citations": citations,
        "toolCallLog": tool_call_log,
    }
