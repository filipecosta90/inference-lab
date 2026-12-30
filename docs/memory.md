# Redis Iris operational memory

Status: not provisioned, no live credentials available, no live validation claimed.
Research execution must wait for a successful prior-experiment search. The initial
repository preparation and source inventory did not execute research experiments.

Use a shared project owner/namespace for retrieval and separate API keys for Codex,
Claude Code and Mistral Vibe. Separate credentials must not accidentally partition
the research record by agent. Record the author in each memory's attributes.

Before use, verify the chosen Redis Cloud product's available European region,
data/backups/logs residency, and any embedding/extraction subprocessors. Confirm
contractual residency rather than inferring it from a hostname. Check the real
key scopes, rotation/revocation and cross-agent access in a disposable namespace.
Keep production data out of test memories.

The [Iris MCP documentation](https://redis.io/docs/latest/develop/ai/context-engine/agent-memory/mcp/)
specifies Streamable HTTP, bearer authentication and a store endpoint under
`/iris/data/v1/agent-memory/stores/<store-id>/mcp`. It currently requires store write
access even for MCP search. Do not promise a read-only MCP search credential;
review whether that scope fits the project before activating the connection.
Initialize and discover tools before calls; use the live tool schemas to confirm
compatibility. Tool-level errors must not be interpreted as empty searches.

## Local configuration

Copy `.env.example` to a secret file outside the repository and populate it through
a secret manager. Load only one agent's key into its process. Never paste secrets
into Git, agent instructions or research artifacts. `.env.example` is documentation;
the client reads environment variables and does not auto-load files.

```sh
python3 -m scripts.iris tools
python3 -m scripts.iris search 'HOP-003 Hopper MXFP4 decode prior failures'
```

The client uses verified HTTPS, refuses redirects, has timeouts and deliberately
omits response bodies from errors. CPU tests exercise protocol/error handling using
a mock transport. They do not prove live service interoperability or residency.

## Memory publication

Create a JSON evidence record with `id`, `experiment_id`, `text`, `git_commit`,
`git_url` (an immutable commit URL) and `artifacts` (each with `uri` and `sha256`).
Then run `python3 -m scripts.iris record record.json`. Use deterministic record IDs;
the create operation refuses to overwrite an existing ID. Confirm partial errors.

Store hypotheses, negative results, architectural decisions, hardware limits and
upstream contributions. Evidence records are concise summaries, never substitutes
for raw measurements. Record exact search queries and checksums of saved search
responses in each run manifest. Do not log secrets or confidential provider data.

Live acceptance: list tools, create a disposable evidence-backed memory with one
agent key, retrieve it with each of the other keys, check owner/namespace isolation,
confirm revocation behavior, and remove disposable records using the live schema.
Save a sanitized acceptance report. Live setup remains an outstanding task.
