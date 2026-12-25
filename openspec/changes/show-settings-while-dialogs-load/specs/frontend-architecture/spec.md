## ADDED Requirements

### Requirement: Loading API key dialogs does not hide Settings
The Settings page SHALL show its content while the code for the API key create and edit dialogs is still loading. The dialogs MUST NOT trigger the route's loading status.

#### Scenario: Dialog code is still loading
- **WHEN** an operator opens Settings and the dialog code has not finished loading
- **THEN** the API key section, including its "Create key" button, is visible
- **AND** the route's loading status is not shown
