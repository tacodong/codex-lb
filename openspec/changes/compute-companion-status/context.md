# Compute companion status

The companion owns execution, accounts and credentials. The dashboard only reads one document from it.

## Contract

`GET <base URL>/v1/status` with `Authorization: Bearer <token>` returns:

```json
{
  "schema_version": 1,
  "checked": "2026-01-01T00:00:00Z",
  "accounts": [
    {
      "alias": "builder", "state": "ready", "plan": "team", "slots": 2, "busy": 1,
      "windows": [{"minutes": 10080, "remaining": 61, "reset": "2026-01-05T00:00:00Z"}]
    }
  ],
  "jobs": [
    {
      "id": "runner-1", "kind": "runner", "account": "builder", "state": "running",
      "created": "2026-01-01T00:00:00Z", "started": "2026-01-01T00:00:05Z",
      "finished": null, "receipt": null
    }
  ]
}
```

`checked` is the time of the last account check. A companion that has not checked yet sends null, which reads as unavailable. A task maps to the panel's existing agent task label and a runner to a GitHub runner label, so the dashboard response keeps its shape.

## Decisions

- An incomplete or unusable configuration shows the tab as unavailable. It does not stop startup, because a settings validation error prints the configured values and would stop inference over a status panel.
- Plain HTTP is accepted only for loopback, because the request carries a bearer token.
- Failures log the exception type only. Exception messages can contain the URL or remote text.
- There is no extra cache. The tab already polls every 30 seconds and a request ends after three seconds.
- Both settings are instance topology. Each replica may reach its own companion, and a token belongs to its URL.
- Requests use the shared HTTP client and therefore the process's outbound proxy variables. Add the companion's host to `NO_PROXY` to reach it directly, including a loopback address.
