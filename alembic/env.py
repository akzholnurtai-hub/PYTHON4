from __future__ import with_statement
import sys
from os.path import abspath, dirname, join

# Папканың жолын қосу
sys.path.append(abspath(dirname(__file__)))

from alembic import context
from sqlalchemy import engine_from_config, pool
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import MetaData

# SQLAlchemy Base және MetaData
from advanced_querying import User, Base
from task_management_system_with_migrations import DBTask
from blog_management_system import Post


from task_management_system_with_migrations import DBTask


# Информация о подключении к БД
config = context.config
target_metadata = Base.metadata  # MetaData объектісін көрсетіңіз

# Алдымен базаға қосылымды орнату
def run_migrations_online():
    connectable = engine_from_config(
        config.get_section(config.config_ini_section),
        prefix='sqlalchemy.',
        poolclass=pool.NullPool,
    )

    # Миграцияларды орындау
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )

        with context.begin_transaction():
            context.run_migrations()

# Запуск миграций
run_migrations_online()
