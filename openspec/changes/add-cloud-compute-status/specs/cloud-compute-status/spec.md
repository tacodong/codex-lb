## ADDED Requirements

### Requirement: Display isolated cloud workload status
The dashboard SHALL show a read-only Cloud compute panel to account administrators when the dispatcher schema is installed. It SHALL expose only allowlisted operational metadata, mark stale or unavailable data, and never submit work.

#### Scenario: Healthy source
- **WHEN** an account administrator opens the panel with a fresh snapshot
- **THEN** the panel shows seat capacity, quota windows, assignment rules and recent jobs with result links

#### Scenario: Interrupted source
- **WHEN** a configured snapshot is stale, missing or malformed
- **THEN** the panel indicates stale or unavailable status without affecting inference

#### Scenario: Disabled or unauthorized
- **WHEN** the integration is absent or a viewer lacks account administration permission
- **THEN** the dashboard does not display Cloud workload data

#### Scenario: Database read scope
- **WHEN** the configured dashboard reads a Cloud snapshot
- **THEN** it selects the view as cloud_compute_reader inside a savepoint, restores the caller role and fails closed if role selection is denied
