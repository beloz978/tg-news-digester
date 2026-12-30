#!/usr/bin/env bash
set -euo pipefail

.idea/ROOT="${1:-..}"
OUT_DIR="$ROOT/.AI/prompts"
OUT="$OUT_DIR/prompt-261121-02-tg-public-post-clipboard.md"

mkdir -p "$OUT_DIR"
if [ -e "$OUT" ]; then
  printf 'Refusing to overwrite existing prompt: %s\n' "$OUT" >&2
  exit 1
fi

cat > "$OUT" <<'PROMPT'
# Implement `tgpost`: public Telegram post → linked text → macOS clipboard

**Target:** the existing repository `tg-digester`, expected locally at `/Users/user/gi/@hnkovr/tg-digester`. Determine the actual project structure from the checkout; do not assume existing files, libraries or commands.

**Research discussion:** https://chatgpt.com/share/6aec03b8-3e50-83eb-8481-67606dce4aec?ogimg=plain

## Goal
Build a **minimal, reliable, standalone command-line module** that accepts one URL of a **public** Telegram channel post, extracts that post's actual text while preserving inline hyperlinks, prints readable Markdown, and optionally copies linked rich text to the **local macOS clipboard**. This is a small utility for manually collecting sources for Telegram digests, not an archival platform or an auto-publisher.

Example user experience (adapt command name/packaging to the existing repo, but preserve these actions):

```bash
tgpost 'https://t.me/data_ai_insights/3608'
tgpost 'https://t.me/data_ai_insights/3608' --format html
tgpost 'https://t.me/data_ai_insights/3608' --copy rich
tgpost 'https://t.me/data_ai_insights/3608' --copy markdown
```

A valid post containing `<a href="https://example.com/report">исследование</a>` should output `[исследование](https://example.com/report)` in Markdown. When copied with `--copy rich`, the **visible text** must contain `исследование` as a clickable hyperlink (rather than just the raw URL) in macOS applications that support rich paste.

## Scope and implementation approach

1. Inspect the repo first. Reuse its package manager, CLI conventions, test tools and HTTP/HTML dependencies if suitable. Do not disturb any existing private-channel Telethon reader or Telegram Archive adapter. If none exist, use a small Python CLI with minimal, maintained HTTP and HTML parsing dependencies. Only add a tiny Swift/AppKit clipboard helper if needed; no GUI, service, database, browser extension, Docker or MTProto credentials for this MVP.
2. Accept and canonicalize only direct public post URLs such as `https://t.me/<channel_username>/<numeric_message_id>` and equivalent `https://telegram.me/...` URLs if safe to support. Allow harmless query strings without changing the target message. Reject `t.me/c/...`, `t.me/+...`, joinchat/invite links, bare channels, comments and malformed URLs with a clear explanation. Preserve the original message's public link as metadata.
3. Fetch a **public** HTML representation of exactly the requested post. Investigate Telegram's official Post Widget / embeddable preview and `t.me/s/<username>/<id>` as possible sources. Prefer the most reliable source based on verified page HTML; the `/s/` page can show neighboring messages, so locate the DOM node by its **exact** `data-post="<username>/<id>"`. Do not accidentally return the newest or a neighboring post. Do not depend on Telegram's unstable front-end as a documented API: isolate selectors and add fallback handling. No paid scraping service and no login.
4. Preserve original visible text, paragraphs, line breaks, Unicode, emoji, emphasis, inline code and especially `<a href>` destinations. Strip author/channel UI, counters, reactions, view counts, previews, navigation, and text not in the requested post. Explicitly distinguish the actual message body from its attached external link preview. Do not fabricate missing text; a media-only message can return an explicit `no text` result. Do not follow outbound post links or download media.
5. Build a **single normalized representation** of message text and its inline links, then render `--format markdown|html|plain` (default `markdown`) without altering the meaning. HTML output must be a sanitized fragment with only safe formatting and links; escape untrusted text and disallow javascript/data/file URL links. Markdown should escape syntax correctly so linked labels survive punctuation and parentheses. Preserve the exact destinations rather than substituting shortened links. If Telegram renders a link in text without an `<a>` tag, do not invent its target.
6. For `--copy rich`, write **both** `public.html` (`NSPasteboard.PasteboardType.html`) and `public.utf8-plain-text` (`NSPasteboard.PasteboardType.string`) to the **same general macOS pasteboard** using AppKit/Swift, or another tested native mechanism. HTML should preserve inline `<a href>` and readable whitespace. `--copy markdown` copies the Markdown string as plain text (for example via `pbcopy`). `--copy plain` copies readable plain text. Do not claim `pbcopy` alone supports rich hyperlinks. On Linux, omit rich-copy or explain macOS is required; do not silently downgrade `--copy rich` to plain text.
7. Default CLI: print the requested representation to stdout; diagnostics to stderr. `--copy` should copy without requiring any global daemon. Provide a useful exit code and messages for HTTP failure, rate limits, missing/deleted post, private/unavailable posts, unexpected preview markup, and clipboard failure. Use bounded timeouts, limited retries and no request storms. Validate redirect destinations, avoid fetching arbitrary URLs (SSRF), do not execute Telegram HTML scripts, and avoid logging sensitive data.
8. No automatic publication to Telegram, no automatic clipboard monitoring, no browser automation, no session tokens, no need for Telegram API ID/hash. Keep the implementation proportionate (ideally a small CLI, one clipboard helper and tests).

