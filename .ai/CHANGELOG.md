# Changelog

## 2027-01-01

- Moved the three `all-gen-*.sh` generators to `.ai/.archive/` and the two remaining
  prompts to `.ai/prompts/`; updated the paths that point at them.
- Cleared the repository root: the old publisher README (`README-2.md`), the publisher snapshot
  `tg-news-digester-dbt-v2.zip` and the duplicate `post-drafts/dbt-v2-2026-10-27.md` moved to
  `.stashed/.backups/`, each logged in `.stashed/.history.csv`. The ZIP was compared first: four of
  its seven files equal the current ones, its README is the older version, and its `.gitignore`
  and `.env.example` are older variants.
- Added a structure table to the root README and an index at `docs/README.md`.
- Fixed `.ai/.tmp/inspect_telegram_updates.py`: it looked for `tg-news-digester/` inside `.ai/`.
- Root `.gitignore` now covers `.env*`, `.claude/settings.local.json` and `.claude/worktrees/`.

## 2026-11-24

- Documented the audited current architecture and the draft, preview, and publish
  workflows.
- Added `AGENTS.md` guidance for safe handling of Telegram content, credentials,
  publishing, and existing working tree changes.
- Added a status-aware backlog distinguishing implemented CLI tools from the deferred
  full application plan.
- Added an implementation prompt for a public `tg-message-reader` targeting
  `https://t.me/data_career_backstage/297`.
