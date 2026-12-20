"""Environment-only configuration; credentials never belong in source control."""
import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    database_url: str = field(repr=False)
    api_key: str = field(repr=False)
    docs_enabled: bool = True

    def __post_init__(self):
        if not self.database_url.startswith('mysql+aiomysql://'):
            raise ValueError('DATABASE_URL must use mysql+aiomysql://')
        if len(self.api_key) < 32 or not self.api_key.isascii():
            raise ValueError('API_KEY must contain at least 32 ASCII characters')

    @classmethod
    def from_env(cls):
        return cls(
            database_url=os.environ.get('DATABASE_URL', ''),
            api_key=os.environ.get('API_KEY', ''),
            docs_enabled=os.environ.get('DOCS_ENABLED', 'true').lower() == 'true',
        )
