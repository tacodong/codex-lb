## Why

Operators tune clients and routing per API key, and prompt-cache reuse drives both cost and quota. The dashboard shows a cached token count per key but not what share of input it is, so keys with different traffic cannot be compared.

## What Changes

- Add `cacheHitRatio` to the API key list `usageSummary` and to `GET /api/api-keys/{key_id}/usage-7d`.
- Show it next to the cached count in the API key table and the key detail.

## Impact

- Affected specs: api-keys, frontend-architecture
- Affected code: `app/modules/api_keys`, API key table and key detail components
- No migration, setting or change to `/v1/usage`. The ratio uses totals that are already stored.
