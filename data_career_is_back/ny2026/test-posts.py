#!/usr/bin/env python3
"""Preview the New Year drafts; --send posts one day to the confirmed private test channel."""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

here = Path(__file__).resolve().parent
app = here.parents[1] / "tg-news-digester"
sys.path.insert(0, str(app))
import publish  # noqa: E402  shared HTML validation and sender


def confirm_private_channel(token, channel, url, timeout):
    """Return the channel title only if getChat reports this exact private channel."""
    try:
        request = Request(url.format(token=token), data=json.dumps({"chat_id": channel}).encode(),
                          headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=timeout) as response:
            info = json.load(response)["result"]
        if (str(info["id"]) != channel or info["type"] != "channel"
                or info.get("username") or info.get("active_usernames")):
            raise ValueError
        title = info["title"]
        return title if title.isprintable() else ascii(title)
    except Exception:
        # urllib errors can carry the request URL, and with it the token.
        raise publish.PublishError(
            "getChat: приватный канал не подтверждён. Проверь ID, токен и права бота.") from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("part", nargs="?", default="all", help="День из settings (30 или 31) либо all")
    parser.add_argument("--send", action="store_true", help="Отправить один день в приватный тестовый канал")
    parser.add_argument("--start-at", type=int, default=1, help="Номер сообщения внутри выбранной части, с 1")
    parser.add_argument("--settings", type=Path, default=here / "settings.json")
    parser.add_argument("--env-file", type=Path, default=app / ".env")
    args = parser.parse_args(argv)
    try:
        settings = json.loads(args.settings.read_text(encoding="utf-8"))
        parts, url, timeout, delay, id_pattern = (settings[key] for key in (
            "parts", "get_chat_url", "get_chat_timeout_seconds", "send_delay_seconds", "channel_id_pattern"))
        if args.part != "all" and args.part not in parts:
            parser.error(f"Неизвестная часть {args.part}: {', '.join(parts)} или all")
        if args.send and args.part == "all":
            parser.error("Для отправки явно выбери один день: " + ", ".join(parts))
        messages, notes = [], []
        for day in parts if args.part == "all" else [args.part]:
            path = args.settings.parent / parts[day]["bundle"]
            loaded = publish.load_messages(path)  # validates the whole part before any send
            if len(loaded) != parts[day]["messages"]:
                raise publish.PublishError(
                    f"{path.name}: ожидалось сообщений {parts[day]['messages']}, найдено {len(loaded)}")
            messages += loaded
            notes += json.loads(path.read_text(encoding="utf-8")).get("pending_confirmation") or []
        if not 1 <= args.start_at <= len(messages):
            raise publish.PublishError("--start-at вне выбранной части")
        batch = list(enumerate(messages, 1))[args.start_at - 1:]
        for index, message in batch:
            print(f"\n--- {index}/{len(messages)} (HTML preview) ---\n{message}")
        for note in notes:
            print(f"\n⚠ Подтвердить перед финальной публикацией: {note}")
        if not args.send:
            return 0
        from run import local_settings  # lazy: run imports PyYAML, which preview must not need
        local = local_settings(args.env_file, "TG_TEST_CHANNEL_ID")
        token = (os.environ.get("TG_BOT_TOKEN") or local.get("TG_BOT_TOKEN") or "").strip()
        channel = (os.environ.get("TG_TEST_CHANNEL_ID") or local.get("TG_TEST_CHANNEL_ID") or "").strip()
        main_channel = (os.environ.get("TG_CHANNEL_ID")
                        or local_settings(args.env_file, "TG_CHANNEL_ID").get("TG_CHANNEL_ID") or "").strip()
        if not token or not re.fullmatch(id_pattern, channel):
            raise publish.PublishError(
                f"Нужны TG_BOT_TOKEN и числовой TG_TEST_CHANNEL_ID вида -100… в окружении или {args.env_file}. "
                "Другой канал не используется.")
        if channel == main_channel:
            raise publish.PublishError("TG_TEST_CHANNEL_ID совпадает с TG_CHANNEL_ID")
        title = confirm_private_channel(token, channel, url, timeout)
        print(f"\nПробный прогон черновиков, текст не принят. Тестовый канал «{title}» ({channel}). "
              f"Сообщений: {len(batch)}. Повторный запуск создаст дубли.")
        try:
            typed = input("Для отправки введи полный ID тестового канала: ").strip()
        except EOFError:
            typed = ""
        if typed != channel:
            raise publish.PublishError("Отменено: ID не подтверждён, ничего не отправлено")
        for index, message in batch:
            if index > args.start_at:
                time.sleep(delay)
            try:
                message_id = publish.send_message(token, channel, message)
            except publish.PublishError as exc:
                raise publish.PublishError(
                    f"Остановлено на №{index}: {exc} Сверь канал; первое неотправленное — через --start-at N."
                ) from None
            print(f"Отправлено {index}/{len(messages)}: message_id={message_id}", flush=True)
    except KeyError as exc:
        print(f"Ошибка: в {args.settings} нет ключа {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError, ImportError) as exc:  # ImportError: sending needs PyYAML via run
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
