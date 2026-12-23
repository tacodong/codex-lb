## Why

The upstream usage feed can report the same weekly quota in a different field after it resets. The dashboard can show the fresh quota while routing still honors the previous window's deadline.

## What Changes

Use the known weekly duration to recognize the same quota window across primary and secondary fields during anchored cooldown recovery.
