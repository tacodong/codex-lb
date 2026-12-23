## Why

The stability branch can select a usage sample within the persisted block's second, then reject it during reconciliation even when a later sample proves the same deadline.

## What Changes

Apply upstream #2710's timestamp boundary to stability's cross-field weekly recovery. Preserve ambiguity checks and the guarded status write.
