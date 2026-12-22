## ADDED Requirements

### Requirement: Optional WebSocket-first text generation

When configured, the server MUST reject authenticated HTTP text generation
on Responses and Chat Completions with 403 and code `websocket_required`
unless the key ID and operation both match. Invalid policy MUST prevent
startup. Unconfigured servers MUST keep their existing behavior.

#### Scenario: Restricted request
- **WHEN** a valid key submits HTTP generation, including trailing slashes or native Codex aliases
- **THEN** the server rejects it before reserving usage or contacting a provider

#### Scenario: HTTP-only application
- **WHEN** a key has only a Responses exception
- **THEN** Responses HTTP proceeds through native checks while Chat Completions stays restricted

#### Scenario: Other operations
- **WHEN** the request is a WebSocket upgrade, keyless call, internal forward, discovery, upload, usage read or compaction
- **THEN** its existing authentication and routing contracts are preserved
