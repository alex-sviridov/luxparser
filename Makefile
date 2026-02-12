.PHONY: run parse notify build docker-run docker-parse docker-notify

IMAGE   ?= inllbot
VOLUME  ?= inllbot-data

# --- Local ---

run:
	venv/bin/python -m bot.runbot

parse-inll:
	venv/bin/python -m bot.parser_inll

parse-ve:
	venv/bin/python -m bot.parser_vensemble

notify:
	venv/bin/python -m bot.notifybot

# --- Docker ---

build:
	docker build -t $(IMAGE) .

docker-run:
	docker run -d --name inllbot --env-file .env -v $(VOLUME):/app/data $(IMAGE)

docker-parse:
	docker run --rm --env-file .env -v $(VOLUME):/app/data $(IMAGE) python bot.parser_inll.py

docker-notify:
	docker run --rm --env-file .env -v $(VOLUME):/app/data $(IMAGE) python -m bot.notifybot
