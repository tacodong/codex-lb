## Why
The Settings page stays on its loading status until the API key create and edit dialogs have loaded, even when nobody opens them. The API key section loads them lazily without its own Suspense boundary, so the route's boundary hides the whole page. With slow file loading this also makes the API key flow test fail.

## What Changes
- Show the API key section while its dialogs load.
- Load the dialogs before the API key flow test starts, so its time limits do not depend on disk speed.

## Impact
- Affected specs: frontend-architecture
- Affected code: API key section on the Settings page
