## ADDED Requirements

### Requirement: Retired runner history
The dashboard SHALL preserve capacity and history when a finished runner reports the terminal retired state.

#### Scenario: Read a retired runner
- **WHEN** the current snapshot includes a retired job
- **THEN** the API returns current capacity and the retired job unchanged
