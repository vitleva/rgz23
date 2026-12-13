# Учёт ВКР

[![CI/CD](https://github.com/vitleva/rgz23/actions/workflows/pipeline.yml/badge.svg?branch=main)](https://github.com/vitleva/rgz23/actions/workflows/pipeline.yml)

ФБИ-31, Витлева А.А., Гундарева А.А.

## Запуск

```bash
git clone https://github.com/vitleva/rgz23.git
cd rgz23
cp .env.example .env
```

```bash
docker compose up -d --build
docker compose ps -a
curl -i http://localhost:8000/health
```

`db` и `app` должны быть в состоянии `healthy`, `migrate` — завершиться с кодом 0

## Тесты

```bash
docker compose run --rm -v "$PWD/tests:/srv/tests" -v "$PWD/pyproject.toml:/srv/pyproject.toml" app pytest -v -p no:cacheprovider
python3 -m scripts.smoke
```

Остановка контейнеров:

```bash
docker compose down
```

## Структура

- `app/` — приложение и модель состояний;
- `scripts/` — создание схемы БД и smoke-тест;
- `tests/` — тесты pytest;
- `docs/` — BPMN, UML и таблица переходов;
- `.github/workflows/pipeline.yml` — CI/CD.

