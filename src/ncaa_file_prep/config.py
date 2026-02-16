"""Configuration management for ncaa_file_prep."""

import os
from pathlib import Path
from typing import Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    """Application configuration from environment variables."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # Allow extra vars from ncaa_data_pipeline
    )
    
    # PostgreSQL Connection (shared with ncaa_data_pipeline)
    postgres_host: str = Field(default="localhost", alias="POSTGRES_HOST")
    postgres_port: int = Field(default=5432, alias="POSTGRES_PORT")
    postgres_db: str = Field(default="cbb_data", alias="POSTGRES_DB")
    postgres_user: str = Field(default="ncaa", alias="POSTGRES_USER")
    postgres_password: str = Field(default="", alias="POSTGRES_PASSWORD")
    
    # Data Paths
    data_dir: Path = Field(default=Path("./data"), alias="DATA_DIR")
    
    # Output Configuration
    default_compression: str = Field(default="zstd", alias="DEFAULT_COMPRESSION")
    default_parquet_engine: str = Field(default="pyarrow", alias="DEFAULT_PARQUET_ENGINE")
    
    @property
    def database_url(self) -> str:
        """Build PostgreSQL connection URL."""
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )
    
    @property
    def raw_data_dir(self) -> Path:
        """Path to raw data directory."""
        path = self.data_dir / "raw"
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    @property
    def processed_data_dir(self) -> Path:
        """Path to processed data directory."""
        path = self.data_dir / "processed"
        path.mkdir(parents=True, exist_ok=True)
        return path


# Global config instance
_config: Optional[Config] = None


def get_config() -> Config:
    """Get or create global config instance."""
    global _config
    if _config is None:
        _config = Config()
    return _config


def reset_config() -> None:
    """Reset global config (useful for testing)."""
    global _config
    _config = None
