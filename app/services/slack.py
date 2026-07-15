"""Port of src/lib/slack.ts -- fire-and-forget escalation webhook notification."""

import httpx

from app.config import settings


async def notify_escalation(conversation_id: str, reason: str, customer_snippet: str) -> None:
    webhook_url = settings.slack_webhook_url

    if not webhook_url:
        print(f"[slack] SLACK_WEBHOOK_URL not set, skipping notification {conversation_id} {reason}")
        return

    try:
        conversation_url = f"{settings.nextauth_url or ''}/dashboard/conversations/{conversation_id}"

        payload = {
            "blocks": [
                {
                    "type": "header",
                    "text": {"type": "plain_text", "text": f"Escalation: {reason}", "emoji": True},
                },
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": f"*Customer said:*\n>{customer_snippet}"},
                },
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": f"<{conversation_url}|View conversation>"},
                },
            ]
        }

        async with httpx.AsyncClient() as client:
            res = await client.post(webhook_url, json=payload, timeout=10)

        if res.status_code >= 400:
            print(f"[slack] webhook responded with {res.status_code}: {res.text}")
    except Exception as err:  # noqa: BLE001 - fire-and-forget, errors are swallowed
        print(f"[slack] failed to send escalation notification: {err}")
