"""Port of prisma/seed.ts -- demo data for the RAG support copilot."""

import json
from datetime import datetime, timedelta, timezone

from app.db.base import create_all, session_scope
from app.db.models import (
    AgentUser,
    Chunk,
    Conversation,
    ConvStatus,
    Customer,
    Document,
    Escalation,
    EscalationReason,
    EscalationStatus,
    Feedback,
    Message,
    MsgRole,
    PastTicket,
    Rating,
    Role,
)
from app.ingestion.ingest import ingest_document, load_doc_files
from app.services.auth import hash_password


def days_ago(n: int, hour: int = 10, minute: int = 0) -> datetime:
    """A datetime `n` days ago from now, at a fixed hour so ordering within a day is stable."""
    now = datetime.now(timezone.utc)
    d = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return d - timedelta(days=n)


def add_seconds(date: datetime, seconds: float) -> datetime:
    return date + timedelta(seconds=seconds)


def reset_demo_data(session) -> None:
    session.query(Feedback).delete()
    session.query(Escalation).delete()
    session.query(Message).delete()
    session.query(Conversation).delete()
    session.query(PastTicket).delete()
    session.query(Customer).delete()
    session.query(AgentUser).delete()
    session.flush()


def seed_docs(session):
    files = load_doc_files()
    print(f"Ingesting {len(files)} doc(s) from content/docs...")

    total_chunks = 0
    for file in files:
        result = ingest_document(session, file.title, file.category, file.content, file.rel_path)
        print(f'  - "{file.title}" [{file.category.value}] -> {result.chunk_count} chunk(s)')
        total_chunks += result.chunk_count
    print(f"Docs ingested: {len(files)} document(s), {total_chunks} chunk(s) total.\n")

    chunks = session.query(Chunk).all()

    def cite(doc_title: str, section_contains: str | None = None) -> dict:
        candidates = [c for c in chunks if c.document.title == doc_title]
        chunk = None
        if section_contains:
            chunk = next((c for c in candidates if section_contains in c.section), None)
        if chunk is None:
            chunk = candidates[0] if candidates else None
        if chunk is None:
            raise RuntimeError(f'Seed: no ingested chunk found for doc "{doc_title}" -- check doc titles.')
        return {"chunkId": chunk.id, "docTitle": chunk.document.title, "section": chunk.section, "score": 0.9}

    return cite


def seed_agent_user(session) -> AgentUser:
    agent = AgentUser(
        email="agent@loopline.dev",
        name="Alex (Support Agent)",
        role=Role.AGENT,
        password_hash=hash_password("demo1234"),
    )
    session.add(agent)

    admin = AgentUser(
        email="admin@loopline.dev",
        name="Priya (Admin)",
        role=Role.ADMIN,
        password_hash=hash_password("admin1234"),
    )
    session.add(admin)

    session.flush()
    print(f"Agent user created: {agent.email} / demo1234 (role AGENT)")
    print(f"Agent user created: {admin.email} / admin1234 (role ADMIN)")
    return agent


def seed_customers(session) -> tuple[Customer, Customer]:
    jane = Customer(
        name="Jane Doe",
        email="jane@example.com",
        plan="team",
        billing_status="active",
        signup_date=days_ago(8 * 30),
        last_invoice="$49 Team (monthly)",
    )
    session.add(jane)
    session.flush()
    session.add_all(
        [
            PastTicket(
                customer_id=jane.id,
                subject="How do I add more seats to my Team plan?",
                body=(
                    "We just hired two more people and need to add them to our Loopline workspace. "
                    "How do I do that and will it change our billing right away?"
                ),
                status="resolved",
                created_at=days_ago(120),
            ),
            PastTicket(
                customer_id=jane.id,
                subject="Slack integration stopped posting updates",
                body=(
                    "Our #support channel used to get a message every time a task closed, but it "
                    "stopped a few weeks ago. Nothing changed on our end that we know of."
                ),
                status="resolved",
                created_at=days_ago(45),
            ),
        ]
    )

    bob = Customer(
        name="Bob Nguyen",
        email="bob@example.com",
        plan="enterprise",
        billing_status="past_due",
        signup_date=days_ago(2 * 365),
        last_invoice="$1,200 Enterprise",
    )
    session.add(bob)
    session.flush()
    session.add_all(
        [
            PastTicket(
                customer_id=bob.id,
                subject="Enterprise invoice looked wrong in March",
                body=(
                    "Our March invoice was $1,200 but we downgraded seats in February. Support "
                    "confirmed it was a proration timing issue and applied a credit to the next invoice."
                ),
                status="resolved",
                created_at=days_ago(140),
            ),
            PastTicket(
                customer_id=bob.id,
                subject="SSO/SAML setup for our IdP",
                body=(
                    "Walked through setting up SAML SSO with our Okta instance for the Enterprise "
                    "plan. Resolved after correcting the ACS URL."
                ),
                status="resolved",
                created_at=days_ago(300),
            ),
        ]
    )
    session.flush()

    print(f"Customers created: {jane.email} (team, active), {bob.email} (enterprise, past_due)")
    return jane, bob


