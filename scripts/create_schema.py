from sqlalchemy import text

from app.db import Base, engine
from app.models import History, Thesis


def main():
    Base.metadata.create_all(engine, tables=[Thesis.__table__, History.__table__])
    if engine.dialect.name == 'postgresql':
        with engine.begin() as db:
            db.execute(text('''CREATE OR REPLACE FUNCTION prevent_history_changes()
                RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
                RAISE EXCEPTION 'History is append-only'; END; $$'''))
            db.execute(text('DROP TRIGGER IF EXISTS history_append_only ON thesis_history'))
            db.execute(text('''CREATE TRIGGER history_append_only BEFORE UPDATE OR DELETE
                ON thesis_history FOR EACH ROW EXECUTE FUNCTION prevent_history_changes()'''))
    print('Database schema is ready')


if __name__ == '__main__':
    main()
