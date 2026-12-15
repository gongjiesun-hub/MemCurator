up:        ; docker compose up -d --build
down:      ; docker compose down
logs:      ; docker compose logs -f api worker
migrate:   ; docker compose run --rm migrate
test:      ; docker compose run --rm api pytest -q
lint:      ; docker compose run --rm api ruff check app tests
seed:      ; docker compose exec api python -m app.scripts.seed_demo
eval:      ; docker compose exec api python -m app.scripts.eval --file eval/datasets/chat_sample.jsonl
psql:      ; docker compose exec db psql -U memcurator -d memcurator