def seed_conversation(
    session,
    session_id: str,
    customer_id: str | None,
    status: ConvStatus,
    started_at: datetime,
    messages: list[dict],
    resolved_at: datetime | None = None,
    escalation: dict | None = None,
) -> Conversation:
    resolution_time_seconds = (
        round((resolved_at - started_at).total_seconds())
        if status == ConvStatus.BOT_RESOLVED and resolved_at
        else None
    )

    conversation = Conversation(
        session_id=session_id,
        channel="WIDGET",
        status=status,
        customer_id=customer_id,
        started_at=started_at,
        resolved_at=resolved_at,
        resolution_time_seconds=resolution_time_seconds,
        created_at=started_at,
    )
    session.add(conversation)
    session.flush()

    message_rows = []
    for m in messages:
        row = Message(
            conversation_id=conversation.id,
            role=m["role"],
            content=m["content"],
            citations=json.dumps(m["citations"]) if m.get("citations") else None,
            confidence=m.get("confidence"),
            sentiment=m.get("sentiment"),
            frustration_score=m.get("frustrationScore"),
            tool_calls=None,
            created_at=m["createdAt"],
        )
        session.add(row)
        message_rows.append(row)
    session.flush()
    conversation.messages = message_rows

    if escalation:
        transcript_snapshot = [
            {"role": m["role"].value, "content": m["content"], "createdAt": m["createdAt"].isoformat()}
            for m in messages
        ]
        session.add(
            Escalation(
                conversation_id=conversation.id,
                reason=escalation["reason"],
                reason_detail=escalation["reasonDetail"],
                transcript_snapshot=json.dumps(transcript_snapshot),
                retrieved_sources=json.dumps(escalation["retrievedSources"]),
                suggested_reply=escalation["suggestedReply"],
                suppressed_answer=escalation["suppressedAnswer"],
                status=escalation["status"],
                claimed_by_agent_id=escalation.get("claimedByAgentId"),
                created_at=escalation["createdAt"],
            )
        )
        session.flush()

    return conversation


