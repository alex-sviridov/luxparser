# INL Course Bot

Telegram bot that scrapes [INL Luxembourg](https://myinl.inll.lu/) course availability, lets users browse and subscribe to courses, and sends notifications when course status changes.

## Setup

```bash
cp .env.example .env        # fill in your values
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Running

```bash
# Start bot (includes scheduled parser + notifier)
make run

# Or run subsystems separately
make parse       # one-off scrape
make notify      # one-off notification check
```

## Docker

```bash
make build                   # build image
make docker-run              # run bot in container
make docker-parse            # one-off scrape in container
make docker-notify           # one-off notification check in container
```

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `TELEGRAM_BOT_TOKEN` | Telegram bot API token | (required) |
| `DB_PATH` | Path to SQLite database | `./data/courses.db` |
| `BOT_USERNAME` | Bot username for deep links | (optional) |
