# Araf Video Edits — Telegram Order Bot (demo)

Demo order-taking bot for Araf Kabir Fahad's video-editing service.

- Bot: **Araf Video Edits** — [@ArafVideoEditsBot](https://t.me/ArafVideoEditsBot)
- Created via @BotFather on 3 Dec 2026.
- Stack: Python 3.12, `python-telegram-bot` 21.11.1 (async), long polling.

## What the bot does

1. `/start` — welcome message from Araf's service + inline service menu:
   YouTube Shorts Editing, Instagram Reels Editing, TikTok Editing,
   Website (Shopify / WordPress). Each service shows: **from $15,
   48-hour delivery, 1 free revision**. The menu also has
   **💰 Pricing** and **💳 How to pay** buttons.
2. Tap a service → details (including the package line, e.g. from $15
   for 1 video up to 60 seconds) → **Place an order** → order flow:
   video link or description → deadline → contact (type it, or use your
   Telegram profile) → order summary → Confirm / Cancel. The summary
   shows the payment terms: 50% upfront, rest on delivery.
3. On confirm: the bot logs the order to stdout, keeps it in memory only
   (no database — demo), forwards it to Araf's Telegram, and tells the
   client Araf will reply within 24 hours.
4. `/portfolio` — Araf's portfolio Drive link + short intro.
5. `/pricing` — prices and packages: video editing from $15 (1 video up
   to 60 seconds, captions + hook in the first 3 seconds, fast
   retention-focused cuts, clean audio, 48-hour delivery, 1 free
   revision); website from $80 (modern business website / landing page).
6. `/pay` — how to pay (manual only): 50% upfront, rest on delivery,
   via Payoneer (Araf shares the details personally after replying)
   or crypto (USDT / USDC) via Binance Pay to Araf's Binance UID
   `484282655` (shown in the bot — a UID is a public account
   identifier). Watermarked preview before the final payment. No
   payment link, wallet address or checkout in the bot — there is no
   Telegram Payments provider wired. After paying, the client is told
   (one line per step, in the bot) to send the payment screenshot +
   transaction ID right here in the bot; the bot forwards the photo to
   Araf's Telegram, and work starts only after Araf confirms the
   payment in his own Binance / Payoneer account.
7. `/order` — start an order directly. `/help` — list commands.
   `/cancel` — cancel an order in progress.
8. `/confirm` — admin only (Araf). After a client pays, Araf sends
   `payment confirmed` (or `/confirm`) in the bot and the bot tells the
   latest ordering client "Payment confirmed — work has started"; add the
   client's @username (`payment confirmed @username`) to confirm a
   specific order. Faster: every forwarded order arrives at Araf with a
   one-tap **✅ Confirm payment** button under it — tapping it sends the
   same confirmation to that client and marks the order confirmed.
   Orders are kept in memory only, so a confirm works for orders placed
   since the last deploy/restart.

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

## Admin notifications (orders + client messages)

Set one more environment variable — in Render's Environment tab, next
to `TELEGRAM_BOT_TOKEN`:

- Key: `ADMIN_CHAT_ID`
- Value: Araf's own Telegram chat id (a number). Find it by sending any
  message to [@userinfobot](https://t.me/userinfobot) — it replies with
  "Your id".

What gets forwarded to Araf's own Telegram chat:

- **Confirmed orders** — service, video link / brief, deadline, contact,
  plus the client's name, @username (if any) and numeric user id, so
  Araf can reach them.
- **Plain client messages** — any text a client sends outside the order
  flow (not a command). The client gets a short reply that Araf will
  answer personally within 24 hours.

`ADMIN_CHAT_ID` is optional: if it is not set, the bot logs a warning
at startup and keeps working normally for clients — orders are only
logged to stdout and plain messages still get the 24-hour reply.
Nothing breaks, and a forwarding failure never breaks the client's
thank-you flow either.

## Deploy on Render (free tier)

> Render has **no free plan for Background Workers** (cheapest is
> $7/month) — so this bot runs as a **free Web Service** instead.
> The bot serves a tiny health endpoint (`GET /health` on `$PORT`,
> stdlib only, no new dependencies), and a free UptimeRobot monitor
> pings it every 5 minutes to stop the service sleeping.

1. Push this folder to a GitHub repo (public or private).
2. In Render: **New → Web Service** → connect the repo.
3. Runtime: Python. Instance Type: **Free**. Build command:
   `pip install -r requirements.txt`
   Start command: `python main.py`
4. Under **Environment**, add a variable:
   - Key: `TELEGRAM_BOT_TOKEN`
   - Value: the token from @BotFather (paste it only in Render's
     dashboard — never in the repo).
5. Create the web service. Note its URL, e.g.
   `https://araf-video-edits-bot.onrender.com`.
6. **Keep it awake (free):** create a free account at
   [uptimerobot.com](https://uptimerobot.com), add an HTTP(s) monitor
   for `https://<your-service>.onrender.com/health`, interval
   **5 minutes**. The ping counts as traffic, so the service never
   sleeps and the bot stays up 24/7.
7. Send `/start` to [@ArafVideoEditsBot](https://t.me/ArafVideoEditsBot)
   to verify it replies.

Notes on the free tier:

- A free Web Service sleeps after 15 minutes with no inbound traffic;
  the UptimeRobot ping every 5 minutes prevents that. If a ping is
  ever missed for 15+ minutes, the service sleeps and the next message
  wakes it in ~30–60 seconds.
- Free tier gives 750 instance hours/month — one service running 24/7
  fits inside it. No credit card needed.
- Keep the token only in Render's Environment tab. Rotate it via
  @BotFather (`/revoke`) if it ever leaks.

## What is NOT done yet

- ✅ GitHub repo exists: https://github.com/Araf47/araf-video-edits-bot
- ✅ Render account created + email verified (Araf47).
- ✅ Web Service DEPLOYED + LIVE 3 Dec 23:04 (free tier,
      https://araf-video-edits-bot.onrender.com); `TELEGRAM_BOT_TOKEN`
      + `ADMIN_CHAT_ID` set as env vars; /health returns "ok".
- ✅ UptimeRobot monitor set up 3 Dec 23:11 (free, 5-min interval,
      status Up — bot stays awake 24/7).
- ❌ No database — orders live in memory and are lost on restart
      (fine for a demo; add SQLite/Postgres before taking real orders).
- ❌ No payment processing — the bot only *explains* payment
      (50% upfront, rest on delivery, Payoneer or USDT/USDC,
      watermarked preview; Araf shares the exact details himself).
      No Telegram Payments provider, Stars checkout or payment link
      is wired — payment stays manual by design (no card on file).
- ✅ Admin notification — confirmed orders and plain client messages
      are forwarded to Araf's Telegram chat via `ADMIN_CHAT_ID`
      (see "Admin notifications" above). If it is unset, the bot just
      logs orders and keeps working normally.
