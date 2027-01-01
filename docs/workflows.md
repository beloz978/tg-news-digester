# Current workflows

## Review a full post with user instructions

`make review-browser`, `make review-terminal`, and `make review-chat` share a YAML
pre-cache with source identity, current Telegram HTML, pending instructions and
revision history. The full creative rewrite of post 297 is the default draft.
`make export-reviewed` exports only the accepted current version and runs publisher
preview. AI revisions use a locally authenticated Codex CLI; preview, manual edits
and chat handoff do not invoke it. See [the review workflow](editorial-review.md).

## Prepare and validate a draft

1. Write a Markdown draft under `post-preparer/drafts/<topic>/vN.md`.
2. The optional Claude `PostToolUse` hook runs the checker after a write/edit. The
   manual command is `cd post-preparer && just check-post drafts/<topic>/vN.md`.
3. The checker extracts the post between the first two configured `---` separators
   and an optional comment under the configured heading. It reports UTF-16 units
   against the configured limits.
4. A failing check requires editing the draft; it does not modify or publish it.

## Preview and publish a release

1. Prepare `tg-news-digester/posts/<release>.json` manually. It must contain a
   nonempty `messages` array of Telegram-supported HTML strings. Other JSON fields
   are editorial metadata and are not sent.
2. Run `cd tg-news-digester && python3 publish.py posts/<release>.json` to validate
   and print the HTML preview. Preview does not read credentials or call the network.
3. To publish intentionally, configure `TG_BOT_TOKEN` and `TG_CHANNEL_ID` in the
   process environment, then pass `--send`. `--channel` can override the destination.
4. The CLI validates the complete series first, sends sequentially with a delay,
   stops on the first error, and reports successful Telegram `message_id` values.
   If delivery is uncertain, inspect the channel before resuming with `--start-at N`.

For a post addressed to `@data_career_backstage`, `make preview-data-career
CHANNEL_BUNDLE=path/to/post.json` previews the prepared bundle. After reviewing it,
store `TG_BOT_TOKEN` in the ignored local file `tg-news-digester/.env` and run
`make post-data-career CHANNEL_BUNDLE=path/to/post.json`. This uses the existing publisher and explicitly targets
that channel. The token must belong to `@ahmadruit_bot`, be supplied locally, and
never be committed or pasted into chat. The Makefile loads it only for the publish command.
This target sends a supplied bundle; it does
not generate improved editorial text. Each invocation publishes a new post.

The prepared copy-edited bundle based on post 297 is
`tg-news-digester/posts/data-career-backstage-297-improved.json`. Use
`make preview-improved` to review its Telegram HTML. After accepting the wording,
`make post-improved` sends that bundle to the channel using the ignored local `.env`.

The Markdown checker remains independent; YAML review has a tested handoff to release
JSON after acceptance. There is no automatic schedule, retry, delivery journal or
deduplication. The repository does not automatically ingest Telegram posts or read
Telegram Archive data today.

## Trial-send the New Year 2026 drafts

`data_career_is_back/ny2026/` holds unaccepted drafts: four messages for 30 December
and one for 31 December. `make ny-preview` (optionally `DAY=30` or `DAY=31`) validates
and prints them with the shared publisher checks. It needs no network, credentials
or PyYAML. A `pending_confirmation` note in a bundle is printed after the preview; the
P.S. about the author's review must be confirmed by the author before final publication.

`make ny-test-send DAY=30` (or `DAY=31`) is a trial run, not acceptance of the text.
It validates the whole selected day, reads `TG_BOT_TOKEN` and `TG_TEST_CHANNEL_ID`
from the environment or the ignored `tg-news-digester/.env` (literal assignments, no
shell evaluation), and never uses another channel. `getChat` must report that exact
ID as a private channel; the title is shown and the operator types the full channel
ID to send. Any other input cancels. A failure stops the series without a retry: inspect
the channel, then resume with `START_AT=N`. Each run creates new messages. The days
are sent separately and nothing is scheduled; final publication is a separate manual step.
Counts, bundle names, the delay and the `getChat` endpoint are in `ny2026/settings.json`.

## Read one public Telegram post

From `tg-news-digester/`, run `./tg-message-reader 'https://t.me/data_career_backstage/297'`.
The default output is the requested post body as Markdown. `--format plain` and
`--format html` render alternate body formats; `--format json` includes the canonical
source URL, channel, message ID, and Markdown body. The reader uses only the public
web page and standard Python libraries. It does not authenticate, follow message links,
fetch media, or publish. A missing post or changed/unsupported Telegram markup returns
a diagnostic and nonzero status. The exact post is selected by its channel/message
identity; adjacent posts and link previews are excluded.

Run fixture-only reader tests with `python3 -m unittest discover -s tests -p 'test_tg_message_reader.py' -v`.

## Plan content from the idea registries

`content-planner/registry/<type>.yaml` holds one idea registry per content type listed in
`content-planner/config/config.yaml`: digest, breakdown, post, poll and question. An idea
needs `id`, `title` and `status`; `planned_for: YYYY-MM-DD` puts it on the plan. `sources`,
`draft` and `notes` are optional, other fields are rejected. Remove an entry to drop an idea.

Streams (`planner.streams`) are recurring rubrics with their own registry. `make stream-collect
STREAM=data-ai-insights` (or `radio-t`) reads public pages and prints only articles not seen before.

`make plan` validates every registry and prints the weeks of the configured horizon, later
items and undated ideas. It warns about overdue unpublished items and weeks below the
configured minimum. Warnings do not fail the command; an invalid registry does. The planner
is offline and independent: it does not read drafts, credentials or Telegram, and it never
publishes. `make plan-chat` prints the planning prompt, rules, registries and current plan
as context for an AI chat. Proposed dates are applied by editing the registry YAML and
re-running `make plan`. Polls are planned here but created in Telegram by hand, because the
publisher sends text messages only. See [the planner guide](../content-planner/README.md).

## Verification commands

```sh
cd content-planner && python3 -m unittest discover -s tests -v
cd post-preparer && python3 -m pytest -q -p no:cacheprovider tests
cd tg-news-digester && python3 -m unittest discover -s tests -v
cd tg-news-digester && python3 publish.py posts/dbt-v2-2026-10-27.json
```

The preview command above does not publish. Never add `--send` when only verifying.
