.PHONY: run parse notify build docker-run docker-parse docker-notify init-db

IMAGE   ?= vensemble-bot
VOLUME  ?= vensemble-bot-data

# --- Local ---

run:
	../venv/bin/python -m bot.runbot

parse:
	../venv/bin/python -m bot.parser

notify:
	../venv/bin/python -m bot.notifybot

init-db:
	../venv/bin/python -m bot.db

# --- Docker ---

build:
	docker build -t $(IMAGE) .

docker-run:
	docker run -d --name vensemble-bot --env-file .env -v $(VOLUME):/app/data $(IMAGE)

docker-parse:
	docker run --rm --env-file .env -v $(VOLUME):/app/data $(IMAGE) python -m bot.parser

docker-notify:
	docker run --rm --env-file .env -v $(VOLUME):/app/data $(IMAGE) python -m bot.notifybot
