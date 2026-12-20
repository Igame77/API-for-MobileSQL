"""Explicit schema initialization, never executed during web application startup."""
import asyncio
from sqlalchemy.ext.asyncio import create_async_engine
from config import Settings
from models import metadata_obj


async def initialize():
    settings = Settings.from_env()
    engine = create_async_engine(settings.database_url, hide_parameters=True)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(metadata_obj.create_all)
        print('Schema initialized; existing tables and data were not replaced.')
    finally:
        await engine.dispose()


if __name__ == '__main__':
    asyncio.run(initialize())
