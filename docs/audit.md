# Architecture audit

Audit date: 2026-11-24. Scope: repository README, draft preparation and validation,
publisher, their tests, generators, prompts, and project plan. No code or Telegram
publication was part of the audit.

## Findings

- Ingestion and digest generation are planned but not implemented.
- Markdown drafts and publisher JSON are separate manually maintained formats.
- Both tools enforce Telegram length limits, but at different representations:
  the draft checker counts Markdown source conservatively, while publisher counts
  visible text after parsing its HTML subset.
- The publisher has no persistent delivery ledger or parallel-run lock. A retry can
  duplicate already accepted messages; the operator must inspect the destination.
- `all-gen-tgpost-public-reader.sh` and `all-gen-tg-archive-adapter.sh` create
  prompts under `.AI/prompts/`; that directory is absent in the audited checkout.
  Related prompts currently exist at repository root. Generator scripts are not
  implementations of the proposed tools.
- `tg-news-digester-dbt-v2.zip` (moved to `.stashed/.backups/` on 2027-01-01) contains another copy of the publisher and release
  files, so it may drift from the working tree.
- Working tree has a deleted tracked draft plus numerous untracked project files.
  Review this state before any staging, commit, or remote operation.

## Test evidence

- Draft checker: 3 tests passed.
- Publisher: 10 tests passed; network calls are mocked.
- Publisher preview of the bundled JSON completed without network access.
- Draft `v1.md` exceeds its configured post limit (4312/4096 UTF-16 units).
  `v2.md` passes: post 3979/4096, comment 647/4096.

No live Telegram fetch, Telegram Archive read, macOS clipboard check, or send was
performed. See [current workflows](workflows.md) and the
[prioritized backlog](../.ai/TODO.md).
