import logging

from neon_bot.chatbot import ChatBot

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%H:%M:%S",
)


def main() -> None:
    try:
        chatbot = ChatBot()
        chatbot.chat()
        chatbot.report()
    except ValueError as exc:
        logging.getLogger(__name__).error("Configuration error: %s", exc)


if __name__ == "__main__":
    main()