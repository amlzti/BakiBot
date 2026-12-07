"""Drive the real bot (handlers, conversation states, buttons) against a fake Telegram server.

Every Bot API call is answered locally and recorded, so a test can act like a user
("type /start", "tap 🍛 Makan", "tap RM8") and read what the bot sent back.
"""
from __future__ import annotations

import asyncio
import html
import itertools
import json
import re
import time as _time

from telegram import Update
from telegram.ext import ExtBot

BOT_USER = {"id": 999, "is_bot": True, "first_name": "BakiBot", "username": "BakiBotTest_bot"}


def _plain(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text or "")
    return html.unescape(text)


def _jsonable(value):
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return value
    return value


class FakeTelegram:
    by_chat: dict[int, "FakeTelegram"] = {}
    active: "FakeTelegram | None" = None
    ids = itertools.count(1)  # shared, so message ids never clash between users

    def __init__(self, user_id: int = 1, first_name: str = "Aina"):
        FakeTelegram.by_chat[user_id] = self
        self.user = {"id": user_id, "is_bot": False, "first_name": first_name}
        self.chat = {"id": user_id, "type": "private", "first_name": first_name}
        self.messages: dict[int, dict] = {}   # bot messages by id, kept up to date on edit
        self.log: list[tuple[str, str]] = []  # (who, rendered text) in order
        self.toasts: list[str] = []
        self.reply_kb: list[list[str]] | None = None
        self.blocked = False  # True: the user blocked the bot, so sending to them fails

    # Bot API ------------------------------------------------------------------------
    async def handle(self, endpoint: str, data: dict):
        data = {k: _jsonable(v) for k, v in data.items()}
        if endpoint == "getMe":
            return BOT_USER
        if self.blocked and endpoint in ("sendMessage", "editMessageText", "editMessageReplyMarkup"):
            from telegram.error import Forbidden
            raise Forbidden("Forbidden: bot was blocked by the user")
        if endpoint == "sendMessage":
            mid = next(self.ids)
            msg = {"message_id": mid, "date": int(_time.time()), "chat": self.chat, "from": BOT_USER,
                   "text": _plain(data.get("text", ""))}
            markup = data.get("reply_markup")
            if isinstance(markup, dict) and "inline_keyboard" in markup:
                msg["reply_markup"] = markup
            elif isinstance(markup, dict) and "keyboard" in markup:
                self.reply_kb = [[b["text"] if isinstance(b, dict) else b for b in row]
                                 for row in markup["keyboard"]]
            self.messages[mid] = msg
            self._record("bot", msg, markup)
            return msg
        if endpoint in ("editMessageText", "editMessageReplyMarkup"):
            msg = self.messages[int(data["message_id"])]
            if endpoint == "editMessageText":
                msg["text"] = _plain(data["text"])
            markup = data.get("reply_markup")
            if markup:
                msg["reply_markup"] = markup
            else:
                msg.pop("reply_markup", None)
            self._record("edit", msg, markup)
            return msg
        if endpoint == "answerCallbackQuery":
            if data.get("text"):
                self.toasts.append(data["text"])
                self.log.append(("toast", data["text"]))
            return True
        return True  # setMyCommands, setChatMenuButton, sendChatAction...

    rejected_buttons: list[str] = []  # buttons the bot made that its own guard would refuse

    def _record(self, who: str, msg: dict, markup) -> None:
        from bakibot.bot import valid_button
        for row in (markup or {}).get("inline_keyboard", []) if isinstance(markup, dict) else []:
            for b in row:
                if "callback_data" in b and not valid_button(b["callback_data"]):
                    FakeTelegram.rejected_buttons.append(b["callback_data"])
        out = msg["text"]
        if isinstance(markup, dict) and markup.get("inline_keyboard"):
            for row in markup["inline_keyboard"]:
                out += "\n" + "  ".join(f"[{b['text']}]" for b in row)
        elif isinstance(markup, dict) and markup.get("keyboard"):
            out += "\n(butang bawah chat: " + " | ".join(" ".join(r) for r in self.reply_kb) + ")"
        elif isinstance(markup, dict) and markup.get("force_reply"):
            out += f"\n(kotak taip: \"{markup.get('input_field_placeholder', '')}\")"
        if who == "edit":
            out = "✏️ (mesej dikemas kini)\n" + out
        self.log.append(("bot", out))

    # What the user does ---------------------------------------------------------------
    def message_update(self, text: str) -> dict:
        msg = {"message_id": next(self.ids), "date": int(_time.time()), "chat": self.chat,
               "from": self.user, "text": text}
        if text.startswith("/"):
            msg["entities"] = [{"type": "bot_command", "offset": 0, "length": len(text.split()[0])}]
        return {"update_id": next(self.ids), "message": msg}

    def find_button(self, label: str) -> tuple[dict, dict]:
        """The newest bot message with an inline button whose text contains `label`."""
        for mid in sorted(self.messages, reverse=True):
            msg = self.messages[mid]
            for row in (msg.get("reply_markup") or {}).get("inline_keyboard", []):
                for b in row:
                    if label in b["text"] and "callback_data" in b:
                        return msg, b
        raise AssertionError(f"No button {label!r} on screen")

    def last_bot(self) -> str:
        return next((t for who, t in reversed(self.log) if who == "bot"), "")


