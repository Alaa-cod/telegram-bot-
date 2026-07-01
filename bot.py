import os
import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters
from anthropic import Anthropic

# ---------- الإعدادات ----------
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")

if not TELEGRAM_BOT_TOKEN or not ANTHROPIC_API_KEY:
    raise RuntimeError(
        "لازم تضبط المتغيرات TELEGRAM_BOT_TOKEN و ANTHROPIC_API_KEY كمتغيرات بيئة (Environment Variables)."
    )

client = Anthropic(api_key=ANTHROPIC_API_KEY)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "أنت مساعد ذكاء اصطناعي متخصص في البرمجة فقط. "
    "تجاوب بالعربية إذا المستخدم كتب بالعربية، وبالإنجليزية إذا كتب بالإنجليزية. "
    "تشرح المفاهيم البرمجية، تصحح الأكواد، وتساعد في حل المشاكل التقنية. "
    "ردودك واضحة، مباشرة، ومختصرة إلا إذا طلب المستخدم تفصيل أكثر. "
    "إذا سُئلت عن شي مالوش علاقة بالبرمجة، ذكّر المستخدم بلطف إنك متخصص بالبرمجة فقط."
)

# نحتفظ بتاريخ محادثة بسيط لكل مستخدم (في الذاكرة فقط، يروح إذا البوت ريستارت)
user_histories: dict[int, list[dict]] = {}
MAX_HISTORY = 10  # آخر 10 رسائل لكل مستخدم


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_histories[update.effective_user.id] = []
    await update.message.reply_text(
        "أهلاً! 👋 أنا بوت مساعد بالبرمجة.\n"
        "اسألني عن أي موضوع برمجي: لغات، أخطاء بالكود، شروحات، أفضل الممارسات...\n"
        "استخدم /reset لمسح المحادثة والبدء من جديد."
    )


async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_histories[update.effective_user.id] = []
    await update.message.reply_text("تم مسح المحادثة ✅")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_text = update.message.text

    history = user_histories.setdefault(user_id, [])
    history.append({"role": "user", "content": user_text})
    history = history[-MAX_HISTORY:]

    await update.message.chat.send_action(action="typing")

    try:
        response = client.messages.create(
            model="claude-sonnet-4-5",
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=history,
        )
        reply_text = "".join(
            block.text for block in response.content if block.type == "text"
        )
    except Exception as e:
        logger.exception("خطأ بالاتصال بـ Anthropic API")
        reply_text = "حدث خطأ أثناء معالجة طلبك، حاول مرة ثانية بعد قليل."

    history.append({"role": "assistant", "content": reply_text})
    user_histories[user_id] = history[-MAX_HISTORY:]

    await update.message.reply_text(reply_text)


def main():
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("البوت شغال الحين...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
