"""PostgreSQL database connection wrapper.

This module provides a clean interface to query the ncaa_data_pipeline database.
It's a lightweight wrapper that doesn't duplicate the storage logic from ncaa_data_pipeline.
"""

import logging
from typing import Optional, Dict, Any, List
from contextlib import contextmanager

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from .config import get_config

logger = logging.getLogger(__name__)


class DatabaseConnection:
    """PostgreSQL database connection for read-only access.
    
    This is a lightweight wrapper around SQLAlchemy that provides
    a clean interface for querying the ncaa_data_pipeline database.
    
    Example:
        db = DatabaseConnection()
        df = db.query("SELECT * FROM cbb.games LIMIT 10")
    """
    
    def __init__(self, database_url: Optional[str] = None):
        """Initialize database connection.
        
        Args:
            database_url: Optional connection URL. If not provided, uses config.
        """
        config = get_config()
        self.connection_url = database_url or config.database_url
        self._engine: Optional[Engine] = None
    
    @property
    def engine(self) -> Engine:
        """Lazy initialization of SQLAlchemy engine."""
        if self._engine is None:
            self._engine = create_engine(self.connection_url)
        return self._engine
    
    @contextmanager
    def connection(self):
        """Get a database connection context manager."""
        conn = self.engine.connect()
        try:
            yield conn
        finally:
            conn.close()
    
    def test_connection(self) -> bool:
        """Test database connectivity.
        
        Returns:
            True if connection succeeds, False otherwise.
        """
        try:
            with self.connection() as conn:
                result = conn.execute(text("SELECT 1"))
                return result.scalar() == 1
        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            return False
    
    def query(
        self, 
        sql: str, 
        params: Optional[Dict[str, Any]] = None
    ) -> pd.DataFrame:
        """Execute a SQL query and return results as DataFrame.
        
        Args:
            sql: SQL query string
            params: Optional query parameters
            
        Returns:
            DataFrame with query results
        """
        with self.connection() as conn:
            return pd.read_sql(text(sql), conn, params=params)
    
    def get_seasons(self) -> List[int]:
        """Get list of available seasons in the database.
        
        Returns:
            Sorted list of season years
        """
        sql = "SELECT DISTINCT season FROM cbb.games ORDER BY season"
        df = self.query(sql)
        return df["season"].tolist() if not df.empty else []
    
    def get_game_count(self, season: Optional[int] = None) -> int:
        """Count games in database.
        
        Args:
            season: Optional season filter
            
        Returns:
            Number of games
        """
        sql = "SELECT COUNT(*) as count FROM cbb.games"
        params: Dict[str, Any] = {}
        
        if season:
            sql += " WHERE season = :season"
            params["season"] = season
        
        df = self.query(sql, params)
        return int(df["count"].iloc[0]) if not df.empty else 0
    
    def get_teams(self, season: Optional[int] = None) -> pd.DataFrame:
        """Get list of teams.
        
        Args:
            season: Optional season filter
            
        Returns:
            DataFrame with team names
        """
        sql = "SELECT DISTINCT team FROM cbb.games"
        params: Dict[str, Any] = {}
        
        if season:
            sql += " WHERE season = :season"
            params["season"] = season
        
        sql += " ORDER BY team"
        
        return self.query(sql, params)