class Harness:
    def __init__(self, app, tg: FakeTelegram):
        self.app, self.tg = app, tg
        self.errors: list[BaseException] = []

    @classmethod
    async def create(cls, build_app, **kw):
        tg = FakeTelegram(**kw)

        async def fake_post(bot_self, endpoint, data, **_):
            target = FakeTelegram.by_chat.get(int(data.get("chat_id") or 0)) or FakeTelegram.active or tg
            return await target.handle(endpoint, data)

        ExtBot._do_post = fake_post
        app = build_app("123:TEST")
        h = cls(app, tg)

        async def on_error(update, context):
            h.errors.append(context.error)
            tg.log.append(("error", repr(context.error)))

        app.add_error_handler(on_error)
        await app.initialize()
        return h

    async def _send(self, raw: dict) -> None:
        FakeTelegram.active = self.tg
        await self.app.process_update(Update.de_json(raw, self.app.bot))

    async def type(self, text: str) -> str:
        """User types (or taps a button under the chat box, which sends its text)."""
        self.tg.log.append(("user", f"⌨️ {text}"))
        await self._send(self.tg.message_update(text))
        return self.tg.last_bot()

    async def tap(self, label: str) -> str:
        msg, button = self.tg.find_button(label)
        self.tg.log.append(("user", f"👆 [{button['text']}]"))
        await self._send({"update_id": next(self.tg.ids), "callback_query": {
            "id": str(next(self.tg.ids)), "from": self.tg.user, "chat_instance": "x",
            "data": button["callback_data"], "message": dict(msg)}})
        return self.tg.last_bot()

    async def press(self, data: str, message: dict | None = None) -> str:
        """Send any button data, even one no button on screen has (stale or forged taps)."""
        msg = message or (self.tg.messages[max(self.tg.messages)] if self.tg.messages else
                          {"message_id": 1, "date": int(_time.time()), "chat": self.tg.chat,
                           "from": BOT_USER, "text": ""})
        self.tg.log.append(("user", f"👆 (data) {data}"))
        await self._send({"update_id": next(self.tg.ids), "callback_query": {
            "id": str(next(self.tg.ids)), "from": self.tg.user, "chat_instance": "x",
            "data": data, "message": dict(msg)}})
        return self.tg.last_bot()

    async def block(self, blocked: bool = True) -> None:
        """The user blocks (or unblocks) the bot; Telegram tells the bot with a my_chat_member update."""
        self.tg.blocked = blocked
        old, new = ("member", "kicked") if blocked else ("kicked", "member")
        self.tg.log.append(("user", "🚫 block bot" if blocked else "✅ unblock bot"))
        await self._send({"update_id": next(self.tg.ids), "my_chat_member": {
            "chat": self.tg.chat, "from": self.tg.user, "date": int(_time.time()),
            "old_chat_member": {"user": BOT_USER, "status": old, "until_date": 0},
            "new_chat_member": {"user": BOT_USER, "status": new, "until_date": 0}}})

    async def call(self, coro) -> str:
        FakeTelegram.active = self.tg
        await coro
        return self.tg.last_bot()

    def note(self, text: str) -> None:
        self.tg.log.append(("note", text))

    async def close(self):
        await self.app.shutdown()


def run(coro):
    return asyncio.run(coro)
