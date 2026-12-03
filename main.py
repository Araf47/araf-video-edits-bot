#!/usr/bin/env python3
"""Araf Video Edits — demo order-taking Telegram bot.

Demo only: orders are kept in memory and logged to stdout (no database).
The bot token is NEVER stored in this file — it is read from the
TELEGRAM_BOT_TOKEN environment variable at runtime.

Run:
    pip install -r requirements.txt
    TELEGRAM_BOT_TOKEN=<token from @BotFather> python main.py

Hosting (free): Render free Web Service + a free UptimeRobot monitor
pinging /health every 5 minutes keeps the service awake 24/7.
The bot also serves GET /health on $PORT (default 8080 locally).
"""

import logging
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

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

VIDEO_PACKAGE = (
    "From $15 — 1 video up to 60 seconds • captions + hook in the "
    "first 3 seconds • fast retention-focused cuts • clean audio • "
    "48-hour delivery • 1 free revision"
)

WEBSITE_PACKAGE = (
    "From $80 — modern business website / landing page • Shopify or "
    "WordPress • clean design, mobile-friendly"
)

SERVICES = {
    "shorts": {
        "name": "YouTube Shorts Editing",
        "blurb": "Viral-style vertical Shorts — sharp band over blurred fill, "
                 "film dialogue captions, hook in the first 3 seconds.",
        "package": VIDEO_PACKAGE,
    },
    "reels": {
        "name": "Instagram Reels Editing",
        "blurb": "Scroll-stopping Reels — fast cuts, clean captions, "
                 "ready for Reels / TikTok / Shorts.",
        "package": VIDEO_PACKAGE,
    },
    "tiktok": {
        "name": "TikTok Editing",
        "blurb": "TikTok-native edits — trend-aware pacing, captions, "
                 "and a strong opening hook.",
        "package": VIDEO_PACKAGE,
    },
    "website": {
        "name": "Website (Shopify / WordPress)",
        "blurb": "Store or business website — Shopify or WordPress, "
                 "clean design, mobile-friendly.",
        "package": WEBSITE_PACKAGE,
    },
}

# Payment is MANUAL — there is no Telegram Payments provider, no Stars
# checkout and no card on file. The bot only explains how payment works.
# Araf's Binance UID (484282655) is shown for crypto payments — a UID is
# a public account identifier, safe to share. Payoneer details are still
# shared by Araf personally after replying; no wallet address, Payoneer
# ID, email or payment link is ever shown.
PAYMENT_TEXT = (
    "💳 *How to pay — Araf Video Edits*\n\n"
    "• 50% upfront, rest on delivery\n"
    "• Crypto (USDT / USDC) — Binance Pay, send to Binance UID "
    "`484282655`\n"
    "• Payoneer — Araf shares the details personally after replying\n"
    "• You get a watermarked preview before the final payment\n\n"
    "✅ *After you pay, tell Araf right here in this bot:*\n"
    "1. Send your payment screenshot here\n"
    "2. Send the transaction ID with it\n"
    "3. Araf checks his own Binance / Payoneer account\n"
    "4. Work starts only after Araf confirms the payment\n\n"
    "Place an order first with /order — Araf confirms the price "
    "when he replies."
)

PRICING_TEXT = (
    "💰 *Pricing — Araf Video Edits*\n\n"
    "🎬 *YouTube Shorts / Instagram Reels / TikTok Editing*\n"
    f"{VIDEO_PACKAGE}\n\n"
    "🌐 *Website (Shopify / WordPress)*\n"
    f"{WEBSITE_PACKAGE}\n\n"
    "Araf confirms the exact price for your project when he replies."
)

PRICE_LINE = "From $15  •  48-hour delivery  •  1 free revision"

# Admin (Araf) notifications. ADMIN_CHAT_ID is Araf's own Telegram chat id:
# confirmed orders and plain client messages are forwarded there so he can
# reply personally. Optional — if it is unset, the bot logs a warning at
# startup and keeps working normally for clients (orders are only logged).
def admin_chat_id() -> str | None:
    value = os.environ.get("ADMIN_CHAT_ID", "").strip()
    return value or None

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
# Health endpoint (keeps the free Render Web Service awake)
# ---------------------------------------------------------------------------
# Render's free Web Service sleeps after 15 min with no inbound traffic,
# and a polling bot gets no traffic on its own — so this tiny HTTP server
# answers GET /health (and GET /) on $PORT. A free UptimeRobot monitor
# pings /health every 5 minutes, which counts as traffic and keeps the
# service awake 24/7. No new dependencies: stdlib http.server only.
# Runs in a daemon thread next to the polling bot.

