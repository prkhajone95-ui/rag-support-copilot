# Data Export

## Exporting a Single Project

Open the project, click the "..." menu in the top right, and choose "Export." You can export as CSV (tasks and fields only) or JSON (includes comments, attachments metadata, and history). Exports are generated on-demand and downloaded directly — they are not emailed.

## Exporting Your Entire Workspace

Workspace Owners can request a full export from Settings > Workspace > Export Data. Full exports include all projects, tasks, comments, and member lists, but not file attachments themselves (attachments are provided as a list of download links, since the total size can be very large). Full exports are generated asynchronously and you'll receive an email with a download link within 24 hours; the link expires after 7 days.

## Export File Formats

- CSV exports use UTF-8 encoding with a header row; multi-line comments are quoted per RFC 4180.
- JSON exports follow Loopline's public export schema, versioned in the file itself (`"exportSchemaVersion"`), so scripts consuming exports can detect schema changes over time.

## What's Not Included in Exports

Exports do not include other members' private draft comments, workspace billing history (available separately under Settings > Billing > Invoice History), or audit logs (Enterprise plans can request audit log exports separately by contacting support).

## Closing Your Account

If you're closing your Loopline account, we strongly recommend exporting your data first — once an account is deleted, data is permanently removed after a 30-day recovery window and cannot be restored afterward. Deleting your account is a separate step from canceling your subscription; canceling only stops billing, and your data remains accessible (read-only) until you either resubscribe or delete the account.
