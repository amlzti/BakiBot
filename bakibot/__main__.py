import logging
import sys

from telegram import Update

from . import config
from .bot import build_app


def main() -> None:
    logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    if not config.BOT_TOKEN:
        sys.exit("BOT_TOKEN is not set. Get one from @BotFather and put it in .env")
    build_app(config.BOT_TOKEN).run_polling(
        drop_pending_updates=True,
        # my_chat_member: Telegram says when a user blocks or unblocks the bot
        allowed_updates=[Update.MESSAGE, Update.CALLBACK_QUERY, Update.MY_CHAT_MEMBER],
    )


if __name__ == "__main__":
    main()
