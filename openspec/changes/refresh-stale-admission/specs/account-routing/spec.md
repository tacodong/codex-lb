## ADDED Requirements

### Requirement: Selection retries refresh conflicting account state
After a conditional selection status write loses a race, sticky and unbound selection MUST discard stale local selection inputs before retrying within the existing attempt budget. They MUST release provisional leases and apply current policy, ownership and caps on reselection.

#### Scenario: Concurrent reset leaves capacity
- **WHEN** another selector has already committed an expired account's recovery and a stream slot remains
- **THEN** the losing selector reloads and can lease the recovered account

#### Scenario: The competing change prevents admission
- **WHEN** the current account is paused or has no remaining lease capacity
- **THEN** the retry cannot admit that account or leak its provisional lease
