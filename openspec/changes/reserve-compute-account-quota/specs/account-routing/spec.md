## ADDED Requirements

### Requirement: Interactive quota reserves for compute seats

The proxy SHALL support optional operator configuration for compute and weekly-only account plans and their remaining-quota thresholds. The policy SHALL preserve request account scope, upstream model eligibility and explicit Preserve status. With the policy absent, routing SHALL retain its existing behavior.

#### Scenario: Weekly-only crossover

- **GIVEN** an eligible weekly-only account above the configured weekly crossover
- **WHEN** the proxy selects a fresh foreground route using Capacity weighted
- **THEN** it prefers the weekly-only account ahead of an eligible compute account with both windows above reserve
- **AND** it prefers the compute account ahead of a weekly-only account at or below crossover

#### Scenario: Compute reserve is protected

- **GIVEN** a configured compute account with either applicable standard window at or below its reserve, missing, expired or stale
- **WHEN** the proxy selects a new standard-quota route
- **THEN** it excludes that compute account from initial selection and fallback
- **AND** an eligible weekly-only account can serve foreground overflow below crossover

#### Scenario: Existing upstream owner

- **GIVEN** a request with verified account-bound continuation on a compute seat
- **WHEN** the seat crosses the reserve
- **THEN** the proxy SHALL preserve its continuation ownership and apply ordinary owner-specific eligibility
