#!/usr/bin/env python3
"""List chat identities from pending bot updates without printing tokens or messages."""
import json
from pathlib import Path
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

root = Path(__file__).resolve().parents[2]  # .ai/.tmp/<file> -> repository root
sys.path.insert(0, str(root / "tg-news-digester"))
from run import local_settings

token = local_settings(root / "tg-news-digester/.env", "TG_TEST_CHANNEL_ID").get("TG_BOT_TOKEN", "")
if not token:
    sys.exit("Bot token not configured")
try:
    request = Request("https://api.telegram.org/bot" + token + "/getUpdates", data=b"{}",
                      headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(request, timeout=10) as response:
        result = json.load(response)
    chats = {}
    for update in result.get("result", []):
        for key in ("my_chat_member", "channel_post", "edited_channel_post", "message", "edited_message"):
            chat = (update.get(key) or {}).get("chat", {})
            if isinstance(chat.get("id"), int):
                chats[chat["id"]] = {"id": chat["id"], "title": chat.get("title", ""), "type": chat.get("type", "")}
    print(json.dumps(list(chats.values()), ensure_ascii=False, indent=2))
except HTTPError as error:
    sys.exit(f"Telegram HTTP error: {error.code}")
except (URLError, TimeoutError, OSError, ValueError):
    sys.exit("Could not access Telegram API")
