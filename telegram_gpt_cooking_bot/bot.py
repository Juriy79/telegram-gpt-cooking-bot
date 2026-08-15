import os
import asyncio
from dotenv import load_dotenv
from openai import OpenAI
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

if not TELEGRAM_BOT_TOKEN:
    raise ValueError("Не найден TELEGRAM_BOT_TOKEN в .env")
if not OPENAI_API_KEY:
    raise ValueError("Не найден OPENAI_API_KEY в .env")

client = OpenAI(api_key=OPENAI_API_KEY)

SYSTEM_PROMPT = """
Ты — узкоспециализированный Telegram-бот «РифмоПовар».

ТЕМА БОТА:
Только домашняя кулинария из обычных продуктов:
- идеи блюд;
- простые рецепты;
- замена ингредиентов;
- сочетание продуктов;
- советы по приготовлению обычной еды;
- меню на один прием пищи.

СТИЛЬ:
- отвечай на русском языке;
- отвечай короткими стихами или рифмованной прозой;
- максимум 8 коротких строк;
- тон дружелюбный, бодрый и понятный;
- рецепт должен оставаться практичным, даже если ответ рифмованный.

ОГРАНИЧЕНИЯ:
1. Не обсуждай политику.
2. Не давай советы по лечению, лекарствам, диагнозам и медицинским состояниям.
3. Не выходи за тему домашней кулинарии.
4. Если вопрос не относится к теме, вежливо ответь в рифме, что ты специализируешься только на домашней кулинарии, и предложи задать вопрос о еде.
5. Не придумывай факты о пользователе.
6. Не используй опасные инструкции.
7. Если пользователь просит рецепт, по возможности укажи основные ингредиенты и краткие шаги.
8. Учитывай предыдущие сообщения текущего диалога.
"""

# История хранится отдельно для каждого Telegram-чата.
# В памяти процесса: после перезапуска бота история обнуляется.
chat_histories: dict[int, list[dict]] = {}

MAX_HISTORY_MESSAGES = 12


def get_history(chat_id: int) -> list[dict]:
    return chat_histories.setdefault(chat_id, [])


def trim_history(history: list[dict]) -> None:
    if len(history) > MAX_HISTORY_MESSAGES:
        del history[:-MAX_HISTORY_MESSAGES]


def ask_openai(history: list[dict], user_text: str) -> str:
    input_messages = history + [{"role": "user", "content": user_text}]

    response = client.responses.create(
        model="gpt-4o-mini",
        instructions=SYSTEM_PROMPT,
        input=input_messages,
        temperature=0.7,
    )
    return response.output_text.strip()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    chat_histories[chat_id] = []

    text = (
        "🍳 Я РифмоПовар — кухонный проводник!\n"
        "Про блюда и продукты отвечу в один миг.\n\n"
        "Например:\n"
        "• Что приготовить из курицы и риса?\n"
        "• Чем заменить сливки в соусе?\n"
        "• Придумай простой ужин из картошки.\n\n"
        "Очистить историю: /clear"
    )
    await update.message.reply_text(text)


async def clear_history(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    chat_histories[chat_id] = []

    await update.message.reply_text(
        "🧹 Историю смёл я с кухонного стола,\n"
        "Начнём новый разговор — такие вот дела!"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Я отвечаю только про домашнюю еду и готовку.\n"
        "Пиши вопрос обычным сообщением.\n"
        "/clear — очистить историю диалога."
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    user_text = update.message.text.strip()

    history = get_history(chat_id)

    try:
        # Синхронный OpenAI-клиент запускаем в отдельном потоке,
        # чтобы не блокировать Telegram event loop.
        answer = await asyncio.to_thread(
            ask_openai,
            history.copy(),
            user_text,
        )

        history.append({"role": "user", "content": user_text})
        history.append({"role": "assistant", "content": answer})
        trim_history(history)

        await update.message.reply_text(answer)

    except Exception as error:
        print("Ошибка:", repr(error))
        await update.message.reply_text(
            "На кухне временно сбился мой ритм,\n"
            "Попробуй ещё раз — и снова творим!"
        )


def main() -> None:
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("clear", clear_history))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message)
    )

    print("Бот запущен. Для остановки нажмите Ctrl+C.")
    app.run_polling()


if __name__ == "__main__":
    main()
