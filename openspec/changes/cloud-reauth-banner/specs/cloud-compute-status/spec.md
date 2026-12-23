## ADDED Requirements

### Requirement: Explain Cloud enrollment prerequisites
The dashboard SHALL identify LB accounts requiring re-authentication and link to each matching account. It SHALL distinguish quota limits from sign-in failures.

#### Scenario: Account requires re-authentication
- **WHEN** a readable account matches a Cloud seat and requires re-authentication
- **THEN** the banner links to that account and the card explains the prerequisite instead of offering Cloud sign-in

#### Scenario: Quota hold
- **WHEN** only rate or quota limits apply
- **THEN** the card explains the limit and the page omits the re-authentication banner

#### Scenario: Missing permission or ambiguous identity
- **WHEN** no authorized unique account match exists
- **THEN** the page exposes no account-specific recovery link
