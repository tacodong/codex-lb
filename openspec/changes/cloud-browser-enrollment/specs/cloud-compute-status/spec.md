## ADDED Requirements

### Requirement: Cloud Compute navigation and device enrollment
The dashboard SHALL gate the Cloud Compute tab and every enrollment operation with accounts:write. It SHALL keep the snapshot read-only, expose only validated device prompts to the initiating authenticated user and use the local dispatcher for native authorization. It SHALL distinguish registration from workload readiness.

#### Scenario: Connect an eligible account
- **WHEN** an authorized user selects a pending account and approves its matching identity and workspace
- **THEN** the tab shows registration followed by capacity and qualification from the refreshed snapshot

#### Scenario: Wrong account or expired operation
- **WHEN** an approval mismatches the intended seat or the device flow expires
- **THEN** the original binding is preserved and the user sees a safe failure

#### Scenario: Missing connection
- **WHEN** the optional enrollment socket is absent
- **THEN** enrollment is unavailable and Cloud status remains readable

#### Scenario: Reconnect
- **WHEN** an authorized user reconnects an idle seat with the same identity and workspace
- **THEN** the dispatcher preserves routing and existing job history
