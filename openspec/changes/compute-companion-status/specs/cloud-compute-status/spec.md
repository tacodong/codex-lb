## ADDED Requirements

### Requirement: Optional compute companion status source
The dashboard SHALL read Cloud Compute status from `GET <base URL>/v1/status` with a bearer token when a companion URL is configured. The companion SHALL then be the only source, on every supported database. When no URL is configured, the PostgreSQL view and enrollment SHALL behave as before. The existing accounts:write permission SHALL gate the status in both cases.

#### Scenario: No companion configured
- **WHEN** the companion URL is unset
- **THEN** the dashboard makes no companion request and returns the same response as before

#### Scenario: Healthy companion
- **WHEN** a configured companion returns a valid version 1 document checked less than two minutes ago
- **THEN** the panel shows its accounts, quota windows and jobs as current, and ignores unknown fields

#### Scenario: Old or future check
- **WHEN** the last account check is two minutes old or older, or lies in the future
- **THEN** the panel shows the data as stale

#### Scenario: Missing optional details
- **WHEN** an account has no workspace or plan, or a job has no commit
- **THEN** the panel omits the missing value and labels runner jobs as GitHub runners

### Requirement: Companion requests fail closed
The dashboard SHALL report unavailable, without accounts or jobs, when the configuration is incomplete or unusable, when `checked` is null, or when the request fails. A timeout of three seconds, a redirect, any status other than 200, a body over 2 MiB, an invalid document and any other schema version SHALL count as failures. The dashboard MUST NOT fall back to the PostgreSQL view, follow redirects or hold a database transaction open during the request.

#### Scenario: Unusable response
- **WHEN** the companion rejects the token, redirects, times out, or returns an oversized, invalid or unsupported document
- **THEN** the dashboard returns an unavailable status and inference is unaffected

#### Scenario: Unusable configuration
- **WHEN** the URL has no token, contains credentials, a query or a fragment, or uses plain HTTP for a host other than loopback
- **THEN** the dashboard sends no request and returns an unavailable status

### Requirement: Companion access is read-only and private
The dashboard SHALL offer no enrollment or other write action for companion accounts and SHALL NOT match them to Codex-LB accounts. The companion URL, token and error text MUST NOT appear in dashboard responses or application logs.

#### Scenario: Enrollment while a companion is configured
- **WHEN** an authorized user requests enrollment while the companion URL is set
- **THEN** the dashboard reports enrollment as unavailable without contacting a dispatcher

#### Scenario: Companion failure
- **WHEN** a companion request fails
- **THEN** the response contains only the unavailable status and the log names only the failure type
