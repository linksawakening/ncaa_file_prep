"""NCAA File Preparation - Bridge between PostgreSQL and Parquet.

This module extracts data from the ncaa_data_pipeline PostgreSQL database
and prepares it as optimized parquet files for the efficiency_models_api.
"""

from .config import Config, get_config
from .database import DatabaseConnection
from .extractor import DataExtractor
from .storage import ParquetStore
from .transformer import KaggleFormatter, FeatureEngineer

__version__ = "0.1.0"
__all__ = [
    "Config",
    "get_config",
    "DatabaseConnection",
    "DataExtractor",
    "ParquetStore",
    "KaggleFormatter",
    "FeatureEngineer",
]
