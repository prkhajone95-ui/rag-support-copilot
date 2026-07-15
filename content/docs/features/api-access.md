# API Access

## Availability

API access is available on Team and Enterprise plans. Free plan workspaces do not have API access.

## Generating an API Key

Go to Settings > Developer > API Keys and click "Generate New Key." Each key is shown only once at creation time — store it securely, as Loopline cannot retrieve a lost key for you (you would need to revoke it and generate a new one).

Team plans can create up to 3 active API keys per workspace; Enterprise plans have no limit.

## Authentication

Include your API key in the `Authorization` header as a Bearer token on every request:

```
Authorization: Bearer <your-api-key>
```

## Rate Limits

Team plan API keys are limited to 100 requests per minute. Enterprise plan API keys are limited to 1,000 requests per minute. Exceeding the limit returns an HTTP 429 response with a `Retry-After` header.

## Revoking a Key

Revoke a key immediately from Settings > Developer > API Keys by clicking "Revoke" next to it. Revocation is immediate and cannot be undone — any integration using that key will start failing right away, so rotate keys in your integration before revoking the old one.

## Webhooks

Enterprise plans can additionally configure outgoing webhooks (Settings > Developer > Webhooks) to receive real-time events for task creation, status changes, and comments.
