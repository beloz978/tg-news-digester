# Backlog and status

Updated: 2026-12-30

## Current status

- **Done:** offline preview and confirmed trial-send of the unaccepted New Year 2026
  drafts (`make ny-preview`, `make ny-test-send DAY=30|31`); offline tests mock
  Telegram and keyboard input. No real send has been run. See `docs/workflows.md`.

- **Done:** full creative rewrite of post 297; YAML pre-cache with source snapshot,
  revision history and pending user instructions. Browser, terminal and Codex-chat
  modes share it; optional Codex CLI generation; accepted-version export to publisher.
  See `docs/editorial-review.md`. Network generation is mocked in offline tests.

- **Done:** local Markdown draft length checker and tests.
- **Done:** JSON-to-Telegram Bot API publisher with preview mode, full-series
  validation, explicit send flag, and manual resume option.
- **Done:** idea registries per content type and an offline content plan calendar
  (`make plan`, `make plan-chat`), article streams (`make stream-collect`). See `content-planner/README.md`.
- **Missing:** automated ingestion, a shared candidate schema, automatic draft to
  JSON conversion, and Telegram Archive support.
- **Audit verified:** preparer tests 3/3; publisher tests 10/10. One existing draft
  (`v1.md`) is over the 4096 UTF-16 unit limit; `v2.md` passes.

## Prioritized backlog

### P0 — Make current repository state and docs reproducible

- [ ] Review deleted tracked draft, untracked tools/docs, and duplicate ZIP content
      before staging or publishing repository changes.
- [ ] Document setup and exact preview/test commands in the root README.
- [ ] Add checker tests for hook behavior, malformed configuration, and separator
      edge cases.

### P1 — Implement `tg-message-reader`

- [ ] Read one public post URL, starting with
      `https://t.me/data_career_backstage/297`.
- [ ] Return only the exact requested post; preserve paragraph breaks, Unicode,
      formatting, inline hyperlink destinations, canonical source URL, channel and
      message ID.
- [ ] Use sanitized saved HTML fixtures for offline tests; clearly report unavailable,
      deleted, malformed, or unsupported post pages.
- [ ] Provide Markdown output by default and optional plain/HTML output; optional
      local macOS clipboard support can follow if it stays small and tested.
- [ ] No login, MTProto session, archive access, network polling, or Telegram send.

### P1 — Define editorial handoff

- [ ] Specify a small candidate record with source identity, source URL, content,
      and provenance.
- [ ] Choose a deliberate, testable conversion from candidate/editorial text to the
      publisher's JSON `messages` format. Keep publishing an explicit manual action.
- [ ] Decide whether first comments belong in a release schema or remain separate.

### P1 — New Year 2026 drafts (`data_career_is_back/ny2026/`)

- [ ] Author confirms the P.S. about the author's review in `2026-12-31.json`
      (`pending_confirmation`) before final publication.
- [ ] Accept the final texts, then publish each day by an explicit manual send.
      `make ny-test-send` reaches only the private test channel; nothing is scheduled.

### P2 — Add local Telegram Archive source

- [ ] Verify a stable, documented local export interface before implementing an
      adapter. Use authorized local data only.
- [ ] Resolve channel and message IDs deterministically; preserve account provenance;
      reject ambiguous mappings and missing posts.
- [ ] Add fixture tests for duplicate IDs across chats, edits/deletions, malformed
      exports, and empty archives. Never place private exports or sessions in Git/cloud.

### P2 — Content planning follow-ups

- [ ] Author reviews the starter registry entries and statuses. They were extracted from
      existing drafts; whether older items were published in the channel was not verified.
- [ ] Decide whether the plan also needs an external surface (calendar, board, reminders)
      and whether the YAML registries stay the source of truth.
- [ ] Polls: the publisher sends text messages only. Add `sendPoll` support or keep polls manual.

### P2 — Improve send recovery if volume warrants it

- [ ] Consider a local delivery ledger and parallel-run lock. Preserve operator
      inspection for uncertain network outcomes; avoid blind retries.

### P2 — Configuration hygiene

- [ ] Move the Telegram endpoint, timeouts and the `-100…` ID rule from literals in
      `publish.py` and `run.py` into tracked settings, as `ny2026/settings.json` does.

## Deferred

- Full FastAPI/Postgres/LLM/observability/deployment/on-call Zoomcamp application in
  `.ai/plans/ai-dev-tools-final-project.md`. It is a proposal, not the current system.
- Scheduled publishing, automatic ingestion-to-publishing, authenticated public
  services for private archives, and background daemons.
