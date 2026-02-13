# Course Bots

This repo contains two independent Telegram bots for course availability tracking in Luxembourg.

## Bots

### [inll/](inll/) — INL Course Bot
Scrapes [INL Luxembourg](https://myinl.inll.lu/) for language course availability (French, Luxembourgish, English).

### [vensemble/](vensemble/) — Vivre Ensemble Bot
Fetches civic education course data from the [Vivre Ensemble](https://ssl.education.lu/ve-portal/#/home) API (English, French, German).

## Setup

Each bot is fully independent. See the README in each directory for setup instructions.

```bash
cd inll        # or cd vensemble
cp .env.example .env        # fill in your bot token
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python -m bot.db             # initialize database
make parse                   # populate courses from live source
make run                     # start the bot
```

## Commands (same for both bots)

| Command | Description |
|---------|-------------|
| `/courses` | Browse all courses |
| `/available` | Browse available courses only |
| `/pinned` | Show your subscriptions |
| `/help` | Usage instructions |
| `/cancel` | Cancel current selection |
