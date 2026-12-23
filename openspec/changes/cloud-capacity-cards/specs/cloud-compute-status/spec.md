## ADDED Requirements

### Requirement: Capacity independent of templates
Cloud Compute SHALL show account availability independently of the repository template list and keep task details in job history.

#### Scenario: General capacity
- **WHEN** a qualified ready account has no preset checks
- **THEN** its free slots count toward capacity and the card omits template names

#### Scenario: Private task
- **WHEN** a general task is reported
- **THEN** the dashboard shows only operational metadata and omits the private task text, result and thread link