## Acceptance tests

- Unit tests with saved, sanitized HTML fixtures: a normal paragraph, two distinct embedded links, Unicode/emoji, bold/italic, code, line breaks, escaped punctuation, URL with query parameters, link-preview exclusion, multiple adjacent post DOM nodes, and a media-only post.
- Test exact message-ID matching: requesting `channel/297` must never return `channel/296` or `channel/298` even if the preview includes them.
- Reject private/invite URLs and dangerous redirects and link protocols.
- Smoke test an actual public post in a read-only manner, noting that public Telegram previews may be blocked in some environments.
- On macOS, verify the pasteboard contains both HTML and UTF-8 plain text; in TextEdit rich-text mode or Notes, paste and confirm named anchors are clickable. Separately test Telegram Desktop's composer and report whether its paste behavior preserves links; do not claim success if it strips them.
- Provide `--help`, a short README section with install and examples, and the exact verification commands/output. Avoid changes outside this feature.

## Deliverables and final report

Implement and test, not just propose. Show a concise changed-file list, examples, what was actually verified and limitations. If the current environment is cloud/Linux, still implement the macOS pathway but clearly mark the manual Mac-specific test as pending; do **not** say macOS clipboard tests passed without running them on macOS. Add a Git-friendly fixture-based test suite so CI runs without Telegram access. Optionally leave a single backlog item for GUI/Shortcuts integration only if justified; no scope creep.

Useful upstream references:
- Telegram's official public post widget: https://core.telegram.org/widgets/post
- Apple's NSPasteboard: https://developer.apple.com/documentation/appkit/nspasteboard
- Apple's HTML pasteboard type: https://developer.apple.com/documentation/appkit/nspasteboard/pasteboardtype/html

## Mandatory agent feedback — final step

After implementing, adapting, or integrating this prompt into the project backlog, **provide concrete feedback on this prompt in the source ChatGPT discussion**: https://chatgpt.com/share/6aec03b8-3e50-83eb-8481-67606dce4aec?ogimg=plain . Summarize what was useful, what was inaccurate, what was modified in the repository/backlog, implementation results, verified tests and unresolved limitations. If the shared link is read-only or feedback cannot be posted by your agent, **request from the user, on their laptop, a browser-accessible non-shared link to this same conversation**, and prepare the feedback text for posting there. Do not pretend that feedback has been delivered without confirmation.
PROMPT

printf 'Created: %s\n' "$OUT"
