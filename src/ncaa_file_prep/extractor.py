"""Data extraction from PostgreSQL to DataFrames.

This module provides high-level extraction methods that query the database
and return pandas DataFrames ready for transformation and storage.
"""

import logging
from typing import List, Optional, Dict, Any

import pandas as pd

from .database import DatabaseConnection
from .transformer import KaggleFormatter, FeatureEngineer

logger = logging.getLogger(__name__)


class DataExtractor:
    """Extract data from PostgreSQL and return as DataFrames.
    
    This is the main interface for pulling data from the ncaa_data_pipeline
    database. It provides methods for extracting different types of games
    in various formats.
    
    Example:
        extractor = DataExtractor()
        
        # Get regular season games in Kaggle format
        df = extractor.get_regular_season(seasons=[2024, 2025])
        
        # Get NCAA tournament games with seeds
        df = extractor.get_ncaa_tournament(seasons=[2024, 2025])
        
        # Get raw team-perspective data
        df = extractor.get_games_raw(season=2024, game_type="regular")
    """
    
    def __init__(self, db: Optional[DatabaseConnection] = None):
        """Initialize the extractor.
        
        Args:
            db: Optional DatabaseConnection instance
        """
        self.db = db or DatabaseConnection()
        self.formatter = KaggleFormatter()
        self.engineer = FeatureEngineer()
    
    def get_regular_season(
        self,
        seasons: Optional[List[int]] = None,
        include_conf_tourney: bool = True,
        gender: str = "men",
        source: str = "cbbd",
        include_game_type: bool = False
    ) -> pd.DataFrame:
        """Get regular season games in Kaggle format.
        
        Args:
            seasons: List of season years. If None, returns all seasons.
            include_conf_tourney: If True, includes conference tournament games
            gender: 'men' or 'women'
            source: Data source identifier
            include_game_type: If True, includes game_type column in output
            
        Returns:
            DataFrame in Kaggle format
        """
        logger.info(f"Extracting regular season data for seasons: {seasons or 'ALL'}")
        
        # Query raw data
        df = self._query_regular_season(
            seasons=seasons,
            include_conf_tourney=include_conf_tourney,
            gender=gender,
            source=source
        )
        
        if df.empty:
            logger.warning("No regular season games found")
            return pd.DataFrame()
        
        # Convert to Kaggle format
        result = self.formatter.convert_team_to_winner_loser(
            df,
            include_game_type=include_game_type,
            gender=gender
        )
        
        logger.info(f"Extracted {len(result)} regular season games")
        return result
    
    def get_ncaa_tournament(
        self,
        seasons: Optional[List[int]] = None,
        gender: str = "men",
        source: str = "cbbd"
    ) -> pd.DataFrame:
        """Get NCAA tournament games in Kaggle format.
        
        Args:
            seasons: List of season years
            gender: 'men' or 'women'
            source: Data source identifier
            
        Returns:
            DataFrame in Kaggle format with seeds
        """
        logger.info(f"Extracting NCAA tournament data for seasons: {seasons or 'ALL'}")
        
        df = self._query_tournament(
            tournament="NCAA",
            seasons=seasons,
            gender=gender,
            source=source
        )
        
        if df.empty:
            logger.warning("No NCAA tournament games found")
            return pd.DataFrame()
        
        result = self.formatter.convert_team_to_winner_loser(df)
        
        logger.info(f"Extracted {len(result)} NCAA tournament games")
        return result
    
    def get_secondary_tournaments(
        self,
        seasons: Optional[List[int]] = None,
        gender: str = "men",
        source: str = "cbbd"
    ) -> pd.DataFrame:
        """Get secondary tournament games (NIT, CBI, CIT).
        
        Args:
            seasons: List of season years
            gender: 'men' or 'women'
            source: Data source identifier
            
        Returns:
            DataFrame in Kaggle format
        """
        logger.info(f"Extracting secondary tournament data for seasons: {seasons or 'ALL'}")
        
        df = self._query_secondary_tournaments(
            seasons=seasons,
            gender=gender,
            source=source
        )
        
        if df.empty:
            logger.warning("No secondary tournament games found")
            return pd.DataFrame()
        
        result = self.formatter.convert_team_to_winner_loser(df)
        
        logger.info(f"Extracted {len(result)} secondary tournament games")
        return result
    
    def get_games_raw(
        self,
        season: Optional[int] = None,
        game_type: Optional[str] = None,
        team: Optional[str] = None,
        limit: Optional[int] = None
    ) -> pd.DataFrame:
        """Get raw team-perspective games from database.
        
        Args:
            season: Season year filter
            game_type: Game type filter ('regular', 'ncaa_tournament', etc.)
            team: Team name filter
            limit: Maximum number of rows
            
        Returns:
            DataFrame with team-perspective data
        """
        sql = """
        SELECT 
            season,
            start_date,
            team,
            opponent,
            is_home,
            neutral_site,
            team_score,
            opponent_score,
            team_fgm,
            team_fga,
            team_3pm,
            team_3pa,
            team_ftm,
            team_fta,
            team_oreb,
            team_dreb,
            team_assists,
            team_to,
            team_steals,
            team_blocks,
            team_fouls,
            opponent_fgm,
            opponent_fga,
            opponent_3pm,
            opponent_3pa,
            opponent_ftm,
            opponent_fta,
            opponent_oreb,
            opponent_dreb,
            opponent_assists,
            opponent_to,
            opponent_steals,
            opponent_blocks,
            opponent_fouls,
            team_possessions,
            opponent_possessions,
            pace,
            game_type,
            tournament,
            team_seed,
            opponent_seed
        FROM cbb.games
        WHERE 1=1
        """
        
        params: Dict[str, Any] = {}
        
        if season:
            sql += " AND season = :season"
            params["season"] = season
        
        if game_type:
            sql += " AND game_type = :game_type"
            params["game_type"] = game_type
        
        if team:
            sql += " AND (team = :team OR opponent = :team)"
            params["team"] = team
        
        sql += " ORDER BY start_date DESC"
        
        if limit:
            sql += f" LIMIT {limit}"
        
        return self.db.query(sql, params)
    
    def get_teams(self) -> pd.DataFrame:
        """Get list of all teams.
        
        Returns:
            DataFrame with team names
        """
        sql = """
        SELECT DISTINCT team as TeamName
        FROM cbb.games
        ORDER BY team
        """
        
        return self.db.query(sql)
    
    def get_seasons(self) -> List[int]:
        """Get list of available seasons.
        
        Returns:
            Sorted list of season years
        """
        return self.db.get_seasons()
    
    def _query_regular_season(
        self,
        seasons: Optional[List[int]],
        include_conf_tourney: bool,
        gender: str,
        source: str
    ) -> pd.DataFrame:
        """Query regular season games from database."""
        query = """
        SELECT 
            season,
            start_date,
            team,
            opponent,
            is_home,
            neutral_site,
            team_score,
            opponent_score,
            team_fgm,
            team_fga,
            team_3pm,
            team_3pa,
            team_ftm,
            team_fta,
            team_oreb,
            team_dreb,
            team_assists,
            team_to,
            team_steals,
            team_blocks,
            team_fouls,
            opponent_fgm,
            opponent_fga,
            opponent_3pm,
            opponent_3pa,
            opponent_ftm,
            opponent_fta,
            opponent_oreb,
            opponent_dreb,
            opponent_assists,
            opponent_to,
            opponent_steals,
            opponent_blocks,
            opponent_fouls,
            team_possessions,
            opponent_possessions,
            pace
        FROM cbb.games
        WHERE gender = :gender AND source = :source
          AND team_fgm IS NOT NULL 
          AND opponent_fgm IS NOT NULL
          AND team_possessions IS NOT NULL
        """
        
        # Filter by game type
        if include_conf_tourney:
            query += " AND game_type IN ('regular', 'conf_tournament')"
        else:
            query += " AND game_type = 'regular'"
        
        params: Dict[str, Any] = {'gender': gender, 'source': source}
        
        if seasons:
            placeholders = ', '.join([f':s{i}' for i in range(len(seasons))])
            query += f" AND season IN ({placeholders})"
            for i, season in enumerate(seasons):
                params[f's{i}'] = season
        
        return self.db.query(query, params)
    
    def _query_tournament(
        self,
        tournament: str,
        seasons: Optional[List[int]],
        gender: str,
        source: str
    ) -> pd.DataFrame:
        """Query tournament games from database."""
        query = """
        SELECT 
            season,
            start_date,
            team,
            opponent,
            is_home,
            neutral_site,
            team_score,
            opponent_score,
            team_seed,
            opponent_seed,
            team_fgm,
            team_fga,
            team_3pm,
            team_3pa,
            team_ftm,
            team_fta,
            team_oreb,
            team_dreb,
            team_assists,
            team_to,
            team_steals,
            team_blocks,
            team_fouls,
            opponent_fgm,
            opponent_fga,
            opponent_3pm,
            opponent_3pa,
            opponent_ftm,
            opponent_fta,
            opponent_oreb,
            opponent_dreb,
            opponent_assists,
            opponent_to,
            opponent_steals,
            opponent_blocks,
            opponent_fouls
        FROM cbb.games
        WHERE gender = :gender 
          AND source = :source
          AND tournament = :tournament
        """
        
        params: Dict[str, Any] = {
            'gender': gender, 
            'source': source,
            'tournament': tournament
        }
        
        if seasons:
            placeholders = ', '.join([f':s{i}' for i in range(len(seasons))])
            query += f" AND season IN ({placeholders})"
            for i, season in enumerate(seasons):
                params[f's{i}'] = season
        
        return self.db.query(query, params)
    
    def _query_secondary_tournaments(
        self,
        seasons: Optional[List[int]],
        gender: str,
        source: str
    ) -> pd.DataFrame:
        """Query secondary tournament games (NIT, CBI, CIT)."""
        query = """
        SELECT 
            season,
            start_date,
            team,
            opponent,
            is_home,
            neutral_site,
            team_score,
            opponent_score,
            tournament,
            team_fgm,
            team_fga,
            team_3pm,
            team_3pa,
            team_ftm,
            team_fta,
            team_oreb,
            team_dreb,
            team_assists,
            team_to,
            team_steals,
            team_blocks,
            team_fouls,
            opponent_fgm,
            opponent_fga,
            opponent_3pm,
            opponent_3pa,
            opponent_ftm,
            opponent_fta,
            opponent_oreb,
            opponent_dreb,
            opponent_assists,
            opponent_to,
            opponent_steals,
            opponent_blocks,
            opponent_fouls
        FROM cbb.games
        WHERE gender = :gender 
          AND source = :source
          AND tournament IN ('NIT', 'CBI', 'CIT')
        """
        
        params: Dict[str, Any] = {'gender': gender, 'source': source}
        
        if seasons:
            placeholders = ', '.join([f':s{i}' for i in range(len(seasons))])
            query += f" AND season IN ({placeholders})"
            for i, season in enumerate(seasons):
                params[f's{i}'] = season
        
        return self.db.query(query, params)
