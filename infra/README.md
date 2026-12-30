# Infrastructure approval gate

No provider resources or OpenTofu apply automation are configured yet. No paid
service has been created. The first GPU request must be a concrete reviewed plan,
not an open-ended authorization to research.

Required approval fields: OVHcloud account/project, verified European region,
instance SKU and GPU model/count, maximum wall-clock duration, currency and maximum
**total** expenditure including disk, object storage, transfer, tax where applicable
and billing minimums. Record the exact human approval and expiration in Git without
secrets. The indicative €2.80/hour is not an authoritative live quote.

Before provisioning, implement and test OpenTofu with a pinned OpenStack provider
version/checksum lock, separate state per run, encrypted restricted remote state,
resource tags (experiment, owner, expiry), explicit quantity limits and a reviewed
plan. State files can contain secrets and must never be published. Verify quotas,
image/driver/toolkit compatibility, region and current pricing using the account.

Cleanup must survive agent/process/instance failure: combine normal `tofu destroy`
in the runner's cleanup path with an independent control-plane expiry watchdog.
The watchdog must delete only resources tagged for the approved run. Test success,
timeout, interruption, failed SSH, failed provisioning and watchdog retry paths
before rental. A shell trap or cloud budget alert alone is not a spending cap.
Leave time and budget for billing granularity and cleanup retries. Stop starting
new work before the budget/expiry boundary. Verify deletion and collect billing
evidence; do not mark a run closed merely because `destroy` was invoked.

Artifact storage: choose and verify an OVHcloud European Object Storage endpoint;
use least-privilege per-agent or per-run credentials, TLS, versioning/immutable
object naming and lifecycle rules. Publish only curated scientific artifacts.
Record SHA-256 checksums in Git (an S3 multipart ETag is not a SHA-256). Verify an
upload by reading it back. Account for retained artifacts after GPU deletion.

The initial Redis Cloud adapter needs account access and a region/plan decision.
Configure the designated memory service separately from GPU lifecycle; memory must
survive compute teardown. Provider details stay in adapter/deployment configuration,
not research workflows. Local SQLite is a reference backend, not an outage fallback.

This document is a provisioning specification, **not an implemented cleanup or
cost-control system**. GPU provisioning remains blocked until implementation,
tests and explicit spending approval are complete.
