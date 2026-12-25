## Why
The Cloud Compute tab hides the test counts of every free-form task. It also reports the whole tab as unavailable when a dispatcher stores a recovery note in a job's result field.

## What Changes
- Show the counts of free-form tasks, and whether each job passed or failed. Their conversation link stays hidden.
- Treat an incomplete result as no result instead of rejecting the whole status.

## Impact
- Affected specs: cloud-compute-status
- Affected code: Cloud Compute status reader and tab
