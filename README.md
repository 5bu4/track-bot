# Track Bot

A private Telegram bot that tracks my job applications. I write what happened in plain Arabic (for example "applied for a BA role at a bank" or "got a reply, they want an interview"), the bot understands it, shows me what it understood, and saves it only after I confirm.

Built to solve a real problem: keeping track of dozens of applications and seeing where each one stands, and which sectors and job types actually respond.

![Demo report](docs/demo_report.png)

> The report above uses generated demo data (150 fake applications), not my real applications.

## Why this project

I approached it like a small analysis project: define the problem, scope it, write requirements, define the metrics, then build. The most useful lesson came from a metric definition, not from code (see [Metric definitions](#metric-definitions)).

## Features

- **Natural language input:** a Gemini model extracts the company, job title, status, sector and job category from a free-text message.
- **Confirm before saving:** free-text messages come back with inline buttons (save, update an existing application, cancel). Nothing from a free-text message is written until I confirm. Slash commands act immediately.
- **Status tracking with history:** applied, test, interview, offer, rejected, no response. Every status change is recorded.
- **Visual report (`/report`):** a summary image with a funnel and breakdowns by sector and job category, generated with matplotlib.
- **Owner-only:** every command and button is restricted to my Telegram user ID.
- **Local storage:** applications are stored in a local SQLite file.

## Commands

| Command | What it does |
|---|---|
| `/start` | Intro and help |
| `/add company \| title \| status` | Add an application manually |
| `/list` | List all applications |
| `/status n \| status` | Change the status of application n |
| `/sector n \| sector` | Change the sector |
| `/category n \| category` | Change the job category |
| `/delete n` | Delete application n |
| `/report` | Summary image with charts |

Numbers shown by `/list` are sequential and shift after a deletion, so run `/list` before editing or deleting. The bot replies with the company name so you can confirm it touched the right row.

Allowed values (Arabic keywords):

- **Status:** قدمت (applied), اختبار (test), مقابلة (interview), عرض (offer), رفض (rejected), ما ردوا (no response)
- **Sector:** بنوك, استشارات, تقنية, حكومي, شبه حكومي, قطاع خاص
- **Category:** SE, BA, QA, Application Support, Programmer, ERP, Data/BI, PM, أخرى

## Requirements and design decisions

**Problem:** my applications were scattered, and I could not tell which sectors or role types respond to me.

**Scope:** one user (me), personal use only. No accounts, no multi-user database.

**User stories**

- As a job seeker, I want to log an application by typing a sentence, so logging takes seconds.
- As a job seeker, I want to confirm what the bot understood before saving, so a misread never pollutes my data.
- As a job seeker, I want to update an application when an employer replies, so the report reflects reality.
- As a job seeker, I want a summary by sector and job family, so I can see where to focus.

**Decisions and trade-offs**

| Decision | Why | Cost |
|---|---|---|
| Personal use only | Removes authentication and multi-user concerns | Not usable by others as is |
| Confirm before saving free text | A misparsed message never reaches the data | One extra tap |
| Status history instead of current status only | Accurate funnel | One extra table |
| Fixed lists for status, sector and category | Consistent, comparable reports | Less flexible |
| LLM output validated against the fixed lists | Unknown values fall back instead of polluting data | A wrong guess can still be a valid-looking value |
| Sequential numbering in `/list` | Easier to read | Numbers shift after deletion |
| Gemini free tier | No cost | Message text is sent to Google |

## Metric definitions

- **Responded:** the application has ever reached test, interview, offer or rejected.
- **Interview or beyond:** the application has ever reached interview or offer.
- **Offer:** the application has ever reached offer.

**Why "ever reached":** my first version used each application's *current* status. An application that went applied → interview → rejected showed up as just "rejected", so the interview count was too low. The fix was a requirement change: store the status history and count every stage an application has reached.

The report shows counts next to percentages and warns when the sample is small, because small samples mislead.

## Data model

```mermaid
erDiagram
    applications ||--o{ status_history : has
    applications {
        int id PK
        text company
        text title
        text status
        text created_at
        text sector
        text job_category
    }
    status_history {
        int id PK
        int app_id FK
        text status
        text changed_at
    }
```

## How a message flows

```mermaid
flowchart LR
    A["Arabic message"] --> B["Gemini extracts fields"]
    B --> C{"Same company already saved?"}
    C -->|yes| D["Offer update, add new, or cancel"]
    C -->|no| E["Show what was understood"]
    D --> F["Owner confirms with a button"]
    E --> F
    F --> G[("SQLite")]
    G --> H["Report image"]
```

## Tech stack

Python, python-telegram-bot, SQLite, Google Gemini API, matplotlib. Tested on Python 3.13.

## Project structure

```
bot.py            Telegram handlers, commands, confirmation buttons
db.py             SQLite layer (applications and status history)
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
- **The text of free-form messages is sent to the Google Gemini API for parsing.** Do not put anything sensitive in messages you would not want processed by Google. The public demo uses fake data only.

## Known limitations

- The LLM can misclassify a company's sector or a job title. I correct it with `/sector` and `/category`.
- **Parsing accuracy has not been measured yet.** A test on 50+ messages is planned (see roadmap).
- Company matching when updating a status uses text containment, so a very short company name can match several applications. The bot asks which one I mean before changing anything.
- It runs only while my laptop is on and connected.
- Reports on small samples are directional, not statistical.

## Roadmap

- [ ] Measure parsing accuracy on 50+ messages and publish the results, including failures
- [ ] Hosting so the bot runs without my laptop
- [ ] Reminders to follow up after a set number of days
- [ ] Export to CSV

## How it was built

Built with AI assistance (Claude). The requirements, design decisions and testing are mine.
