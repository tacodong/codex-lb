## ADDED Requirements

### Requirement: API key usage shows the cache hit rate

The API key table and the selected key's details SHALL show `cacheHitRatio` as a percentage with at most one decimal place next to the cached token count. When `cacheHitRatio` is `null`, they MUST show only the cached token count and MUST NOT show a 0% rate.

#### Scenario: Key with cached input

- **WHEN** a key has 57,000 cached input tokens and a `cacheHitRatio` of `0.9532`
- **THEN** its usage shows `57K cached (95.3% hit)`

#### Scenario: Key without a ratio

- **WHEN** a key has no cached input tokens and a `cacheHitRatio` of `null`
- **THEN** its usage shows `0 cached` without a percentage
