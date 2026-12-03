# tg-news-digester

Русский разбор dbt v2 с источниками и небольшой CLI для публикации серии сообщений
в заданный Telegram-канал. Python 3.10+, только стандартная библиотека.

## Готовый выпуск

[`posts/dbt-v2-2026-10-27.json`](posts/dbt-v2-2026-10-27.json) — четыре сообщения,
сверенные с документацией 27 октября 2026 по времени Asia/Tbilisi:

1. Rust/ADBC, строгая конфигурация, Parquet Information Schema, различия `dbt` и `dbt-oss`.
2. Локальная разработка в DuckDB, экспериментальные local unit tests и multi-adapter,
   практический кейс Snowflake/DuckDB с ограничением версии 2.0.6.
3. Сравнение dbt v2, SQLMesh, OpenDBT (`memiiso/opendbt`) и Bruin.
4. Выводы для BigQuery + ClickHouse + Trino/Spark, agent skills и план небольшого PoC.

В `sources` лежит карта первоисточников. Оценки явно отделены от документированных
возможностей, а сообщения участников Reddit используются как контекст обсуждения.
Движки, миграция warehouse и производительность в этой работе не тестировались.
Сведения о beta/experimental и доступности функций относятся к указанной дате.

| Задача | Что проверить первым | Причина и ограничение |
| --- | --- | --- |
| Развить существующий dbt-проект | dbt v2 | Совместимый язык моделей; проверить адаптеры, пакеты и состав дистрибутива |
| Быстрые unit-тесты BigQuery/Snowflake | dbt v2 local compute | Эксперимент; нужны upstream-схемы и strict analysis; возможны ошибки перевода |
| Планировать изменения и backfill | SQLMesh | Plan, интервалы и virtual environments; нужен собственный state |
| Расширить Python dbt Core | OpenDBT | Python/dlt и каталог; совместимость с Rust v2 не установлена |
| Быстро собрать ingestion → SQL/Python → quality | Bruin | Общий DAG; трансферы между движками и переносимость SQL проверяются отдельно |

[Читать готовый разбор](posts/dbt-v2-2026-10-27.md) — Markdown-предпросмотр выпуска.

## Посмотреть текст

Из корня репозитория:

```bash
python3 publish.py posts/dbt-v2-2026-10-27.json
```

Это предпросмотр HTML в терминале. Без `--send` программа не обращается к Telegram,
не требует токена и не публикует сообщения. Чтобы проверить итоговое отображение,
первую реальную отправку можно направить в свой тестовый канал.

## Прочитать публичный пост

Из каталога `tg-news-digester/`:

```bash
./tg-message-reader 'https://t.me/data_career_backstage/297'
./tg-message-reader 'https://t.me/data_career_backstage/297' --format html
./tg-message-reader 'https://t.me/data_career_backstage/297' --format json
```

По умолчанию печатается Markdown только для указанного поста. `plain` и `html`
выдают тело в соответствующем формате; `json` добавляет канонический URL, канал и ID.
Для запуска нужны Python 3.10+ и интернет только в момент чтения. Поддерживаются
прямые публичные ссылки `https://t.me/<channel>/<id>`. Приватные ссылки, приглашения,
недоступные посты и неизвестная разметка завершаются ошибкой. Входящий текст считается
недоверенными данными; ссылки не открываются, медиа не скачивается. Проверки читателя
работают на сохранённых HTML fixtures и не обращаются к Telegram:
`python3 -m unittest discover -s tests -p 'test_tg_message_reader.py' -v`.

## Опубликовать

Создайте бота через BotFather и добавьте его администратором канала с правом
публикации сообщений. Задайте переменные в окружении. В Bash токен можно ввести
без сохранения значения в истории команд:

```bash
read -rsp 'Telegram bot token: ' TG_BOT_TOKEN
export TG_BOT_TOKEN
export TG_CHANNEL_ID='@your_channel'
python3 publish.py posts/dbt-v2-2026-10-27.json --send
```

Для приватного канала вместо `@username` укажите числовой `chat_id` вида `-100...`.
`--channel` переопределяет `TG_CHANNEL_ID`. Не передавайте токен аргументом команды,
не сохраняйте его в JSON и не коммитьте. `.env.example` — образец переменных;
автоматической загрузки `.env` нет.

Перед отправкой проверяются **все** сообщения. Поддерживается ограниченный HTML:
`b`, `i`, `a href="https://..."`, `code`, `pre`. Не используются таблицы Markdown
или разрезание HTML посреди тега. Лимит проверяется по отображаемому тексту,
консервативно в UTF-16 units; превью ссылок отключены. Между сообщениями — пауза 1.1 с.

Успешный ответ печатает номер части и `message_id`. При ошибке отправка останавливается;
автоматических повторов, включая 429/5xx, нет. Если соединение оборвалось, Telegram
мог уже принять сообщение: сначала проверьте канал. Затем явно продолжите с первой
неотправленной части, например:

```bash
python3 publish.py posts/dbt-v2-2026-10-27.json --send --start-at 3
```

Повторный полный запуск с `--send` создаст дубликаты. Журнал доставки и защита от
параллельных запусков здесь не реализованы: запускайте только один publisher для выпуска.
Наличие кода в GitHub само по себе ничего не публикует; расписание не настроено.

## Добавить другой выпуск

Создайте JSON с непустым массивом `messages` (строки HTML). Остальные поля —
метаданные для редактора: рекомендуется сохранять `id`, `as_of`, `primary_source`
и `sources`. Публикуются только строки из `messages`. Длинный разбор разбивайте
на законченные сообщения вручную. CLI не скачивает новости и не генерирует
новый текст по ссылке: он отправляет уже подготовленный редакционный выпуск.

## Проверки

```bash
python3 -m unittest discover -s tests -v
python3 publish.py posts/dbt-v2-2026-10-27.json
```

Тесты проверяют отсутствие сети в preview, лимиты/HTML, отправку Unicode,
остановку на частичной ошибке, явное продолжение и отсутствие токена в ошибках.
Telegram API в тестах подменяется; реальный канал не используется.

## Основные источники

- [dbt v2 upgrade guide](https://docs.getdbt.com/docs/dbt-versions/dbt-upgrade/upgrading-to-v2)
- [Local unit tests](https://docs.getdbt.com/docs/build/unit-tests#run-unit-tests-locally)
- [dbt OSS: состав поставки](https://docs.getdbt.com/docs/local/install-dbt-v2)
- [Static analysis и login](https://docs.getdbt.com/docs/build/about-static-analysis)
- [SQLMesh multi-engine](https://github.com/SQLMesh/sqlmesh/blob/main/docs/guides/multi_engine.md)
- [OpenDBT](https://github.com/memiiso/opendbt)
- [Bruin](https://getbruin.com/docs/bruin/)
- [Практический кейс Greybeam](https://www.greybeam.ai/blog/run-dbt-on-snowflake-and-duckdb)
- [Тред о multi-engine](https://www.reddit.com/r/dataengineering/comments/1xbt65i/i_tested_dbt_v2_and_how_to_run_multiple_engines/)
- [Тред о зрелости dbt 2](https://www.reddit.com/r/dataengineering/comments/1wv2jo5/thoughts_on_dbt_2_maturity/)
- [Telegram sendMessage](https://core.telegram.org/bots/api#sendmessage)
