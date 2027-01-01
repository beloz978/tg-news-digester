SHELL := /bin/sh

PYTHON ?= python3
POST_URL ?= https://t.me/data_career_backstage/297
BUNDLE ?= tg-news-digester/posts/dbt-v2-2026-10-27.json
CHANNEL_BUNDLE ?=
IMPROVED_BUNDLE ?= tg-news-digester/posts/data-career-backstage-297-improved.json
REVIEW_CACHE ?= tg-news-digester/posts/data-career-backstage-297-review.yaml
REVIEW_EXPORT ?= tg-news-digester/.review/accepted.json
REVIEW_PORT ?= 8765
NY_POSTS ?= data_career_is_back/ny2026/test-posts.py
DAY ?=
START_AT ?=
# Recipes read these from the environment, literally: neither Make nor the shell parses a value, so it cannot add --send.
override DAY := $(value DAY)
override START_AT := $(value START_AT)
export DAY START_AT

.DEFAULT_GOAL := help
.PHONY: help run run-test test test-reader test-publisher test-preparer test-review test-ny ny-preview ny-test-send check-post read read-html read-json preview send preview-data-career post-data-career preview-improved post-improved review-browser review-terminal review-chat preview-creative export-reviewed

help: ## Show available operations
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z0-9_-]+:.*## / {printf "%-16s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

ny-preview: ## Preview New Year drafts offline (never sends): make ny-preview [DAY=30|31]
	$(PYTHON) $(NY_POSTS) $${DAY:+"$$DAY"}

ny-test-send: ## Trial-send one day to the private test channel after typing its ID: make ny-test-send DAY=30|31 [START_AT=N]
	@test -n "$$DAY" || { echo 'Set DAY=30 or DAY=31' >&2; exit 2; }
	$(PYTHON) $(NY_POSTS) "$$DAY" --send $${START_AT:+--start-at "$$START_AT"}

run: ## Send the accepted draft to the configured test channel
	$(PYTHON) tg-news-digester/run.py --cache "$(REVIEW_CACHE)" --send

run-test: ## Send the current draft to the test channel without approval
	$(PYTHON) tg-news-digester/run.py --cache "$(REVIEW_CACHE)" --send --unapproved-test

test: test-reader test-publisher test-preparer test-review test-ny ## Run all offline test suites

test-ny: ## Test the New Year trial sender (Telegram and keyboard input mocked)
	cd tg-news-digester && $(PYTHON) -m unittest discover -s tests -p 'test_ny_test_posts.py' -v

test-review: ## Test YAML cache, review loop and approved publisher handoff (offline)
	cd tg-news-digester && $(PYTHON) -m unittest discover -s tests -p 'test_review.py' -v
	cd tg-news-digester && $(PYTHON) -m unittest discover -s tests -p 'test_run.py' -v

review-browser: ## Browser preview, instructions, manual edits and approval
	$(PYTHON) tg-news-digester/review.py --cache "$(REVIEW_CACHE)" serve --port "$(REVIEW_PORT)"

review-terminal: ## Interactive terminal preview and AI revisions
	$(PYTHON) tg-news-digester/review.py --cache "$(REVIEW_CACHE)" terminal

review-chat: ## Read current YAML text, source, pending instructions and digest for Codex chat
	$(PYTHON) tg-news-digester/review.py --cache "$(REVIEW_CACHE)" show --json

preview-creative: ## Open Telegram-style browser preview and editor (never sends)
	$(PYTHON) tg-news-digester/review.py --cache "$(REVIEW_CACHE)" serve --port "$(REVIEW_PORT)" --open-browser

export-reviewed: ## Export only the accepted current YAML version and validate publisher handoff
	$(PYTHON) tg-news-digester/review.py --cache "$(REVIEW_CACHE)" export --output "$(REVIEW_EXPORT)"
	$(PYTHON) tg-news-digester/publish.py "$(REVIEW_EXPORT)"

test-reader: ## Run public post reader fixture tests (offline)
	cd tg-news-digester && $(PYTHON) -m unittest discover -s tests -p 'test_tg_message_reader.py' -v

test-publisher: ## Run publisher unit tests (network mocked)
	cd tg-news-digester && $(PYTHON) -m unittest discover -s tests -p 'test_publish.py' -v

