## ADDED Requirements

### Requirement: Dashboard API key usage includes a cache hit ratio

The API key list `usageSummary` and `GET /api/api-keys/{key_id}/usage-7d` SHALL return `cacheHitRatio`, the cached input tokens divided by all input tokens over the same requests as the other totals, rounded to four decimal places. Cached input tokens MUST be clamped to the input total before the division. A request without a reported cached count MUST count as uncached input.

`cacheHitRatio` MUST be `null` when the input total or the cached total is zero, because stored totals cannot distinguish a cache miss from an unreported cached count.

#### Scenario: Ratio covers the same window as the totals

- **GIVEN** a key with 130 input tokens, 21 of them cached, in the last 7 days
- **AND** an older request with 500 input tokens, 50 of them cached
- **WHEN** a client loads the key's 7-day usage and the API key list
- **THEN** the 7-day `cacheHitRatio` is `0.1615`
- **AND** the list `usageSummary.cacheHitRatio` is `0.1127`

#### Scenario: Nothing cached

- **WHEN** a key has input tokens and no cached input tokens
- **THEN** `cacheHitRatio` is `null`
