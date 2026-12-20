## Why
Operators need to see hosted jobs alongside account activity without giving the dashboard control of the executor.

## What Changes
- Add an optional read-only Cloud compute view backed by a PostgreSQL view from an independent dispatcher.
- Require account administration permission. Keep execution, prompts and credentials outside the dashboard.

## Impact
- Affected specs: cloud-compute-status
- Affected code: dashboard API, dashboard component, stability image