test-preparer: ## Run draft checker tests
	cd post-preparer && $(PYTHON) -m pytest -q -p no:cacheprovider tests

check-post: ## Check one draft: make check-post FILE=post-preparer/drafts/topic/v1.md
	@test -n "$(FILE)" || { echo 'Set FILE=path/to/draft.md' >&2; exit 2; }
	@test -f "$(FILE)" || { echo 'Draft not found: $(FILE)' >&2; exit 2; }
	cd post-preparer && $(PYTHON) scripts/tg_post_check.py "$(abspath $(FILE))"

read: ## Read one public Telegram post: make read [POST_URL=https://t.me/channel/123]
	cd tg-news-digester && ./tg-message-reader '$(POST_URL)'

read-html: ## Read a post as sanitized HTML
	cd tg-news-digester && ./tg-message-reader '$(POST_URL)' --format html

read-json: ## Read a post with source metadata as JSON
	cd tg-news-digester && ./tg-message-reader '$(POST_URL)' --format json

preview: ## Preview a release locally (never sends): make preview [BUNDLE=path.json]
	$(PYTHON) tg-news-digester/publish.py "$(BUNDLE)"

send: ## Publish a release (external action): make send [BUNDLE=path.json]
	$(PYTHON) tg-news-digester/publish.py "$(BUNDLE)" --send

preview-data-career: ## Preview CHANNEL_BUNDLE for @data_career_backstage
	@test -n "$(CHANNEL_BUNDLE)" || { echo 'Set CHANNEL_BUNDLE=path/to/post.json' >&2; exit 2; }
	@test -f "$(CHANNEL_BUNDLE)" || { echo 'Bundle not found: $(CHANNEL_BUNDLE)' >&2; exit 2; }
	$(PYTHON) tg-news-digester/publish.py "$(CHANNEL_BUNDLE)"

post-data-career: ## Send CHANNEL_BUNDLE to @data_career_backstage using tg-news-digester/.env
	@test -f tg-news-digester/.env || { echo 'Create tg-news-digester/.env with TG_BOT_TOKEN=... (ignored by Git).' >&2; exit 2; }
	@test -n "$(CHANNEL_BUNDLE)" || { echo 'Set CHANNEL_BUNDLE=path/to/post.json' >&2; exit 2; }
	@test -f "$(CHANNEL_BUNDLE)" || { echo 'Bundle not found: $(CHANNEL_BUNDLE)' >&2; exit 2; }
	@set -a; . tg-news-digester/.env; set +a; test -n "$${TG_BOT_TOKEN:-}" || { echo 'TG_BOT_TOKEN is missing from tg-news-digester/.env' >&2; exit 2; }; $(PYTHON) tg-news-digester/publish.py "$(CHANNEL_BUNDLE)" --send --channel @data_career_backstage

preview-improved: ## Preview the improved post for @data_career_backstage without sending
	$(MAKE) preview-data-career CHANNEL_BUNDLE="$(IMPROVED_BUNDLE)"

post-improved: ## Send the reviewed improved post to @data_career_backstage via TG_BOT_TOKEN
	$(MAKE) post-data-career CHANNEL_BUNDLE="$(IMPROVED_BUNDLE)"

# Content planner: idea registries per content type and the content plan (content-planner/README.md)
.PHONY: plan plan-chat stream-collect test-planner

plan: ## Validate idea registries and print the content plan (offline, never sends)
	$(PYTHON) content-planner/scripts/content_plan.py

plan-chat: ## Print the planning prompt, rules, registries and current plan for an AI chat
	@tail -n +1 content-planner/plan-prompt.md content-planner/config/config.yaml content-planner/registry/*.yaml
	@echo; $(PYTHON) content-planner/scripts/content_plan.py

stream-collect: ## Show new article candidates: make stream-collect STREAM=radio-t (reads public pages)
	@test -n "$(STREAM)" || { echo 'Set STREAM=<name from planner.streams>' >&2; exit 2; }
	@$(PYTHON) content-planner/scripts/collect_stream.py "$(STREAM)" $(ARGS)

test-planner: ## Test idea registry validation and the plan calendar (offline)
	cd content-planner && $(PYTHON) -m unittest discover -s tests -v

test: test-planner
