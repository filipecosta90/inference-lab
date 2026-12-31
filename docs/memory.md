# Agent- and provider-neutral operational memory

Agents use one shared contract regardless of model, framework or storage provider.
Codex, Claude Code, Mistral Vibe and future runtimes call the same JSON CLI or Python
`MemoryBackend` protocol. Redis Iris remains the initial shared-service adapter;
its SDK/MCP types, API keys, embeddings and physical IDs do not define lab records.
Git commits and checksummed artifacts remain canonical scientific evidence.

Status: CPU-tested against SQLite and a mock Iris transport. Iris is not provisioned
or live-tested. Research execution requires a successful search of the designated
shared project history; a newly initialized empty development database does not
fulfill that requirement. Preparation of code and documentation can continue.

## Stable application boundary

`scripts/memory_contract.py` defines version 1:

| Operation | Input | Output |
| --- | --- | --- |
| `search` | Nonempty query, limit 1–100, configured owner/namespace | JSON envelope: schema version, provider, scope, query, limit, retrieval mode, coverage, portable records |
| `record` | Evidence-backed JSON record | The normalized record after a successful create; existing IDs cannot be replaced |

The contract separates shared scope (`LAB_MEMORY_OWNER`, `LAB_MEMORY_NAMESPACE`)
from writer identity (`LAB_AGENT_ID`). Agents sharing a project use the same scope
and different credentials. Identity is an arbitrary label, not a hard-coded list
of agent vendors. Attribution is not authentication: actual credentials and
service/OS access controls enforce authorization. Replaying a record preserves its
original author; it does not prove that the claimed author made the original write.

Records have `schema_version: 1`, `id`, `experiment_id`, `text`, `author`,
`git_commit`, `git_url` and `artifacts` (`uri` and SHA-256 per item). Legacy input
without schema version or author is normalized on create. Additional JSON fields
are preserved, so hypothesis/category/decision metadata can travel with evidence.
The record ID is immutable within owner/namespace. A correction gets a new ID and
can identify the superseded record in additional metadata; history is not overwritten.

Git URLs may use any HTTPS Git host and must contain the full commit SHA as a path
segment. Validation checks syntax, not remote existence or scientific truth.
Do not include credentials, temporary signed URLs or private data in records.

Save normalized JSON records beside their Git-backed evidence. They can be replayed
into another adapter using `record`, preserving author, IDs and checksums. Search
is **top-k retrieval, not a complete export**. Full-store enumeration, transactional
bulk migration, delete/update and a common MCP server are not implemented. A future
migration must enumerate and reconcile the complete corpus using provider tooling;
never export only search hits and call that a backup. Old Iris records without the
portable `lab_record` attribute require explicit migration; the adapter rejects
them instead of silently omitting evidence.

## Provider-neutral CLI

Copy `.env.example` to a secret file outside Git and load it with your secret
manager. The client reads environment variables; it does not auto-load files.
Use the common commands in all agent workflows and experiment manifests:

```sh
python3 -m scripts.memory search 'HOP-003 Hopper MXFP4 decode prior failures'
python3 -m scripts.memory record record.json
```

The CLI returns JSON on stdout and a nonzero exit code on failure. An outage,
invalid response or missing configuration must never become an empty successful
search. Provider selection is explicit through `LAB_MEMORY_BACKEND` (defaults to
`iris`); unknown providers fail. There is no failover to a different memory corpus.

All result envelopes label retrieval mode and provider; lexical scores and semantic
scores are not interchangeable. Search several related queries and follow Git
references before starting an experiment. Save the query, scope, provider, retrieval
mode and a checksum of the returned envelope in the experiment evidence.

## Iris adapter

Set `LAB_MEMORY_BACKEND=iris`, shared owner/namespace and an individual agent ID.
Set `IRIS_AGENT_MEMORY_URL`, `IRIS_AGENT_MEMORY_STORE_ID` and that agent's separate
`IRIS_AGENT_MEMORY_API_KEY`. The adapter maps lab scope to Iris owner/namespace
filters **before** retrieval. It stores the complete portable record in attributes
and derives a scoped physical ID; those vendor IDs never escape into lab evidence.

