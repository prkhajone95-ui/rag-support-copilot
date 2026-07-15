"""Port of src/lib/agents/tools.ts -- ReAct tool schemas + executors."""

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models import Customer, PastTicket
from app.ingestion.retrieval import retrieve_top_k

SEARCH_HELP_DOCS_TOOL = {
    "name": "search_help_docs",
    "description": (
        "Search Loopline's help documentation for content relevant to a query. Returns the top "
        "matching chunks with their source doc title, section, content, and relevance score."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "The search query to run against the help docs."},
            "k": {"type": "integer", "description": "Number of results to return.", "default": 5},
        },
        "required": ["query"],
        "additionalProperties": False,
    },
}

GET_CUSTOMER_ACCOUNT_TOOL = {
    "name": "get_customer_account",
    "description": (
        "Fetch the current customer's account details (name, email, plan, billing status, signup "
        "date, last invoice). Returns {status: 'not_authenticated'} if there is no known customer."
    ),
    "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
}

GET_SUBSCRIPTION_STATUS_TOOL = {
    "name": "get_subscription_status",
    "description": (
        "Fetch the current customer's subscription plan and billing status. Returns "
        "{status: 'not_authenticated'} if there is no known customer."
    ),
    "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
}

SEARCH_PAST_TICKETS_TOOL = {
    "name": "search_past_tickets",
    "description": (
        "Search the current customer's past support tickets for relevant history. Returns "
        "{status: 'not_authenticated'} if there is no known customer."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Keywords to search past ticket subjects/bodies for."},
        },
        "required": ["query"],
        "additionalProperties": False,
    },
}

SUBMIT_RESPONSE_TOOL = {
    "name": "submit_response",
    "description": (
        "Submit the final answer to the customer along with the chunk ids used and confidence "
        "scores. Calling this ends the investigation."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "answer": {"type": "string", "description": "The final answer to give the customer."},
            "used_chunk_ids": {
                "type": "array",
                "items": {"type": "string"},
                "description": "chunkId values (from search_help_docs results) that support this answer.",
            },
            "retrieval_confidence": {
                "type": "number",
                "description": "0-1 confidence that the retrieved context actually covers this question.",
            },
            "answer_confidence": {
                "type": "number",
                "description": "0-1 confidence that the answer given is correct and complete.",
            },
            "reasoning_note": {
                "type": "string",
                "description": "Brief internal note on how the answer was derived, for dashboard transparency.",
            },
        },
        "required": ["answer", "used_chunk_ids", "retrieval_confidence", "answer_confidence", "reasoning_note"],
        "additionalProperties": False,
    },
    "strict": True,
}

REACT_TOOLS = [
    SEARCH_HELP_DOCS_TOOL,
    GET_CUSTOMER_ACCOUNT_TOOL,
    GET_SUBSCRIPTION_STATUS_TOOL,
    SEARCH_PAST_TICKETS_TOOL,
    SUBMIT_RESPONSE_TOOL,
]


def search_help_docs(session: Session, query: str, k: int | None = None) -> dict:
    chunks = retrieve_top_k(session, query, k) if k is not None else retrieve_top_k(session, query)
    return {
        "results": [
            {
                "chunkId": chunk.chunk_id,
                "docTitle": chunk.doc_title,
                "section": chunk.section,
                "content": chunk.content,
                "score": chunk.score,
            }
            for chunk in chunks
        ]
    }


def get_customer_account(session: Session, customer_id: str | None) -> dict:
    if not customer_id:
        return {"status": "not_authenticated"}
    customer = session.get(Customer, customer_id)
    if not customer:
        return {"status": "not_found"}
    return {
        "status": "ok",
        "customer": {
            "id": customer.id,
            "name": customer.name,
            "email": customer.email,
            "plan": customer.plan,
            "billingStatus": customer.billing_status,
            "signupDate": customer.signup_date.isoformat(),
            "lastInvoice": customer.last_invoice,
        },
    }


def get_subscription_status(session: Session, customer_id: str | None) -> dict:
    if not customer_id:
        return {"status": "not_authenticated"}
    customer = session.get(Customer, customer_id)
    if not customer:
        return {"status": "not_found"}
    return {"status": "ok", "plan": customer.plan, "billingStatus": customer.billing_status}


def search_past_tickets(session: Session, query: str, customer_id: str | None) -> dict:
    if not customer_id:
        return {"status": "not_authenticated"}
    tickets = (
        session.execute(
            select(PastTicket)
            .where(
                PastTicket.customer_id == customer_id,
                or_(PastTicket.subject.contains(query), PastTicket.body.contains(query)),
            )
            .order_by(PastTicket.created_at.desc())
            .limit(5)
        )
        .scalars()
        .all()
    )
    return {
        "status": "ok",
        "tickets": [
            {
                "id": t.id,
                "subject": t.subject,
                "body": t.body,
                "status": t.status,
                "createdAt": t.created_at.isoformat(),
            }
            for t in tickets
        ],
    }


def execute_react_tool(session: Session, name: str, input_: dict, customer_id: str | None):
    if name == "search_help_docs":
        k = input_.get("k")
        return search_help_docs(session, str(input_.get("query", "")), k if isinstance(k, int) else None)
    if name == "get_customer_account":
        return get_customer_account(session, customer_id)
    if name == "get_subscription_status":
        return get_subscription_status(session, customer_id)
    if name == "search_past_tickets":
        return search_past_tickets(session, str(input_.get("query", "")), customer_id)
    return {"error": f"Unknown tool: {name}"}