def seed_conversations(session, jane: Customer, bob: Customer, agent: AgentUser, cite) -> list[dict]:
    bot_resolved_count = 0
    escalated_count = 0
    created_message_ids: list[dict] = []

    # 1. BOT_RESOLVED -- Guest asks about data export.
    started_at = days_ago(13, 9, 15)
    resolved_at = add_seconds(started_at, 95)
    user_msg = "How do I export my data from a project?"
    answer = (
        'You can export a single project by opening it, clicking the "..." menu in the top right, '
        'and choosing Export. You can export as CSV (tasks and fields only) or JSON (includes comments, '
        "attachments metadata, and history). Exports are generated on-demand and downloaded directly — "
        "they aren't emailed to you."
    )
    conv = seed_conversation(
        session,
        "seed-session-1",
        None,
        ConvStatus.BOT_RESOLVED,
        started_at,
        [
            {"role": MsgRole.USER, "content": user_msg, "createdAt": started_at},
            {
                "role": MsgRole.ASSISTANT,
                "content": answer,
                "citations": [cite("Data Export", "Exporting a Single Project")],
                "confidence": 0.93,
                "sentiment": "neutral",
                "frustrationScore": 0.05,
                "createdAt": add_seconds(started_at, 4),
            },
        ],
        resolved_at=resolved_at,
    )
    bot_resolved_count += 1
    created_message_ids.append({"label": "data-export-up", "messageId": conv.messages[1].id})

    # 2. BOT_RESOLVED -- Jane asks about payment methods.
    started_at = days_ago(11, 14, 5)
    resolved_at = add_seconds(started_at, 60)
    user_msg = "What payment methods do you accept for the Team plan?"
    answer = (
        "Loopline accepts Visa, Mastercard, American Express, and Discover credit/debit cards on all "
        "plans, including Team. Enterprise customers billed annually can also pay by ACH or wire transfer "
        "— for the Team plan, card is the supported method."
    )
    seed_conversation(
        session,
        "seed-session-2",
        jane.id,
        ConvStatus.BOT_RESOLVED,
        started_at,
        [
            {"role": MsgRole.USER, "content": user_msg, "createdAt": started_at},
            {
                "role": MsgRole.ASSISTANT,
                "content": answer,
                "citations": [cite("Payment Methods", "Supported Payment Methods")],
                "confidence": 0.89,
                "sentiment": "positive",
                "frustrationScore": 0.02,
                "createdAt": add_seconds(started_at, 3),
            },
        ],
        resolved_at=resolved_at,
    )
    bot_resolved_count += 1

    # 3. BOT_RESOLVED -- Guest asks about SSO, but gives a DOWN/flagged feedback.
    started_at = days_ago(9, 11, 40)
    resolved_at = add_seconds(started_at, 130)
    user_msg = "Our SSO/SAML login keeps failing for our Enterprise workspace, how do I fix it?"
    answer = (
        "SSO/SAML login failures on Enterprise are usually caused by a clock skew between your identity "
        "provider and Loopline, or an outdated ACS URL in your IdP configuration. Double-check the ACS URL "
        "matches exactly what's shown in your Loopline SSO settings, and confirm your IdP's clock is synced."
    )
    conv = seed_conversation(
        session,
        "seed-session-3",
        None,
        ConvStatus.BOT_RESOLVED,
        started_at,
        [
            {"role": MsgRole.USER, "content": user_msg, "createdAt": started_at},
            {
                "role": MsgRole.ASSISTANT,
                "content": answer,
                "citations": [cite("Login and SSO Issues", "SSO/SAML Login Failing")],
                "confidence": 0.81,
                "sentiment": "neutral",
                "frustrationScore": 0.2,
                "createdAt": add_seconds(started_at, 5),
            },
        ],
        resolved_at=resolved_at,
    )
    bot_resolved_count += 1
    created_message_ids.append({"label": "sso-down-flagged", "messageId": conv.messages[1].id})

    # 4. BOT_RESOLVED -- Bob asks about integrations.
    started_at = days_ago(7, 16, 20)
    resolved_at = add_seconds(started_at, 70)
    user_msg = "Does Loopline integrate with GitHub?"
    answer = (
        'Yes — the GitHub integration lets you link pull requests and commits to Loopline tasks, and '
        'automatically moves a task to "In Review" when a linked PR opens. You can set it up from '
        "Settings > Integrations > GitHub as an Enterprise-plan workspace admin."
    )
    seed_conversation(
        session,
        "seed-session-4",
        bob.id,
        ConvStatus.BOT_RESOLVED,
        started_at,
        [
            {"role": MsgRole.USER, "content": user_msg, "createdAt": started_at},
            {
                "role": MsgRole.ASSISTANT,
                "content": answer,
                "citations": [cite("Integrations", "GitHub Integration Details")],
                "confidence": 0.9,
                "sentiment": "positive",
                "frustrationScore": 0.0,
                "createdAt": add_seconds(started_at, 4),
            },
        ],
        resolved_at=resolved_at,
    )
    bot_resolved_count += 1

    # 5. BOT_RESOLVED -- Jane asks about API rate limits.
    started_at = days_ago(3, 10, 50)
    resolved_at = add_seconds(started_at, 55)
    user_msg = "What are the API rate limits on the Team plan?"
    answer = (
        "Team plan API keys are limited to 300 requests per minute per workspace. If you need a higher "
        "limit, Enterprise plans support custom rate limits — let us know your expected volume and we can "
        "discuss options."
    )
    conv = seed_conversation(
        session,
        "seed-session-5",
        jane.id,
        ConvStatus.BOT_RESOLVED,
        started_at,
        [
            {"role": MsgRole.USER, "content": user_msg, "createdAt": started_at},
            {
                "role": MsgRole.ASSISTANT,
                "content": answer,
                "citations": [cite("API Access", "Rate Limits")],
                "confidence": 0.87,
                "sentiment": "positive",
                "frustrationScore": 0.0,
                "createdAt": add_seconds(started_at, 3),
            },
        ],
        resolved_at=resolved_at,
    )
    bot_resolved_count += 1
    created_message_ids.append({"label": "rate-limits-up", "messageId": conv.messages[1].id})

    # 6. ESCALATED / LOW_CONFIDENCE -- Guest asks something docs don't cover well.
    started_at = days_ago(6, 13, 10)
    user_msg = "Can Loopline automatically migrate all my existing projects and tasks from Asana?"
    answer = (
        "I couldn't find documentation confirming an automated Asana migration tool. Loopline supports "
        "CSV/JSON import and manual project setup, but I'm not fully confident there's a one-click Asana "
        "migration path — let me get a human to confirm the best approach for your workspace."
    )
    sources = [cite("Data Export", "Export File Formats")]
    seed_conversation(
        session,
        "seed-session-6",
        None,
        ConvStatus.ESCALATED,
        started_at,
        [
            {"role": MsgRole.USER, "content": user_msg, "createdAt": started_at},
            {
                "role": MsgRole.ASSISTANT,
                "content": answer,
                "citations": sources,
                "confidence": 0.52,
                "sentiment": "neutral",
                "frustrationScore": 0.15,
                "createdAt": add_seconds(started_at, 6),
            },
        ],
        escalation={
            "reason": EscalationReason.LOW_CONFIDENCE,
            "reasonDetail": (
                'Escalated due to trigger "low_confidence" (router intent: features, sentiment: neutral, '
                "frustration: 0.15). Retrieval confidence 0.55 / answer confidence 0.5 — no doc directly "
                "covers Asana migration."
            ),
            "suggestedReply": (
                "Hi! We don't have a fully automated Asana migration tool today, but I'd love to help you move "
                "over manually via CSV/JSON import, or loop in our import specialists for a white-glove migration "
                "if you have a large workspace. Could you tell me roughly how many projects/tasks you're moving?"
            ),
            "retrievedSources": sources,
            "suppressedAnswer": False,
            "status": EscalationStatus.PENDING,
            "createdAt": add_seconds(started_at, 6),
        },
    )
    escalated_count += 1

    # 7. ESCALATED / SENTIMENT -- Jane is frustrated even though the answer was solid.
    started_at = days_ago(5, 15, 30)
    user_msg = (
        "This is the THIRD time sync has failed on me this week and I've lost an hour of work again. "
        "I'm honestly about to cancel because I can't trust this tool to keep my data."
    )
    answer = (
        'I completely understand the frustration — repeated sync failures are serious. The "Changes not '
        'syncing" banner means the app couldn\'t reach our servers; your edits are queued locally and sync '
        "automatically once connectivity returns, so nothing should be lost, but conflicting edits resolve "
        "using last-write-wins per field. I'm bringing in a teammate to look at your account directly given "
        "how often this has happened."
    )
    sources = [cite("Sync Errors", "Changes not syncing")]
    seed_conversation(
        session,
        "seed-session-7",
        jane.id,
        ConvStatus.ESCALATED,
        started_at,
        [
            {"role": MsgRole.USER, "content": user_msg, "createdAt": started_at},
            {
                "role": MsgRole.ASSISTANT,
                "content": answer,
                "citations": sources,
                "confidence": 0.88,
                "sentiment": "angry",
                "frustrationScore": 0.82,
                "createdAt": add_seconds(started_at, 7),
            },
        ],
        escalation={
            "reason": EscalationReason.SENTIMENT,
            "reasonDetail": (
                'Escalated due to trigger "sentiment" (router intent: troubleshooting, sentiment: angry, '
                "frustration: 0.82). Retrieval confidence 0.9 / answer confidence 0.88 — the answer itself "
                "was well-grounded, but frustration crossed the escalation threshold, so a human should still "
                "reassure this customer."
            ),
            "suggestedReply": (
                "Hi Jane — I'm really sorry sync has failed on you three times this week, that's not the "
                "experience we want. I've pulled up your account and I'm digging into the sync logs now to find "
                "the root cause rather than just the general troubleshooting steps. I'll follow up within the hour."
            ),
            "retrievedSources": sources,
            "suppressedAnswer": False,
            "status": EscalationStatus.PENDING,
            "createdAt": add_seconds(started_at, 7),
        },
    )
    escalated_count += 1

    # 8. ESCALATED / EXPLICIT_REQUEST -- Guest just wants a human.
    started_at = days_ago(4, 9, 0)
    user_msg = "Can I just talk to a real person please, I don't want to deal with a bot."
    seed_conversation(
        session,
        "seed-session-8",
        None,
        ConvStatus.ESCALATED,
        started_at,
        [
            {"role": MsgRole.USER, "content": user_msg, "createdAt": started_at},
            {
                "role": MsgRole.ASSISTANT,
                "content": "",
                "citations": [],
                "confidence": None,
                "sentiment": "neutral",
                "frustrationScore": 0.4,
                "createdAt": add_seconds(started_at, 2),
            },
        ],
        escalation={
            "reason": EscalationReason.EXPLICIT_REQUEST,
            "reasonDetail": (
                'Escalated due to trigger "explicit_request" (router intent: other, sentiment: neutral, '
                "frustration: 0.4). Customer explicitly asked to speak with a human agent."
            ),
            "suggestedReply": "Hi! Thanks for your patience — I'm a human agent now. What can I help you with today?",
            "retrievedSources": [],
            "suppressedAnswer": True,
            "status": EscalationStatus.CLAIMED,
            "claimedByAgentId": agent.id,
            "createdAt": add_seconds(started_at, 2),
        },
    )
    escalated_count += 1

    # 9. ESCALATED / SENSITIVE_BILLING_DISPUTE -- Bob, past_due enterprise account.
    started_at = days_ago(2, 17, 45)
    user_msg = (
        "I was charged $1,200 on my Enterprise plan but I already downgraded my seats last month — I want "
        "this reversed immediately or I'm disputing the charge with my bank."
    )
    sources = [cite("Refunds and Billing Disputes", "Disputed or Unauthorized Charges")]
    seed_conversation(
        session,
        "seed-session-9",
        bob.id,
        ConvStatus.ESCALATED,
        started_at,
        [
            {"role": MsgRole.USER, "content": user_msg, "createdAt": started_at},
            {
                "role": MsgRole.ASSISTANT,
                "content": "",
                "citations": [],
                "confidence": None,
                "sentiment": "negative",
                "frustrationScore": 0.7,
                "createdAt": add_seconds(started_at, 2),
            },
        ],
        escalation={
            "reason": EscalationReason.SENSITIVE_BILLING_DISPUTE,
            "reasonDetail": (
                'Escalated due to trigger "sensitive_billing_dispute" (router intent: billing, sentiment: negative, '
                "frustration: 0.7). Customer (Bob Nguyen, enterprise, past_due, last invoice $1,200 Enterprise) is "
                "disputing a charge and threatening a chargeback — routed straight to a human without an automated answer."
            ),
            "suggestedReply": (
                "Hi Bob — I'm sorry for the billing confusion, and I want to get this sorted before it becomes a "
                "chargeback. I can see your account shows Enterprise/past_due with a $1,200 invoice. Let me review "
                "your seat-downgrade timing against that invoice right now and get back to you today with either a "
                "correction or a clear explanation."
            ),
            "retrievedSources": sources,
            "suppressedAnswer": True,
            "status": EscalationStatus.PENDING,
            "createdAt": add_seconds(started_at, 2),
        },
    )
    escalated_count += 1

    print(f"Conversations created: {bot_resolved_count} bot-resolved, {escalated_count} escalated.")
    return created_message_ids