The [Iris MCP documentation](https://redis.io/docs/latest/develop/ai/context-engine/agent-memory/mcp/)
specifies Streamable HTTP and store write permission even for search. Verify the
live schemas and permissions before activation. The transport verifies HTTPS,
refuses redirects, discovers tools, and rejects tool/partial errors. Each create
command has a new request idempotency key, distinct from the immutable record ID.
After an uncertain network write, reconcile the record rather than claiming success.

`scripts.iris` remains a low-level diagnostic/legacy client. Use `scripts.memory`
for agent-facing operations; direct low-level writes bypass the scoped physical-ID
mapping and need migration before neutral retrieval. To inspect tools, set legacy
`IRIS_OWNER_ID`, `IRIS_NAMESPACE_ID`, `IRIS_AGENT_ID` to the corresponding lab values
and run `python3 -m scripts.iris tools`.

Before sending project data, verify European region availability, data/backups/logs
residency, embedding/extraction subprocessors, TLS and actual scopes. Verify
revocation and cross-agent access in a disposable namespace with separate keys.
Keep service credentials in connection settings, outside Git, instructions and logs.
Service provisioning, residency review and live acceptance remain outstanding.

## Local reference adapter

SQLite is explicitly available for CPU development and same-machine sharing. It
has no server credentials, network transport, semantic embeddings or distributed
access control. Protect the file with OS permissions; use local storage, not a
network filesystem. It scans the scoped records for lexical query terms and ranks
by term matches with stable ID tie-breaking. This is not a scalable vector index.

```sh
export LAB_MEMORY_BACKEND=sqlite
export LAB_MEMORY_OWNER=inference-lab-dev
export LAB_MEMORY_NAMESPACE=fixtures
export LAB_AGENT_ID=any-agent-runtime
export LAB_MEMORY_SQLITE_PATH="$PWD/.memory/dev.sqlite"
python3 -m scripts.memory init-local
python3 -m scripts.memory search 'HOP-003'
```

Initialization is a separate explicit command. A missing database during search
fails; a path typo must not create an apparently valid empty project history.
SQLite transactions enforce duplicate-ID rejection and scope isolation. Local
files are ignored by Git. Switching backends is an explicit corpus decision,
not an outage workaround. Iris remains the designated project service until an
alternative is deliberately adopted and the historical corpus is reconciled.

## Adapter acceptance

Run the same behavioral contract tests for every adapter: cross-agent retrieval,
scope isolation, immutable IDs, attribution and custom-field preservation through
JSON replay, evidence validation, and failure distinct from empty search. Test
provider-specific transport separately. Mock results do not prove live compatibility.
New adapters implement `MemoryBackend` and register in `from_environment`; research
code, records and agent instructions should not change when storage changes.

## Offline research with committed Git history

For the owner-authorized CPU work while Iris is deferred, select the local Git
corpus explicitly in the current shell. The default provider remains unchanged.

```sh
export LAB_MEMORY_BACKEND=git LAB_MEMORY_OWNER=inference-lab
export LAB_MEMORY_NAMESPACE=research LAB_AGENT_ID=codex
python3 -m scripts.memory search 'BLK-015 CPU Apple M6 prefix eviction failures'
```

Search reads only the committed records under `history/OWNER/NAMESPACE/`.
Each search verifies SHA-256 against the referenced Git blobs and reports
the history commit and number of records scanned. Fetch full history first
when using another checkout. Missing history, evidence or checksums fail closed.
Use `git:/relative/path` artifact URIs. The HTTPS repository URL identifies
the origin and commit. Unpublished commits are resolvable in the local clone only.

`python3 -m scripts.memory record FILE` creates a JSON file for review. Commit
the evidence first and the memory file separately. The entry becomes searchable
after committing. Git permissions and review govern access. This local corpus
covers indexed lab evidence only, with lexical retrieval and no remote sync.
Keep private reports and credentials out of the index. Reconcile this history
explicitly before enabling a hosted provider.