class _HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 - stdlib name
        if self.path in ("/health", "/"):
            body = b"ok"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, *args) -> None:  # keep Render logs clean
        pass


def start_health_server() -> None:
    """Bind $PORT (Render) or 8080 locally; no-op if the port is busy."""
    port = int(os.environ.get("PORT", "8080"))
    try:
        server = ThreadingHTTPServer(("0.0.0.0", port), _HealthHandler)
    except OSError as exc:
        logger.warning("Health server could not bind port %s: %s", port, exc)
        return
    thread = threading.Thread(
        target=server.serve_forever, name="health-server", daemon=True
    )
    thread.start()
    logger.info("Health endpoint listening on port %s (/health)", port)


# ---------------------------------------------------------------------------
# Keyboards
# ---------------------------------------------------------------------------

def service_menu_keyboard() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(s["name"], callback_data=f"service:{key}")]
        for key, s in SERVICES.items()
    ]
    rows.append([InlineKeyboardButton("📂 See portfolio", callback_data="portfolio")])
    rows.append(
        [
            InlineKeyboardButton("💰 Pricing", callback_data="pricing"),
            InlineKeyboardButton("💳 How to pay", callback_data="pay"),
        ]
    )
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
# Admin forwarding
# ---------------------------------------------------------------------------

def _client_label(user) -> str:
    """'Name (@username, id 123)' — enough for Araf to reach the client."""
    if user is None:
        return "unknown client"
    name = user.full_name or user.first_name or "unknown"
    handle = f"@{user.username}" if user.username else "no @username"
    return f"{name} ({handle}, id {user.id})"


