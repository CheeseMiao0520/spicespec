.PHONY: up seed test down
up:
	docker compose up --build -d --wait
seed:
	docker compose run --build --rm app sh -c 'alembic upgrade head && python -m app.seed.generator'
test:
	docker compose run --build --rm app python -m pytest -q -p no:cacheprovider
down:
	docker compose down
