import os

# CI использует PostgreSQL. Отдельный локальный прогон допускается на SQLite:
# DATABASE_URL=sqlite:///./local-test.db pytest -q
if not os.getenv('DATABASE_URL') and not os.getenv('POSTGRES_PASSWORD'):
    os.environ['DATABASE_URL'] = 'sqlite:///./local-test.db'
