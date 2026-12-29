## Why

Interactive traffic can consume the short-window allowance needed by native compute jobs.

## What changes

- Add an opt-in policy that prefers weekly-only seats above the weekly crossover, then admits dual-window compute seats above their reserves, then allows weekly-only overflow.
- Apply the reserve to new proxy admissions without revoking ownership of existing upstream continuations.

## Impact

- Affects proxy selection for explicitly configured account plans.
- Uses existing quota history and routing policy precedence without changing durable account status.
