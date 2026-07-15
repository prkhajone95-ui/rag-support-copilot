# Integrations

## Available Integrations

Loopline integrates natively with:
- **Slack** — get notified of project updates and create tasks directly from Slack messages.
- **GitHub** — link commits and pull requests to Loopline tasks; task status can auto-update when a linked PR merges.
- **Google Calendar** — sync task due dates to a read-only calendar feed.
- **Zapier** — connect Loopline to 5,000+ other apps for custom automations (available on Team and Enterprise plans only).

## Setting Up an Integration

Go to Settings > Integrations, select the integration, and click "Connect." Most integrations use OAuth and will redirect you to authorize access — no API keys are needed for the native integrations listed above.

## Slack Integration Details

Once connected, you can choose which projects post notifications to which Slack channels from Settings > Integrations > Slack > Channel Mapping. You can also enable a slash command (`/loopline create`) to create tasks directly from Slack.

## GitHub Integration Details

Linking is done by adding a Loopline task ID (e.g. `LOOP-142`) to a commit message or PR title. Once linked, the task shows PR status (open, in review, merged) automatically. Merging a linked PR moves the task to "Done" by default, but this can be changed to a different status in Settings > Integrations > GitHub > Automation Rules.

## Disconnecting an Integration

Disconnecting an integration from Settings > Integrations does not delete any tasks or history created while it was connected — it only stops new syncing going forward.
