# Repository architecture

## Current state (audited 2026-11-24)

The repository contains independent source reading, Markdown validation, editorial
review and publishing tools. It does not implement the planned hosted news application,
scheduled ingestion, digest database or Telegram Archive integration. A local browser
editor now supports human review and optional AI revisions via Codex CLI.

| Area | Existing component | Input and output |
|---|---|---|
| Draft validation | `post-preparer/scripts/tg_post_check.py` | Markdown draft sections → UTF-16 length report for post and optional first comment |
| Public source reader | `tg-news-digester/tg_message_reader.py` | Exact public post URL → text and source identity |
| Editorial review | `tg-news-digester/review.py`, `review_server.py` | Shared YAML pre-cache → browser/terminal/chat review loop → accepted publisher JSON |
| Publishing | `tg-news-digester/publish.py` | JSON object with an HTML `messages` array → terminal preview by default; Telegram Bot API only with explicit `--send` |
| Editorial material | `post-preparer/drafts/`, `tg-news-digester/posts/` | Human-edited Markdown and a separately maintained JSON/Markdown release |
| Stream candidates | `content-planner/scripts/collect_stream.py` | Public channel, podcast and chat-log pages → new article links with originals; cached in `content-planner/.state/`, no login |
| Content planning | `content-planner/scripts/content_plan.py` | YAML idea registries per content type and stream → validated plan calendar with warnings; reads no drafts and never publishes |

The draft checker reads `post-preparer/config/config.yaml` and requires PyYAML.
Its tests use pytest. The publisher uses Python 3.10+ standard library; its unittest
suite replaces Telegram network calls with mocks. Review additionally uses PyYAML,
reuses publisher HTML/length validation, and exports accepted `current.messages`
without conversion. The standalone Markdown checker remains independently runnable.
See [the review schema and workflows](editorial-review.md).

## Planned source path

The implemented public `tg-message-reader` accepts one public Telegram post URL and
returns that exact post as normalized text with provenance and original inline links.
It is a manual source collection tool. It must not publish or use authenticated
Telegram sessions. Its first example URL is
`https://t.me/data_career_backstage/297`.

Later, a separate local Telegram Archive adapter may produce digest candidates from
authorized local exports. It must resolve chat and message identity deterministically,
preserve account/source provenance, and never substitute another chat or post.
The public source snapshot is preserved in the YAML review cache with channel,
message ID and source URL. An archive-to-candidate adapter is still unimplemented.

## Publishing boundary

`publish.py` validates the full message series before sending. The operation is
external and can create duplicate Telegram posts if repeated. A network failure may
leave delivery uncertain; inspect the channel before resuming with `--start-at`.
Do not add automatic publishing to ingestion or reader workflows.

See [workflows](workflows.md), [the audit](audit.md), and the
[`tg-message-reader` implementation prompt](tg-message-reader-prompt.md).