async def forward_to_admin(
    context: ContextTypes.DEFAULT_TYPE,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> bool:
    """Send a message to ADMIN_CHAT_ID. Never raises — returns False when
    forwarding is disabled or fails, so the client's flow is never broken."""
    chat_id = admin_chat_id()
    if not chat_id:
        return False
    try:
        await context.bot.send_message(
            chat_id=chat_id, text=text, reply_markup=reply_markup
        )
        return True
    except Exception as exc:  # noqa: BLE001 - forwarding must never break the bot
        logger.warning("Could not forward message to admin: %s", exc)
        return False


async def confirm_payment(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Admin-only: Araf confirms a client's payment and the bot tells that
    client work has started. Trigger: /confirm, or a plain message starting
    with 'payment confirmed' / 'payment confirm', optionally followed by the
    client's @username to pick a specific order — otherwise the latest order.
    This is the missing half of the /pay guide ('work starts only after
    Araf confirms the payment'): before this, Araf's own 'payment confirmed'
    hit the admin early-return in handle_plain_message and was silently
    ignored, and orders stored no chat_id to reply to anyway."""
    user = update.effective_user
    if user is None or str(user.id) != (admin_chat_id() or ""):
        return
    text = (update.message.text or "").strip()
    lowered = text.lower()
    rest = text
    for prefix in ("/confirm", "payment confirmed", "payment confirm"):
        if lowered.startswith(prefix):
            rest = text[len(prefix):].strip()
            break
    target = rest.lstrip("@").strip()
    order = None
    if target:
        for candidate in reversed(ORDERS):
            if target.lower() in str(candidate.get("telegram_user", "")).lower():
                order = candidate
                break
    elif ORDERS:
        order = ORDERS[-1]
    if order is None or not order.get("chat_id"):
        await update.message.reply_text(
            "No order found to confirm. "
            + (
                f"No client matches '@{target}'."
                if target
                else "No orders placed yet."
            )
        )
        return
    try:
        await context.bot.send_message(
            chat_id=order["chat_id"],
            text=(
                "✅ *Payment confirmed!*\n\n"
                "Araf has received your payment — work on your order has started.\n\n"
                "You will get a watermarked preview before the final payment."
            ),
            parse_mode="Markdown",
        )
    except Exception as exc:  # noqa: BLE001 - report the failure to Araf
        logger.warning("Could not send payment confirmation: %s", exc)
        await update.message.reply_text(
            f"Could not reach {order.get('telegram_user')}: {exc}"
        )
        return
    await update.message.reply_text(
        f"✅ Payment confirmation sent to {order.get('telegram_user')} — work started."
    )


async def confirm_payment_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Araf taps '✅ Confirm payment' on a forwarded order message: the bot
    tells that client payment is confirmed and work has started, then marks
    the admin's message confirmed and removes the button. Admin-only — the
    button carries the client's chat_id (callback_data 'confirm_payment:<id>')
    so no typing is needed at all. Anyone else tapping gets a refusal."""
    query = update.callback_query
    await query.answer()
    user = update.effective_user
    if user is None or str(user.id) != (admin_chat_id() or ""):
        await query.answer("Only Araf can confirm payments.", show_alert=True)
        return
    try:
        client_chat_id = int(query.data.split(":", 1)[1])
    except (ValueError, IndexError):
        await query.answer("Bad confirm button.", show_alert=True)
        return
    label = None
    for candidate in ORDERS:
        if candidate.get("chat_id") == client_chat_id:
            label = str(candidate.get("telegram_user", client_chat_id))
            break
    try:
        await context.bot.send_message(
            chat_id=client_chat_id,
            text=(
                "✅ *Payment confirmed!*\n\n"
                "Araf has received your payment — work on your order has started.\n\n"
                "You will get a watermarked preview before the final payment."
            ),
            parse_mode="Markdown",
        )
    except Exception as exc:  # noqa: BLE001 - report the failure to Araf
        logger.warning("Could not send payment confirmation: %s", exc)
        await query.answer(f"Could not reach the client: {exc}", show_alert=True)
        return
    # Mark the admin's order message confirmed and remove the button.
    try:
        await query.edit_message_text(
            (query.message.text or "")
            + "\n\n✅ Payment confirmed — client notified.",
            reply_markup=None,
        )
    except Exception:  # noqa: BLE001 - the client was already notified
        pass
    await query.answer("Payment confirmed — client notified.")


async def handle_plain_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Plain text outside the order flow: forward it to Araf and reassure
    the client. Registered after the ConversationHandler, so messages that
    belong to an in-progress order never reach this handler."""
    user = update.effective_user
    admin_id = admin_chat_id()
    if admin_id and user is not None and str(user.id) == admin_id:
        # Araf messaging his own bot — his 'payment confirmed' relays to the
        # client (see confirm_payment); anything else gets a short hint
        # instead of silence.
        lowered = (update.message.text or "").strip().lower()
        if lowered.startswith(("payment confirmed", "payment confirm")):
            await confirm_payment(update, context)
            return
        await update.message.reply_text(
            "You are the admin. To confirm a client's payment, send "
            "'payment confirmed' (latest order) or "
            "'payment confirmed @username'."
        )
        return
    text = update.message.text or ""
    if admin_id:
        await forward_to_admin(
            context,
            "💬 *Message for Araf — Araf Video Edits*\n\n"
            f"From: {_client_label(user)}\n\n"
            f"{text}",
        )
    await update.message.reply_text(
        "Thanks for your message! Araf will reply personally within 24 hours. "
        "If you'd like to place an order, send /start to see the services."
    )


async def handle_photo_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """A photo outside the order flow — normally a payment screenshot:
    forward it to Araf with the client label and caption, and confirm
    receipt to the client. Without this handler a client's screenshot
    would be silently ignored, so the /pay guide telling clients to
    send a screenshot here depends on it."""
    user = update.effective_user
    admin_id = admin_chat_id()
    if admin_id and user is not None and str(user.id) == admin_id:
        # Araf messaging his own bot — nothing to forward, no auto-reply.
        return
    photo = update.message.photo[-1] if update.message.photo else None
    caption = update.message.caption or ""
    if admin_id and photo:
        try:
            await context.bot.send_photo(
                chat_id=admin_id,
                photo=photo.file_id,
                caption=(
                    "📸 *Payment screenshot for Araf — Araf Video Edits*\n\n"
                    f"From: {_client_label(user)}\n\n"
                    f"{caption}"
                ),
                parse_mode="Markdown",
            )
        except Exception as exc:  # noqa: BLE001 - forwarding must never break the bot
            logger.warning("Could not forward photo to admin: %s", exc)
    await update.message.reply_text(
        "Screenshot received! Araf will check his payment account and reply "
        "within 24 hours. Work starts after he confirms the payment."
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
        "/pricing — see prices and packages\n"
        "/pay — how to pay (manual, via Araf)\n"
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


async def pricing_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show prices and packages — /pricing command or menu button."""
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(
            PRICING_TEXT, reply_markup=service_menu_keyboard(), parse_mode="Markdown"
        )
    else:
        await update.message.reply_text(PRICING_TEXT, parse_mode="Markdown")


async def pay_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Explain how payment works — manual only, no checkout in the bot."""
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(
            PAYMENT_TEXT, reply_markup=service_menu_keyboard(), parse_mode="Markdown"
        )
    else:
        await update.message.reply_text(PAYMENT_TEXT, parse_mode="Markdown")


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
        f"🎬 *{service['name']}*\n\n{service['blurb']}\n\n"
        f"📦 *Package:* {service['package']}\n\n{PRICE_LINE}",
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
        "💳 *Payment:* 50% upfront, rest on delivery — via Payoneer "
        "or crypto (USDT / USDC). Araf shares the exact payment "
        "details personally after replying. You get a watermarked "
        "preview before the final payment."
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
        # chat_id is what lets Araf's later "payment confirmed" reach THIS
        # client — without it the bot knows who ordered but not where to reply.
        "chat_id": update.effective_chat.id,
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
    # Forward the full order to Araf's own Telegram chat, with a
    # one-tap '✅ Confirm payment' button — tapping it counts as the
    # payment confirmation (no typing needed). A forwarding failure must
    # never break the client's thank-you flow (forward_to_admin swallows
    # errors), and a missing ADMIN_CHAT_ID just skips this.
    await forward_to_admin(
        context,
        "🛎️ *New order — Araf Video Edits*\n\n"
        f"Service: *{order['service']}*\n"
        f"Video / brief: {order['details']}\n"
        f"Deadline: {order['deadline']}\n"
        f"Contact: {order['contact']}\n\n"
        f"Client: {_client_label(update.effective_user)}",
        reply_markup=InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        "✅ Confirm payment",
                        callback_data=f"confirm_payment:{order['chat_id']}",
                    )
                ]
            ]
        ),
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
    app.add_handler(CommandHandler("pricing", pricing_command))
    app.add_handler(CommandHandler("pay", pay_command))
    app.add_handler(CommandHandler("confirm", confirm_payment))
    app.add_handler(CommandHandler("cancel", cancel_command))
    app.add_handler(order_conv)
    # Plain text outside the order flow — checked after the
    # ConversationHandler, so in-conversation messages never reach it.
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_plain_message))
    # Photos outside the order flow — payment screenshots. The /pay guide
    # tells clients to send their screenshot + transaction ID here.
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo_message))
    app.add_handler(CallbackQueryHandler(show_service, pattern=r"^service:"))
    app.add_handler(CallbackQueryHandler(confirm_payment_button, pattern=r"^confirm_payment:"))
    app.add_handler(CallbackQueryHandler(portfolio_command, pattern=r"^portfolio$"))
    app.add_handler(CallbackQueryHandler(pricing_command, pattern=r"^pricing$"))
    app.add_handler(CallbackQueryHandler(pay_command, pattern=r"^pay$"))
    app.add_handler(CallbackQueryHandler(show_menu, pattern=r"^menu$"))

    return app


def main() -> None:
    if not admin_chat_id():
        logger.warning(
            "ADMIN_CHAT_ID is not set — orders and client messages will NOT "
            "be forwarded to Araf (they are only logged). Set ADMIN_CHAT_ID "
            "to Araf's Telegram chat id to enable forwarding."
        )
    start_health_server()
    app = build_application()
    logger.info("Araf Video Edits bot starting (polling)…")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