def seed_feedback(session, message_ids: list[dict]) -> None:
    by_label = {m["label"]: m["messageId"] for m in message_ids}

    session.add(Feedback(message_id=by_label["data-export-up"], rating=Rating.UP, flagged_for_review=False))
    session.add(
        Feedback(
            message_id=by_label["sso-down-flagged"],
            rating=Rating.DOWN,
            comment="This didn't actually fix our SSO login issue — the ACS URL was already correct.",
            flagged_for_review=True,
        )
    )
    session.add(Feedback(message_id=by_label["rate-limits-up"], rating=Rating.UP, flagged_for_review=False))
    session.flush()

    print("Feedback created: 2 UP, 1 DOWN (flagged for review).")


def main() -> None:
    create_all()

    with session_scope() as session:
        print("Resetting existing demo data (docs/chunks are kept, upserted by title)...\n")
        reset_demo_data(session)

        cite = seed_docs(session)
        agent = seed_agent_user(session)
        jane, bob = seed_customers(session)
        message_ids = seed_conversations(session, jane, bob, agent, cite)
        seed_feedback(session, message_ids)

        doc_count = session.query(Document).count()
        customer_count = session.query(Customer).count()
        conversation_count = session.query(Conversation).count()
        escalation_count = session.query(Escalation).count()
        feedback_count = session.query(Feedback).count()

        print("\nSeed summary:")
        print(f"  Documents:     {doc_count}")
        print(f"  Customers:     {customer_count}")
        print(f"  Conversations: {conversation_count}")
        print(f"  Escalations:   {escalation_count}")
        print(f"  Feedback:      {feedback_count}")
        print("\nDemo login (agent role): agent@loopline.dev / demo1234")
        print("Demo login (admin role): admin@loopline.dev / admin1234")


if __name__ == "__main__":
    main()
