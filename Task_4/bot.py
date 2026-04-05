"""
Telegram long-polling bot — Synth Flux Chronicles RAG assistant.

Run:
    python bot.py

Requires TELEGRAM_BOT_TOKEN and OPENAI_API_KEY in .env (or environment).
"""

import logging
import os

from dotenv import load_dotenv
from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

from rag import RAGPipeline

load_dotenv()

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# Initialise RAG pipeline once at startup (loads ChromaDB index)
rag = RAGPipeline()


# ---------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Hello! I'm the *Synth Flux Chronicles* assistant.\n\n"
        "Ask me anything about the universe — characters, factions, "
        "battles, technology, planets.\n\n"
        "*Examples:*\n"
        "• Who is Xarn Velgor?\n"
        "• What is the Void Core?\n"
        "• How does Synth Flux work?\n"
        "• Describe the Battle of Solara.",
        parse_mode="Markdown",
    )


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "*Commands:*\n"
        "/start — welcome message\n"
        "/help  — this help\n\n"
        "Just send any question in plain text and I'll search "
        "the knowledge base for you.",
        parse_mode="Markdown",
    )


async def handle_question(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.message.text.strip()
    if not query:
        return

    # Show typing indicator while processing
    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id, action=ChatAction.TYPING
    )

    logger.info("Query from %s: %s", update.effective_user.username, query)

    try:
        result = rag.answer(query)
    except Exception as exc:
        logger.exception("RAG pipeline error")
        await update.message.reply_text(
            f"An error occurred while processing your question:\n`{exc}`",
            parse_mode="Markdown",
        )
        return

    answer = result["answer"]

    if result["low_confidence"]:
        reply = f"{answer}"
    else:
        sources_lines = "\n".join(
            f"  • `{src}` (score {score:.2f})"
            for src, score in zip(result["sources"], result["scores"])
        )
        reply = f"{answer}\n\n*Sources:*\n{sources_lines}"

    await update.message.reply_text(reply, parse_mode="Markdown")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not set")

    app = Application.builder().token(token).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help",  cmd_help))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_question))

    logger.info("Bot is running (long-polling)...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
