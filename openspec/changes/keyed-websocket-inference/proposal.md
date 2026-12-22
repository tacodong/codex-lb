# WebSocket-first API key admission

HTTP upstream transport selection does not require a persistent downstream connection.
Allow an operator to select WebSocket-only text generation for authenticated clients,
with narrow compatibility exceptions for integrations without a Responses socket.
Preserve the existing behavior unless a deployment explicitly enables the policy.
