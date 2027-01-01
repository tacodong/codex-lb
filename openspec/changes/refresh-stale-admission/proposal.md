## Why
Concurrent selectors can race to recover a reset account. A failed conditional write proves the cached status snapshot is stale, but bounded reselection can reuse it until exhaustion.

## What Changes
Refresh local selection inputs after a status conflict. Preserve the attempt limit, ownership, policy checks, and existing WebSocket replay boundaries.

## Impact
- Affected specs: account-routing
- Affected code: shared sticky and unbound selection persistence
