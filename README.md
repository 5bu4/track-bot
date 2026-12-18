# Track Bot

A private Telegram bot that tracks my job applications. I write what happened in plain Arabic (for example "applied for a BA role at a bank" or "got a reply, they want an interview"), the bot understands it, shows me what it understood, and saves it only after I confirm.

> Built to solve a real problem: keeping track of dozens of applications and seeing where each one stands.

![Demo report](docs/demo_report.png)

*The report above uses generated demo data (150 fake applications), not my real applications.*

## Features

- **Natural language input**: a Gemini model extracts the company, job title, status, sector and job category from a free-text message.
- **Confirm before saving**: every parsed message comes back with inline buttons (save, update an existing application, cancel). Nothing is written without my approval.
- **Status tracking**: applied, test, interview, offer, rejected, no response.
- **Visual report** (`/report`): a summary image with charts, generated with matplotlib.
- **Owner-only**: every command and button is restricted to my Telegram user ID.
- **Local storage**: everything is saved in a local SQLite file.

## Commands

| Command | What it does |
| --- | --- |
| `/start` | Intro and help |
| `/add company \| title \| status` | Add an application manually |
| `/list` | List all applications |
| `/status n \| status` | Change the status of application n |
| `/sector n \| sector` | Change the sector |
| `/category n \| category` | Change the job category |
| `/delete n` | Delete application n |
| `/report` | Summary image with charts |

Numbers change after a deletion, so run `/list` before editing or deleting.

## Tech stack

Python, python-telegram-bot, SQLite, Google Gemini API, matplotlib.

## Project structure

```
bot.py            Telegram handlers, commands, confirmation buttons
db.py             SQLite layer
llm.py            Gemini message parsing and classification
report.py         Report image generation
seed_demo.py      Generates a separate demo database and demo report
docs/             Screenshots
.env.example      Required environment variables (no real values)
```

## Setup

1. Create a bot with [@BotFather](https://t.me/BotFather) and copy the token.
2. Get your Telegram user ID (for example from @userinfobot).
3. Get a Gemini API key from Google AI Studio.

```bash
git clone https://github.com/5bu4/track-bot.git
cd track-bot
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS / Linux
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill it in:

```
BOT_TOKEN=your_telegram_bot_token
OWNER_ID=your_telegram_user_id
GEMINI_API_KEY=your_gemini_api_key
```

Run it:

```bash
python bot.py
```

Then open the bot in Telegram and send `/start`.

## Demo data

To see the report without real data:

```bash
python seed_demo.py
```

This writes to a separate `demo.db` and generates `demo_report.png`. It never touches the real database.

## Privacy and security

- `.env` and `*.db` are git-ignored, so the token, the API key and my real applications are never committed.
- Only the owner's Telegram ID can use the bot.
- Known limitation: company matching when updating a status is based on text containment, so a very short company name can match several applications. The bot asks which one I mean before changing anything.

## Roadmap

- Hosting so the bot runs without my laptop
- Reminders to follow up after a set number of days
- Export to CSV
