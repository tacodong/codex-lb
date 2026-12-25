## ADDED Requirements

### Requirement: Job results show the outcome
The dashboard SHALL show a job's exit status, duration and test counts, and label the result as failed when the exit status or the failure count is not zero, and as passed otherwise. This SHALL include free-form tasks, whose conversation link MUST stay hidden. Any other field in a result MUST NOT reach the response.

#### Scenario: Free-form task with counts
- **WHEN** a free-form task has a result with exit status, duration, tests, skipped and failed
- **THEN** the tab shows them with a passed or failed label and no conversation link

#### Scenario: Incomplete result
- **WHEN** a job's result field lacks any of those five values
- **THEN** the job is shown without a result and the rest of the status stays available
