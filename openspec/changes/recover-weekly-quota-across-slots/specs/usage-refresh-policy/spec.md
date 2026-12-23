## ADDED Requirements

### Requirement: Weekly recovery follows the quota when its reporting field changes

When the persisted cooldown is uniquely anchored to a post-block weekly usage sample, the scheduler SHALL compare adjacent weekly samples recorded after that block across the primary and secondary fields. Cross-field samples MUST explicitly report the weekly duration. The scheduler MUST require the existing temporal reset checks and available quota in the latest weekly sample before clearing the cooldown. The recovery write MUST retain the existing compare-and-set checks.

#### Scenario: Weekly quota moves from secondary to primary on reset

- **GIVEN** the persisted cooldown matches the exhausted secondary weekly sample's deadline
- **WHEN** the next weekly sample arrives in the primary field and confirms the weekly quota reset
- **THEN** the scheduler clears the stale cooldown if the latest weekly quota is available and no current exhausted short window blocks recovery

#### Scenario: A different window cannot clear the cooldown

- **GIVEN** a persisted cooldown matches a short-window sample
- **WHEN** a weekly sample with available quota moves to another field
- **THEN** that weekly transition does not clear the short-window cooldown
