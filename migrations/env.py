from alembic import context
from sqlalchemy import create_engine

# libpq reads PGHOST, PGDATABASE, PGUSER and PGPASSWORD.
with create_engine("postgresql+psycopg://").connect() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
