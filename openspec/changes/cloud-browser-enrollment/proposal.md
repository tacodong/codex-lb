## Why

Account owners need a browser path to connect existing Cloud accounts from their own devices. The workstation launcher depends on operator access.

## What Changes

- Move the existing Cloud Compute panel to its own permission-gated tab.
- Add opt-in local device enrollment and reconnect with the dispatcher owning verification and credentials.
- Retain the read-only snapshot, job links and existing account permissions.

## Impact

- Affected specs: cloud-compute-status
- Affected code: dashboard API and navigation, dispatcher socket contract.
