from alembic import context

from app.config import DatabaseSettings
from app.db import Base, make_engine
from app.orders import models  # noqa: F401 - register order tables in Base.metadata

if context.is_offline_mode():
    context.configure(dialect_name="postgresql", target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = make_engine(DatabaseSettings.model_validate({}))
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, target_metadata=Base.metadata)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()
