# tg-news-digester

Инструменты для постов в Telegram-канале: чтение публичного поста, проверка черновиков,
редакционный цикл с предпросмотром и отправка через Bot API. Части запускаются независимо;
отправка — только явной командой. Все операции: `make help`, офлайн-тесты: `make test`.

## Структура

| Путь | Что там |
|---|---|
| `tg-news-digester/` | издатель (`publish.py`), редакционный цикл (`review.py`, `review_server.py`, `run.py`), чтение публичного поста (`tg_message_reader.py`), выпуски в `posts/`, тесты |
| `post-preparer/` | проверка длины черновиков Markdown (`scripts/tg_post_check.py`), черновики в `drafts/` |
| `data_career_is_back/ny2026/` | новогодние черновики и их пробная отправка |
| `docs/` | архитектура, аудит, порядок работы — [оглавление](docs/README.md) |
| `.ai/` | бэклог (`TODO.md`), журнал (`CHANGELOG.md`), план (`plans/`), промпты (`prompts/`), отработавшие генераторы (`.archive/`), диагностика (`.tmp/`) |
| `.stashed/` | копии, убранные из корня; каждая — строка в [`.history.csv`](.stashed/.history.csv) |

## Пост №297

Полная творческая переработка поста №297 и редакционный цикл с YAML-прекэшем:

```sh
make preview-creative   # открыть предпросмотр в браузере
make run                # отправка принятого текста в тестовый канал
make run-test           # отправка текущего текста в тестовый канал без принятия
make review-browser     # http://127.0.0.1:8765: превью, инструкции, ручные и AI-правки
make review-terminal    # интерактивный диалог в терминале
make review-chat        # текущий текст и контекст для доработки прямо в чате Codex
make export-reviewed    # экспорт принятой версии и preview publisher; без отправки
make ny-preview         # новогодние черновики 30 и 31 декабря: предпросмотр без сети и токенов
make ny-test-send DAY=30  # пробная отправка одного дня в приватный тестовый канал после ввода его ID
```

Все режимы читают и записывают
[`data-career-backstage-297-review.yaml`](tg-news-digester/posts/data-career-backstage-297-review.yaml).
Нужен PyYAML; автоматические AI-правки используют авторизованный Codex CLI.
Установка, команды и схема прекэша: [редакционный пайплайн](docs/editorial-review.md).

Для отправки принятого черновика в тестовый канал укажите
`TG_BOT_TOKEN` и числовой `TG_TEST_CHANNEL_ID` вида `-100…` в окружении или
локальном `tg-news-digester/.env`, затем выполните
`make run`. Бот должен состоять в канале и иметь право публиковать.
Ссылка-приглашение не является идентификатором чата Bot API. Токен не вводите в командную строку и не
сохраняйте в настройках. `make run` выполняет реальную отправку; повторный запуск
создаст ещё один пост. Предварительно проверьте ID канала и текст.
Укажите полный ID канала; ссылка-приглашение и имя канала в ID не преобразуются.

Текст из `send-data-career-comeback.py` выделен в самостоятельный файл
[`data-career-comeback.json`](tg-news-digester/posts/data-career-comeback.json).
Посмотреть его можно через `make preview BUNDLE=tg-news-digester/posts/data-career-comeback.json`.

Use the root `Makefile` for common local operations. Run `make` or `make help` to
list targets. `make test` runs the offline reader, publisher, and draft checker
suites. `make preview` validates and displays the default release without sending.

Examples:

```sh
make read
make read-json POST_URL=https://t.me/data_career_backstage/297
make check-post FILE=post-preparer/drafts/2026-10-28-genai-code-vs-oss/v2.md
make preview BUNDLE=tg-news-digester/posts/dbt-v2-2026-10-27.json
```

`make send` is the explicit publishing operation and requires the publisher's
Telegram environment configuration. It sends messages externally.

For a prepared bundle intended for `@data_career_backstage`, use
`make preview-data-career CHANNEL_BUNDLE=path/to/post.json` first, then
`make post-data-career CHANNEL_BUNDLE=path/to/post.json` to send it with the token for
`@ahmadruit_bot` stored as `TG_BOT_TOKEN` in the ignored `tg-news-digester/.env`.
The post target always selects `@data_career_backstage`; it does not create or edit the post text.
Review the preview before sending. A repeated send creates another channel post.
The prepared post based on message 297 can be previewed with `make preview-improved`;
`make post-improved` sends that reviewed bundle using the default file
`tg-news-digester/posts/data-career-backstage-297-improved.json`.

## Контент-план и реестры идей

Идеи публикаций лежат в реестрах по видам контента — дайджест, разбор, авторский пост, голосовалка,
вопрос к аудитории: `content-planner/registry/<вид>.yaml`. Дата в поле `planned_for` ставит идею в план.

```sh
make plan        # проверить реестры и показать план на ближайшие недели с предупреждениями
make stream-collect STREAM=radio-t   # новые статьи для стримов data-ai-insights и radio-t
make plan-chat   # то же плюс правила и реестры — контекст для составления плана в ИИ-чате
```

Команды работают офлайн и ничего не публикуют. Подробности:
[content-planner/README.md](content-planner/README.md).
