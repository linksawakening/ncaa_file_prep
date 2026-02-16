"""Parquet storage for model-ready datasets.

This module was moved from ncaa_data_pipeline to provide a clean separation:
- ncaa_data_pipeline: Downloads data to PostgreSQL
- ncaa_file_prep: Prepares parquet files from PostgreSQL
- efficiency_models_api: Reads parquet files for training
"""

import logging
from pathlib import Path
from typing import Optional, Union

import pandas as pd

from .config import get_config

logger = logging.getLogger(__name__)


class ParquetStore:
    """Parquet-based storage for model-ready datasets.
    
    Organizes files by key in a flat structure within the processed data directory.
    Uses ZSTD compression for optimal size/performance.
    
    Example:
        store = ParquetStore()
        
        # Save DataFrame
        store.save(df, "training_2024_2025")
        
        # Load DataFrame
        df = store.load("training_2024_2025")
        
        # Check if exists
        if store.exists("training_2024_2025"):
            df = store.load("training_2024_2025")
        
        # Get full path
        path = store.get_path("training_2024_2025")
    """
    
    def __init__(self, base_dir: Optional[Union[Path, str]] = None):
        """Initialize the store.
        
        Args:
            base_dir: Base directory for storing parquet files.
                     Defaults to config.processed_data_dir
        """
        if base_dir is None:
            config = get_config()
            self.base_dir = config.processed_data_dir
        else:
            self.base_dir = Path(base_dir)
        
        self.base_dir.mkdir(parents=True, exist_ok=True)
        
        config = get_config()
        self.compression = config.default_compression
        self.engine = config.default_parquet_engine
        
        logger.debug(f"ParquetStore initialized at {self.base_dir}")
    
    def _sanitize_key(self, key: str) -> str:
        """Sanitize key for filesystem safety.
        
        Replaces path separators and other problematic characters.
        """
        return key.replace("/", "_").replace("\\", "_").replace(" ", "_")
    
    def get_path(self, key: str) -> Path:
        """Get the full file path for a key.
        
        Args:
            key: Storage key
            
        Returns:
            Full path to parquet file
        """
        safe_key = self._sanitize_key(key)
        return self.base_dir / f"{safe_key}.parquet"
    
    def save(self, df: pd.DataFrame, key: str) -> Path:
        """Save a DataFrame to storage.
        
        Args:
            df: DataFrame to save
            key: Unique key for the dataset
            
        Returns:
            Path to the saved file
        """
        path = self.get_path(key)
        
        try:
            df.to_parquet(
                path, 
                index=False, 
                compression=self.compression,
                engine=self.engine
            )
            size_mb = path.stat().st_size / (1024 * 1024)
            logger.info(
                f"Saved {len(df):,} rows to {path.name} "
                f"({size_mb:.2f} MB, {self.compression} compression)"
            )
            return path
        except Exception as e:
            logger.error(f"Failed to save DataFrame to {path}: {e}")
            raise
    
    def load(self, key: str) -> Optional[pd.DataFrame]:
        """Load a DataFrame from storage.
        
        Args:
            key: Unique key for the dataset
            
        Returns:
            DataFrame if found, None otherwise
        """
        path = self.get_path(key)
        
        if not path.exists():
            logger.debug(f"Dataset not found: {key}")
            return None
        
        try:
            df = pd.read_parquet(path, engine=self.engine)
            logger.debug(f"Loaded {len(df):,} rows from {path.name}")
            return df
        except Exception as e:
            logger.error(f"Failed to load DataFrame from {path}: {e}")
            return None
    
    def exists(self, key: str) -> bool:
        """Check if a dataset exists in storage.
        
        Args:
            key: Unique key for the dataset
            
        Returns:
            True if dataset exists, False otherwise
        """
        return self.get_path(key).exists()
    
    def delete(self, key: str) -> bool:
        """Delete a dataset from storage.
        
        Args:
            key: Unique key for the dataset
            
        Returns:
            True if deleted, False if not found
        """
        path = self.get_path(key)
        
        if not path.exists():
            return False
        
        try:
            path.unlink()
            logger.info(f"Deleted {path.name}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete {path}: {e}")
            return False
    
    def list_keys(self) -> list[str]:
        """List all keys in storage.
        
        Returns:
            Sorted list of storage keys
        """
        keys = []
        for path in self.base_dir.glob("*.parquet"):
            keys.append(path.stem)
        return sorted(keys)
    
    def clear(self) -> int:
        """Clear all data from storage.
        
        Returns:
            Number of files deleted
        """
        count = 0
        for path in self.base_dir.glob("*.parquet"):
            try:
                path.unlink()
                count += 1
            except Exception as e:
                logger.error(f"Failed to delete {path}: {e}")
        
        logger.info(f"Cleared {count} files from storage")
        return count
    
    def get_info(self, key: str) -> Optional[dict]:
        """Get information about a stored dataset.
        
        Args:
            key: Dataset key
            
        Returns:
            Dictionary with info or None if not found
        """
        path = self.get_path(key)
        
        if not path.exists():
            return None
        
        stat = path.stat()
        return {
            "key": key,
            "path": str(path),
            "size_bytes": stat.st_size,
            "size_mb": round(stat.st_size / (1024 * 1024), 2),
            "modified": stat.st_mtime,
        }
