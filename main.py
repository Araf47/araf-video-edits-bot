#!/usr/bin/env python3
"""Araf Video Edits — demo order-taking Telegram bot.

Demo only: orders are kept in memory and logged to stdout (no database).
The bot token is NEVER stored in this file — it is read from the
TELEGRAM_BOT_TOKEN environment variable at runtime.

Run:
    pip install -r requirements.txt
    TELEGRAM_BOT_TOKEN=<token from @BotFather> python main.py
"""

import logging
import os
import sys

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

PORTFOLIO_URL = (
    "https://drive.google.com/drive/folders/1ZYTZ6eNXg5MsLodzR-zH3Zghg2hpdvNE"
)

SERVICES = {
    "shorts": {
        "name": "YouTube Shorts Editing",
        "blurb": "Viral-style vertical Shorts — sharp band over blurred fill, "
                 "film dialogue captions, hook in the first 3 seconds.",
    },
    "reels": {
        "name": "Instagram Reels Editing",
        "blurb": "Scroll-stopping Reels — fast cuts, clean captions, "
                 "ready for Reels / TikTok / Shorts.",
    },
    "tiktok": {
        "name": "TikTok Editing",
        "blurb": "TikTok-native edits — trend-aware pacing, captions, "
                 "and a strong opening hook.",
    },
    "website": {
        "name": "Website (Shopify / WordPress)",
        "blurb": "Store or business website — Shopify or WordPress, "
                 "clean design, mobile-friendly.",
    },
}

PRICE_LINE = "From $15  •  48-hour delivery  •  1 free revision"

# Conversation states
SERVICE, DETAILS, DEADLINE, CONTACT, CONFIRM = range(5)

# Demo-only in-memory order store (lost on restart, by design)
ORDERS: list[dict] = []

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("araf-video-edits-bot")


# ---------------------------------------------------------------------------
# Keyboards
# ---------------------------------------------------------------------------

def service_menu_keyboard() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(s["name"], callback_data=f"service:{key}")]
        for key, s in SERVICES.items()
    ]
    rows.append([InlineKeyboardButton("📂 See portfolio", callback_data="portfolio")])
    return InlineKeyboardMarkup(rows)


def service_detail_keyboard(service_key: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("✅ Place an order", callback_data=f"order:{service_key}")],
            [InlineKeyboardButton("⬅️ Back to services", callback_data="menu")],
        ]
    )


def confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("✅ Confirm order", callback_data="confirm"),
                InlineKeyboardButton("❌ Cancel", callback_data="cancel_order"),
            ]
        ]
    )


def contact_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("Use my Telegram profile", callback_data="contact:profile")]]
    )


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Welcome message + service menu."""
    text = (
        "👋 Hi! I'm the order bot for **Araf Kabir Fahad** — short-form video "
        "editor.\n\n"
        "Pick a service below to see the price and place an order. "
        "Araf replies personally within 24 hours.\n\n"
        f"{PRICE_LINE}"
    )
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(
            text, reply_markup=service_menu_keyboard(), parse_mode="Markdown"
        )
    else:
        await update.message.reply_text(
            text, reply_markup=service_menu_keyboard(), parse_mode="Markdown"
        )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """List commands."""
    await update.message.reply_text(
        "🤖 *Araf Video Edits — commands*\n\n"
        "/start — show the service menu\n"
        "/order — start a new order\n"
        "/portfolio — see Araf's video editing portfolio\n"
        "/help — show this list\n"
        "/cancel — cancel the order you are placing",
        parse_mode="Markdown",
    )


async def portfolio_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send the portfolio link."""
    text = (
        "📂 *Portfolio — Araf Kabir Fahad*\n"
        "Short-form video editor (YouTube Shorts, Reels, TikTok) "
        "and Shopify / WordPress websites.\n\n"
        f"Watch the work here:\n{PORTFOLIO_URL}"
    )
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(
            text, reply_markup=service_menu_keyboard(), parse_mode="Markdown"
        )
    else:
        await update.message.reply_text(text, parse_mode="Markdown")


# ---------------------------------------------------------------------------
# Service browsing (outside the order conversation)
# ---------------------------------------------------------------------------

