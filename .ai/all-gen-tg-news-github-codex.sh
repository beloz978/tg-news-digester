#!/usr/bin/env bash
# Creates a local, ignored full snapshot BEFORE generating a Codex prompt and preflight tool.
# Run from macOS/fish via: bash ~/Downloads/all-gen-tg-news-github-codex.sh '/path/to/repo'
set -euo pipefail
umask 077

.idea/ROOT="${1:-..}"
ROOT="$(cd "$ROOT" && pwd -P)"
[[ -d "$ROOT" ]] || { echo "Not a directory: $ROOT" >&2; exit 1; }
cd "$ROOT"

if [[ -L .archive ]]; then
  echo "Refusing: .archive is a symlink" >&2; exit 1
fi
if [[ -e .git && ! -d .git && ! -f .git ]]; then
  echo "Unexpected .git entry" >&2; exit 1
fi
if [[ -d .git || -f .git ]]; then
  if [[ -n "$(git ls-files -- .archive 2>/dev/null)" ]]; then
    echo "STOP: .archive already contains Git-tracked files; review them before proceeding." >&2
    exit 1
  fi
fi

# Set the ignore rule BEFORE creating sensitive local backups.
if [[ ! -e .gitignore ]]; then
  printf '/.archive/\n' > .gitignore
elif ! grep -Fqx '/.archive/' .gitignore; then
  printf '\n# Local full-project snapshots: never upload\n/.archive/\n' >> .gitignore
fi
mkdir -p .archive
chmod 700 .archive
if [[ -d .git || -f .git ]]; then
  if ! git check-ignore -q .archive/__archive_ignore_probe__; then
    echo "STOP: .archive is not ignored by Git; refusing to write backup." >&2
    exit 1
  fi
fi

STAMP="$(date '+%Y%m%d-%H%M%S')-$$"
ARCHIVE=".archive/pre-github-${STAMP}.tar.gz"
REPORT=".archive/pre-github-${STAMP}-git-state.txt"
# Archive the whole workspace, including .git, hidden/ignored files, WITHOUT recursively archiving .archive.
# Sensitive local credentials may be included. This is LOCAL ONLY; do not upload or attach this archive.
tar -czf "$ARCHIVE" --exclude='./.archive' -C "$ROOT" .
(
  echo "ROOT=$ROOT"
  echo "ARCHIVE=$ARCHIVE"
  echo "CREATED=$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
  if [[ -d .git || -f .git ]]; then
    echo '=== git status ==='; git status -sb || true
    echo '=== remotes ==='; git remote -v || true
    echo '=== branches ==='; git branch -avv || true
    echo '=== recent commits ==='; git log -5 --oneline || true
    echo '=== tracked entries in .archive (must be empty) ==='; git ls-files -- .archive || true
  else
    echo 'Not a Git repository yet.'
  fi
) > "$REPORT"
if command -v shasum >/dev/null 2>&1; then
  shasum -a 256 "$ARCHIVE" > "$ARCHIVE.sha256"
elif command -v sha256sum >/dev/null 2>&1; then
  sha256sum "$ARCHIVE" > "$ARCHIVE.sha256"
fi

mkdir -p .AI/prompts scripts
PROMPT=".AI/prompts/prompt-261124-01-tg-news-github-codex.md"
if [[ ! -e "$PROMPT" ]]; then
cat > "$PROMPT" <<'PROMPT_MD'
# Audit, safely publish and connect tg-news-digester to Codex Cloud

