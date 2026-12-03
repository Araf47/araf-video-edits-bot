# Araf Video Edits — Telegram Order Bot (demo)

Demo order-taking bot for Araf Kabir Fahad's video-editing service.

- Bot: **Araf Video Edits** — [@ArafVideoEditsBot](https://t.me/ArafVideoEditsBot)
- Created via @BotFather on 3 Dec 2026.
- Stack: Python 3.12, `python-telegram-bot` 21.11.1 (async), long polling.

## What the bot does

1. `/start` — welcome message from Araf's service + inline service menu:
   YouTube Shorts Editing, Instagram Reels Editing, TikTok Editing,
   Website (Shopify / WordPress). Each service shows: **from $15,
   48-hour delivery, 1 free revision**.
2. Tap a service → details → **Place an order** → order flow:
   video link or description → deadline → contact (type it, or use your
   Telegram profile) → order summary → Confirm / Cancel.
3. On confirm: the bot logs the order to stdout, keeps it in memory only
   (no database — demo), and tells the client Araf will reply within
   24 hours.
4. `/portfolio` — Araf's portfolio Drive link + short intro.
5. `/order` — start an order directly. `/help` — list commands.
   `/cancel` — cancel an order in progress.

## Run locally

```bash
cd telegram-bot-demo
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Get the token from the @BotFather chat (the message that says
"Use this token to access the HTTP API"). **Never paste the token into
any file, chat log, or screenshot.** Pass it only as an environment
variable:

```bash
TELEGRAM_BOT_TOKEN=<paste the token here> python main.py
```

The bot starts polling. Send `/start` to [@ArafVideoEditsBot](https://t.me/ArafVideoEditsBot) to test it. Stop with Ctrl+C.

> No token is stored anywhere in this folder. `main.py` reads
> `TELEGRAM_BOT_TOKEN` from the environment and exits with an error
> if it is missing.

## Deploy on Render (free tier) — for later

1. Push this folder to a GitHub repo (public or private).
2. In Render: **New → Background Worker** → connect the repo.
3. Runtime: Python. Build command:
   `pip install -r requirements.txt`
   Start command: `python main.py`
4. Under **Environment**, add a variable:
   - Key: `TELEGRAM_BOT_TOKEN`
   - Value: the token from @BotFather (paste it only in Render's
     dashboard — never in the repo).
5. Create the worker. Render keeps it running 24/7; logs in the Render
   dashboard show each completed order (`NEW ORDER: ...`).

Notes on the free tier:

- A Background Worker is the right type (a Web Service would sleep and
  has no HTTP server here — this bot only polls Telegram).
- Free-tier workers can restart/sleep on Render's free plan limits;
  polling reconnects automatically.
- If the worker ever stops, restart it from the Render dashboard.
- Keep the token only in Render's Environment tab. Rotate it via
  @BotFather (`/revoke`) if it ever leaks.

## What is NOT done yet

- ❌ No hosting set up (no Render worker, no GitHub repo yet).
- ❌ No real token configured anywhere — the bot cannot reply until
      `TELEGRAM_BOT_TOKEN` is set.
- ❌ No database — orders live in memory and are lost on restart
      (fine for a demo; add SQLite/Postgres before taking real orders).
- ❌ No payment handling — the bot only collects the order; Araf
      confirms price/payment (escrow / Payoneer / USDT-USDC) himself.
- ❌ No admin notification — completed orders only appear in the logs.
      (Next step: forward each order to Araf's own Telegram chat.)
