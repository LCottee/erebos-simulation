# Langfuse tracing

Tracing is opt-in and intended for local development. It does not change
simulation state, replay, or the player API.

## Local setup

1. Start a Langfuse instance by following Langfuse's self-hosting guide.
2. Create a project and copy its public key and secret key.
3. Set `HA_TRACING=langfuse`, `LANGFUSE_PUBLIC_KEY`,
   `LANGFUSE_SECRET_KEY`, and `LANGFUSE_HOST`.
4. Start the backend with `--dev`.

Create a run and open:

`http://127.0.0.1:47613/v1/dev/runs/<run-id>/trace`

The route is available only in developer mode.

## Privacy

Do not point tracing at a hosted service with NPC prompts unless you
intend to share those prompts. Prompt sections may contain secrets and
debrief material. The tracer never receives the remote provider key,
the backend bearer token, or blocked player text.