async def show_service(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show one service's details when its menu button is tapped."""
    query = update.callback_query
    await query.answer()
    key = query.data.split(":", 1)[1]
    service = SERVICES.get(key)
    if service is None:
        await query.edit_message_text("Unknown service — please pick from /start.")
        return
    await query.edit_message_text(
        f"🎬 *{service['name']}*\n\n{service['blurb']}\n\n{PRICE_LINE}",
        reply_markup=service_detail_keyboard(key),
        parse_mode="Markdown",
    )


async def show_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Back-to-menu button."""
    await start(update, context)


# ---------------------------------------------------------------------------
# Order flow (ConversationHandler)
# ---------------------------------------------------------------------------

async def start_order(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Entry point: 'Place an order' button or /order command."""
    if update.callback_query:
        query = update.callback_query
        await query.answer()
        key = query.data.split(":", 1)[1]
        context.user_data["service"] = key
        await query.edit_message_text(
            f"📝 *Order — {SERVICES[key]['name']}*\n\n"
            "Send the video link (YouTube / Drive / TikTok) or describe "
            "what you want edited.",
            parse_mode="Markdown",
        )
        return DETAILS

    # /order command: ask which service first
    await update.message.reply_text(
        "Which service do you want to order?",
        reply_markup=service_menu_keyboard(),
    )
    return SERVICE


async def order_service_picked(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Service picked after /order — move on to details."""
    query = update.callback_query
    await query.answer()
    key = query.data.split(":", 1)[1]
    context.user_data["service"] = key
    await query.edit_message_text(
        f"📝 *Order — {SERVICES[key]['name']}*\n\n"
        "Send the video link (YouTube / Drive / TikTok) or describe "
        "what you want edited.",
        parse_mode="Markdown",
    )
    return DETAILS


async def order_details(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Video link / description received — ask for the deadline."""
    context.user_data["details"] = update.message.text.strip()
    await update.message.reply_text(
        "⏰ When do you need it done? (e.g. \"in 2 days\", \"by Friday\", "
        "\"no rush\")"
    )
    return DEADLINE


async def order_deadline(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Deadline received — ask for contact info."""
    context.user_data["deadline"] = update.message.text.strip()
    user = update.effective_user
    handle = f"@{user.username}" if user.username else user.first_name
    context.user_data["profile_contact"] = handle
    await update.message.reply_text(
        "📞 How can Araf reach you? Send your name / email / WhatsApp, "
        "or tap the button to use your Telegram profile.",
        reply_markup=contact_keyboard(),
    )
    return CONTACT


async def order_contact_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Contact typed as text — show the order summary for confirmation."""
    context.user_data["contact"] = update.message.text.strip()
    return await show_confirmation(update, context)


async def order_contact_profile(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """'Use my Telegram profile' button — show the summary."""
    query = update.callback_query
    await query.answer()
    context.user_data["contact"] = context.user_data.get(
        "profile_contact", update.effective_user.first_name
    )
    return await show_confirmation(update, context)


async def show_confirmation(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Show the order summary with Confirm / Cancel buttons."""
    data = context.user_data
    summary = (
        "🧾 *Please confirm your order*\n\n"
        f"Service: *{SERVICES[data['service']]['name']}*\n"
        f"Video / brief: {data['details']}\n"
        f"Deadline: {data['deadline']}\n"
        f"Contact: {data['contact']}\n\n"
        f"{PRICE_LINE}\n"
        "Payment: escrow or Payoneer / crypto (USDT/USDC) — "
        "Araf confirms the exact payment after replying."
    )
    if update.callback_query:
        await update.callback_query.edit_message_text(
            summary, reply_markup=confirm_keyboard(), parse_mode="Markdown"
        )
    else:
        await update.message.reply_text(
            summary, reply_markup=confirm_keyboard(), parse_mode="Markdown"
        )
    return CONFIRM


async def confirm_order(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Order confirmed — log it (demo: stdout + memory only) and thank the user."""
    query = update.callback_query
    await query.answer()
    data = context.user_data
    order = {
        "service": SERVICES[data["service"]]["name"],
        "details": data["details"],
        "deadline": data["deadline"],
        "contact": data["contact"],
        "telegram_user": update.effective_user.username or update.effective_user.id,
    }
    ORDERS.append(order)
    logger.info("NEW ORDER: %s", order)
    await query.edit_message_text(
        "🎉 *Order received!*\n\n"
        "Thank you — Araf will reply within 24 hours to confirm the price "
        "and start your edit.\n\n"
        "Want another service? Send /start to see the menu again.",
        parse_mode="Markdown",
    )
    context.user_data.clear()
    return ConversationHandler.END


async def cancel_order(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Order cancelled from the summary buttons."""
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "Order cancelled — no problem! Send /start whenever you are ready."
    )
    context.user_data.clear()
    return ConversationHandler.END


async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """ /cancel command — works inside and outside the order flow."""
    if update.message:
        await update.message.reply_text(
            "Order cancelled — no problem! Send /start whenever you are ready."
        )
    context.user_data.clear()
    return ConversationHandler.END


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def build_application() -> Application:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        print(
            "ERROR: TELEGRAM_BOT_TOKEN is not set.\n"
            "Get the token from @BotFather and run:\n"
            "  TELEGRAM_BOT_TOKEN=<your token> python main.py",
            file=sys.stderr,
        )
        sys.exit(1)

    app = Application.builder().token(token).build()

    order_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(start_order, pattern=r"^order:"),
            CommandHandler("order", start_order),
        ],
        states={
            SERVICE: [
                CallbackQueryHandler(order_service_picked, pattern=r"^service:"),
            ],
            DETAILS: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, order_details),
            ],
            DEADLINE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, order_deadline),
            ],
            CONTACT: [
                CallbackQueryHandler(order_contact_profile, pattern=r"^contact:profile$"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, order_contact_text),
            ],
            CONFIRM: [
                CallbackQueryHandler(confirm_order, pattern=r"^confirm$"),
                CallbackQueryHandler(cancel_order, pattern=r"^cancel_order$"),
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel_command)],
        allow_reentry=True,
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("portfolio", portfolio_command))
    app.add_handler(CommandHandler("cancel", cancel_command))
    app.add_handler(order_conv)
    app.add_handler(CallbackQueryHandler(show_service, pattern=r"^service:"))
    app.add_handler(CallbackQueryHandler(portfolio_command, pattern=r"^portfolio$"))
    app.add_handler(CallbackQueryHandler(show_menu, pattern=r"^menu$"))

    return app


def main() -> None:
    app = build_application()
    logger.info("Araf Video Edits bot starting (polling)…")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