**Repository path (user's Mac):** `/Users/user/gi/@beloz978/tg-news-digester`
**Observed branch in chat:** `feat/tg-digest-post` (verify; do not assume it is still current)
**Research/discussion link:** https://chatgpt.com/share/6aec03b8-3e50-83eb-8481-67606dce4aec?ogimg=plain

## Objective

First make a complete local restore point, then safely publish an existing codebase to a **PRIVATE** GitHub repository, and guide the owner through connecting that repository to **Codex Cloud**. Avoid duplicate repositories, accidental publication of secrets, force pushes, branch resets or overwriting local work. Finally propose a concise backlog for the Telegram public post reader and digest flow, reusing the current repository.

**Do not silently execute push, create remote, change repo visibility, install connectors, or grant cloud access.** Present an explicit preflight report and get the user's approval for the exact destination and branch before any remote write. If the execution environment is cloud, lack of access to the user's Mac means no local snapshot can be made: ask for the local snapshot's verification report and stop before any write until confirmed. Never request local Telegram session, API_HASH, OTP or `.env` secrets.

## Known project tree (from user, may have changed)

```text
README.md
all-gen-tg-archive-adapter.sh
all-gen-tgpost-public-reader.sh
dbt-v2-2026-10-27.md
post-preparer/{Justfile,config/config.yaml,drafts/,scripts/tg_post_check.py,tests/test_tg_post_check.py}
prompt-261121-02-tg-public-post-clipboard.md
tg-news-digester/{README.md,posts/,publish.py,tests/test_publish.py}
tg-news-digester-dbt-v2.zip
```

## Phase 0 — Local, ignored snapshot (must precede project changes and remote operations)

1. Verify repository root and inspect git status, uncommitted changes, existing `origin` URL, branches and recent history. Never run `git init` in an existing repo; never delete `.git`.
2. Create `.archive/` locally, `chmod 700`, ensure `/.archive/` is in root `.gitignore`, verify with `git check-ignore -q .archive/verify`. If `.archive` is already tracked, STOP; ignoring does not untrack existing files.
3. Snapshot **all** current files, including dotfiles, ignored files and `.git` history, as a compressed tarball in `.archive/`, excluding only `.archive` itself (prevent recursion). Use a unique filename, confirm readable tar listing, and calculate SHA256. The generator `all-gen-tg-news-github-codex.sh` does this and creates `.archive/*-git-state.txt`. Keep the snapshot strictly local; it may contain credentials.
4. Do not add, commit, upload, attach to ChatGPT or copy to cloud any file under `.archive/`. Note that Git ignore is not a secrecy boundary for already-tracked files or older commits.

## Phase 1 — Repository audit / minimal integration planning

Inspect existing source files and tests (not only the tree): root README, `post-preparer/Justfile`, config, validation script/tests, nested `tg-news-digester/README.md`, `publish.py` and tests, root Telegram scripts/prompt, and any `.agents/skills` / `AGENTS.md` / `.AI/prompts`. Inventory scripts, dependencies, I/O formats, publishing side effects, destination channels, test commands and active branches. Observe *actual* code before judging.

Propose a minimal integration plan for two existing independent needs:
- Public URL → single Telegram post → Markdown with original inline hyperlinks → optional macOS rich clipboard (`tgpost`).
- Optional, later local archive source → digest candidates. Do **not** conflate private authenticated archiving with the public reader. No auto-publish or extra daemon in MVP.

Identify overlaps, avoid duplicate ingestion and avoid unrelated refactors. Keep the two nested project folders intact until actual dependencies and tests are understood.

## Phase 2 — Publication preflight (read-only until explicit user approval)

- `git status -sb; git remote -v; git branch -avv; git log -5 --oneline`; inspect `git diff` and staged diff.
- `git check-ignore -v .archive/verify`; `git ls-files .archive` must be empty; check whether `tg-news-digester-dbt-v2.zip`, drafts, JSON posts and configuration are suitable for versioning. Do not blanket-ignore public test fixtures or intentionally tracked content.
- Review `git status --short --untracked-files=all`, `.gitignore`, ignored/unignored secret candidates (`.env*`, `*.session`, `*.session-journal`, token caches, private exports, SQLite DB, auth credentials), large or binary files, and all tracked file history.
- Recommend installing `gitleaks` on macOS (`brew install gitleaks`); run `gitleaks git --redact .` on history and scan intended new content as well (e.g. using a clean exported staging tree). Treat findings as blockers until reviewed; never print secret values or disable checks to make a push pass.
- Check `gh --version`, `gh auth status`, `gh api user --jq .login` and `gh repo list` for potential name collisions. **Do not infer the GitHub owner from the local directory `@beloz978`.** Ask if intended owner differs from authenticated CLI account.
- Confirm user has reviewed the file list and selected exact `OWNER/tg-news-digester`, intended default branch and visibility **private**. Branch `feat/tg-digest-post` must remain intact; no `--force`, no blind `main` rewrite or merge.

## Phase 3 — Publish (only after approval)

Preserve any existing `origin`; inspect it before doing anything. If `origin` already targets the intended remote, push current branch only after review; if it differs, stop and ask (never overwrite it automatically). If there is no remote and destination does not exist, create a new **private** GitHub repository with `gh repo create OWNER/tg-news-digester --private --source=. --remote=origin` *after* making an appropriate local commit. Then `git push -u origin HEAD` on the approved branch. If destination already exists, inspect it and avoid duplicate creation; do not force-push or assume unrelated histories can be merged. The first push must include a branch that Codex Cloud can select; if default branch setup needs a change, explain the exact steps and obtain approval instead of creating `main` blindly. Verify `git remote -v`, `gh repo view --json nameWithOwner,isPrivate,url,defaultBranchRef` and branch presence on remote.

**No GitHub tokens, deploy keys or cloud credentials in repository files or agent chat.** Never add `.archive/` even with `git add -f`.

## Phase 4 — Connect Codex Cloud (manual UI / permissions)

1. Open https://chatgpt.com/codex. Choose `Work in → Cloud → Select environment → Create environment` (or `Settings → Codex Cloud → Environments`).
2. Connect GitHub when prompted, grant access to exactly the intended private repo `OWNER/tg-news-digester`; do not silently install an app or grant organization-wide permissions.
3. Select the repository, review environment setup and package installs, save and **Publish** the environment. Confirm the intended branch is checked out for the task. A cloud workspace does not inherit Mac-local `.archive/`, local Telegram credentials, fish shell, GUI pasteboard or Telegram login.
4. Set private sharing (`Only me`) unless explicitly requested otherwise. Do not provision Telegram user-session or unrestricted secrets. Use non-sensitive test fixtures for cloud tests; macOS `NSPasteboard` needs real local Mac validation.
5. Start a read-only cloud smoke task: inventory key files and run safe offline tests. Ask it to propose changes/PRs, not to publish Telegram content. Capture the resulting environment link and actual test output.

Official docs:
- https://cli.github.com/manual/gh_repo_create
- https://learn.chatgpt.com/docs/environments/cloud-environments
- https://help.openai.com/en/articles/20001545-using-codex-cloud
- https://github.com/gitleaks/gitleaks

## Success criteria

- `.archive/pre-github-*.tar.gz` exists locally, contains the pre-change tree, passes `tar -tzf`, has a SHA256 check, and is ignored/untracked.
- Remote is the user-approved private GitHub repo; intended branch and latest approved commit are visible, with NO force push.
- Project builds/tests are documented with exact commands and results; any pre-existing failures are explicitly noted, not concealed.
- Codex Cloud environment can read the repo and run an offline inspection without macOS secrets.
- One scoped follow-up proposal for public `tgpost` integration based on real code, with testable acceptance criteria; later archiving belongs to a separate backlog item.

## Final report to user

Provide: local snapshot path (only the path, never contents), ignore verification, repo URL and privacy confirmation, pushed commit/branch, cloud environment setup status, test results, any security issues, and the next 2-3 highest-priority actions. Distinguish completed steps, actions requiring user input, and unavailable actions. Do not claim repository or Cloud environment has been connected before checking.

## Mandatory agent feedback — final step

After reviewing, adapting, implementing or integrating this prompt into the project backlog, give detailed feedback on the prompt through the source chat link: https://chatgpt.com/share/6aec03b8-3e50-83eb-8481-67606dce4aec?ogimg=plain . Describe what worked, inaccurate assumptions, changed design/backlog, files touched, verification and remaining gaps. If the shared link is read-only or the coding agent cannot post there, request from the user **on their laptop** a browser-accessible unshared URL to this same chat, and supply a complete feedback message ready to paste; never claim feedback was posted without confirmation.
PROMPT_MD
  echo "Created: $PROMPT"
else
  echo "Prompt already exists; not overwriting: $PROMPT"
fi

PREFLIGHT="scripts/tg-github-preflight.sh"
if [[ ! -e "$PREFLIGHT" ]]; then
cat > "$PREFLIGHT" <<'PREFLIGHT_SH'
#!/usr/bin/env bash
# Read-only publication preflight. Never creates GitHub repos, commits, stages or pushes.
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"
echo "=== ROOT ==="; pwd
echo "=== GIT STATUS ==="; git status -sb
printf '\n=== BRANCHES ===\n'; git branch -avv
printf '\n=== REMOTES ===\n'; git remote -v
printf '\n=== RECENT COMMITS ===\n'; git log -5 --oneline || true
printf '\n=== .archive IGNORE RULE ===\n'
git check-ignore -v .archive/__archive_ignore_probe__ || { echo 'ERROR: .archive not ignored' >&2; exit 2; }
if [[ -n "$(git ls-files -- .archive)" ]]; then echo 'ERROR: .archive tracked files found' >&2; exit 2; fi
printf '\n=== UNTRACKED / CHANGED PATHS ===\n'; git status --short --untracked-files=all
printf '\n=== DIFF VALIDATION ===\n'; git diff --check; git diff --cached --check
printf '\n=== SECRET-SENSITIVE FILENAMES (review only) ===\n'
git ls-files --cached --others --exclude-standard | grep -Ei '(^|/)(\.env(\..*)?|.*\.session(-journal)?|.*(token|secret|credential|private.?key).*)(/|$)' || true
printf '\n=== GH AUTH ===\n'
if command -v gh >/dev/null 2>&1; then
  gh auth status || echo 'GitHub CLI authentication not ready'
  gh api user --jq '.login' || true
else
  echo 'gh unavailable: brew install gh; gh auth login'
fi
printf '\n=== HISTORICAL SECRET SCAN ===\n'
if ! command -v gitleaks >/dev/null 2>&1; then
  echo 'STOP: install scanner first: brew install gitleaks' >&2
  exit 2
fi
gitleaks git --redact --log-opts="--all" .
# Scan the staged index too: historical scans do not cover new/uncommitted content.
SCAN_DIR=".archive/preflight-staged-$$"
mkdir -p "$SCAN_DIR"
trap 'rm -rf "$SCAN_DIR"' EXIT
git checkout-index --all --prefix="$SCAN_DIR/"
gitleaks dir --redact "$SCAN_DIR"
printf '\nNo repository or remote changed. Review uncommitted and untracked content before any git add/commit/push.\n'
PREFLIGHT_SH
  chmod 755 "$PREFLIGHT"
  echo "Created: $PREFLIGHT"
else
  echo "Preflight already exists; not overwriting: $PREFLIGHT"
fi

# Ensure the archive tarball is readable without extracting its possibly sensitive contents.
tar -tzf "$ARCHIVE" >/dev/null
printf '\nLocal pre-change snapshot: %s\nGit-state report: %s\nSHA256 file: %s\n' "$ROOT/$ARCHIVE" "$ROOT/$REPORT" "$ROOT/$ARCHIVE.sha256"
printf 'Check: git check-ignore -v .archive/__archive_ignore_probe__\nNext: bash scripts/tg-github-preflight.sh\n'
