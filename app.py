import logging
import threading

from flask import Flask, jsonify, request, send_from_directory
from pydantic import ValidationError

from neon_bot.chatbot import ChatBot
from neon_bot.models import WebChatRequest

logging.basicConfig(level=logging.INFO)
app = Flask(__name__, static_folder=None)

_chatbot_lock = threading.Lock()
_chatbot: ChatBot | None = None


def get_chatbot() -> ChatBot:
    global _chatbot
    if _chatbot is None:
        _chatbot = ChatBot()
    return _chatbot


@app.route("/")
def index():
    return send_from_directory(".", "index.html")


@app.route("/<path:filename>")
def static_file(filename: str):
    if filename not in {"styles.css", "script.js"}:
        return jsonify({"error": "Not found"}), 404
    return send_from_directory(".", filename)


@app.route("/api/chat", methods=["POST"])
def chat():
    try:
        payload = WebChatRequest.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        details = [
            {"loc": list(error["loc"]), "msg": error["msg"], "type": error["type"]}
            for error in exc.errors(include_url=False)
        ]
        return jsonify({"error": "Invalid message", "details": details}), 400

    try:
        with _chatbot_lock:
            chatbot = get_chatbot()
            answer = chatbot.respond(payload.message)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 500
    except Exception as exc:
        logging.exception("The web chat API request failed.")
        return jsonify({"error": "The model service is temporarily unavailable."}), 502

    if answer is None:
        return jsonify({"error": "The model could not complete the response."}), 502
    return jsonify({"response": answer})


@app.route("/api/clear", methods=["POST"])
def clear():
    with _chatbot_lock:
        chatbot = get_chatbot()
        chatbot.reset_memory()
    return jsonify({"status": "cleared"})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8080, debug=False)
