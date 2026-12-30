from pydantic import PositiveInt, RedisDsn, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

STORE_ID = "default"


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    database_url: SecretStr

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: SecretStr) -> SecretStr:
        message = "DATABASE_URL must be a postgresql+psycopg URL with a database name"
        try:
            url = make_url(value.get_secret_value())
        except (ArgumentError, ValueError):
            raise ValueError(message) from None
        if url.drivername != "postgresql+psycopg" or not url.database:
            raise ValueError(message)
        if url.port is not None and not 1 <= url.port <= 65535:
            raise ValueError("DATABASE_URL port must be between 1 and 65535")
        return value


class Settings(DatabaseSettings):
    jwt_secret: SecretStr
    redis_url: RedisDsn
    write_limit: PositiveInt = 20
    write_window_seconds: PositiveInt = 60

    @field_validator("jwt_secret")
    @classmethod
    def validate_jwt_secret(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value().strip().encode()) < 32:
            raise ValueError("JWT_SECRET must contain at least 32 bytes")
        return value
