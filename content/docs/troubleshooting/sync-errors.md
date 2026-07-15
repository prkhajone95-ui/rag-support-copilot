# Sync Errors

## "Changes not syncing" Banner

This banner appears when the Loopline app cannot reach our servers. It does not mean your changes are lost — they're queued locally and will sync automatically once connectivity is restored. You can keep working offline in the meantime; conflicting edits are resolved using last-write-wins per field once you're back online.

## Mobile App Out of Sync with Web

1. Pull down on the task list to force a manual refresh.
2. Check you're logged into the same workspace on both devices — Loopline accounts can belong to multiple workspaces, and the mobile app remembers the last workspace you viewed.
3. If the issue persists, log out and back in on the mobile app; this forces a full resync rather than an incremental one.

## Integration Sync Delays

GitHub and Slack integration events are normally reflected in Loopline within a few seconds. During GitHub or Slack platform outages (rare, but outside Loopline's control), events may be delayed or, in extended outages, need to be manually resynced from Settings > Integrations > [integration] > "Resync Now."

## Duplicate Tasks After Sync

Duplicate tasks can occur if the same task is created offline on two devices before either syncs. Loopline does not currently auto-merge duplicates — you'll need to manually delete the extra copy and, if needed, copy over any comments from it first.

## Real-Time Collaboration Lag

If multiple people editing the same task/board see a delay before seeing each other's changes (more than 2-3 seconds), this is typically a network issue on one collaborator's side rather than a Loopline server issue, since real-time sync uses a persistent connection that degrades gracefully on poor networks rather than failing outright.
