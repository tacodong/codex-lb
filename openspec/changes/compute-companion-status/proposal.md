## Why
The Cloud Compute tab reads its status from a PostgreSQL view that an external dispatcher installs in the dashboard's database. Installations on SQLite, and operators who keep the executor's storage separate, cannot use the tab.

## What Changes
- Add an optional HTTP status source, a companion called Codex Compute, configured with a URL and a token.
- Keep the PostgreSQL view and enrollment unchanged while the URL is unset.
- Show companion accounts and jobs in the existing panel, including jobs that run as GitHub runners.

## Impact
- Affected specs: cloud-compute-status
- Affected code: dashboard API and Cloud Compute tab, two optional settings, stability image
