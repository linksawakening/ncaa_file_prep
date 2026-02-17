"""Data transformation for model-ready outputs.

This module handles conversion between database formats and model-ready formats:
- KaggleFormatter: Converts team-perspective data to winner-loser format
- FeatureEngineer: Creates efficiency model features from raw data
"""

import logging
from typing import List, Optional, Tuple
from datetime import datetime

import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)


class SeasonUtils:
    """Utilities for basketball season calculations."""
    
    SEASON_START_MONTH = 10  # October
    SEASON_START_DAY = 31    # Halloween
    
    @classmethod
    def date_to_season(cls, date: pd.Timestamp) -> int:
        """Convert a date to basketball season year.
        
        Basketball seasons span two calendar years (e.g., 2024-2025 season).
        The season year is the year it ends.
        
        Args:
            date: Date to convert
            
        Returns:
            Season year (e.g., 2025 for 2024-25 season)
        """
        if date.month >= cls.SEASON_START_MONTH and date.day >= cls.SEASON_START_DAY:
            return date.year + 1
        elif date.month > cls.SEASON_START_MONTH:
            return date.year + 1
        else:
            return date.year
    
    @classmethod
    def date_to_daynum(cls, date: pd.Timestamp, season: int) -> int:
        """Convert a date to DayNum (days since season start).
        
        DayNum 0 is the first possible game date (Nov 1).
        
        Args:
            date: Date to convert
            season: Season year
            
        Returns:
            Day number
        """
        season_start = datetime(season - 1, cls.SEASON_START_MONTH, cls.SEASON_START_DAY)
        delta = date.to_pydatetime() - season_start
        return delta.days


class KaggleFormatter:
    """Format data into Kaggle competition format.
    
    The Kaggle format stores one row per game with winner/loser columns.
    This is different from the database which stores two rows per game
    (one per team).
    
    Example:
        formatter = KaggleFormatter()
        kaggle_df = formatter.convert_team_to_winner_loser(team_df)
    """
    
    # Column mapping for box score stats
    STAT_COLS = [
        ("fgm", "FGM"), ("fga", "FGA"),
        ("3pm", "FGM3"), ("3pa", "FGA3"),
        ("ftm", "FTM"), ("fta", "FTA"),
        ("oreb", "OR"), ("dreb", "DR"),
        ("assists", "Ast"), ("to", "TO"),
        ("steals", "Stl"), ("blocks", "Blk"),
        ("fouls", "PF"),
    ]
    
    def convert_team_to_winner_loser(
        self, 
        df: pd.DataFrame,
        include_possessions: bool = True,
        include_game_type: bool = False,
        gender: str = None
    ) -> pd.DataFrame:
        """Convert team-perspective data to winner-loser format.
        
        Args:
            df: DataFrame with team-perspective data from database
            include_possessions: Whether to include possession columns
            include_game_type: Whether to include game_type column
            gender: Gender identifier ('men' or 'women') to add as column
            
        Returns:
            DataFrame in Kaggle format (winner-loser perspective)
        """
        if df.empty:
            return pd.DataFrame()
        
        # Filter out games with missing scores
        df = df.dropna(subset=["team_score", "opponent_score"]).copy()
        
        if df.empty:
            logger.warning("No games with valid scores found")
            return pd.DataFrame()
        
        # Ensure date is datetime
        df["start_date"] = pd.to_datetime(df["start_date"])
        
        # Calculate basketball season
        df["basketball_season"] = df["start_date"].apply(SeasonUtils.date_to_season)
        
        # Create game key for grouping
        df["game_key"] = df.apply(
            lambda x: tuple(sorted([x["team"], x["opponent"]]) + [x["basketball_season"]]),
            axis=1
        )
        
        results = []
        
        for _, game_group in df.groupby("game_key"):
            if len(game_group) != 2:
                continue
            
            row1 = game_group.iloc[0]
            row2 = game_group.iloc[1]
            
            # Skip if scores missing
            if pd.isna(row1["team_score"]) or pd.isna(row2["team_score"]):
                continue
            
            # Determine winner and loser
            if row1["team_score"] > row1["opponent_score"]:
                winner, loser = row1, row2
            else:
                winner, loser = row2, row1
            
            result = self._create_result_row(winner, loser, include_game_type, gender)
            results.append(result)
        
        result_df = pd.DataFrame(results)
        
        if result_df.empty:
            return pd.DataFrame()
        
        # Sort by season and day
        result_df = result_df.sort_values(["Season", "DayNum"]).reset_index(drop=True)
        
        return result_df
    
    def _create_result_row(
        self, 
        winner: pd.Series, 
        loser: pd.Series,
        include_game_type: bool = False,
        gender: str = None
    ) -> dict:
        """Create a single result row from winner/loser data.
        
        Args:
            winner: Series with winner team data
            loser: Series with loser team data
            include_game_type: Whether to include game_type column
            gender: Gender identifier ('men' or 'women') to add as column
            
        Returns:
            Dictionary with result row
        """
        # Determine winner location
        if winner["neutral_site"]:
            wloc = "N"
        elif winner["is_home"]:
            wloc = "H"
        else:
            wloc = "A"
        
        # Calculate DayNum
        day_num = SeasonUtils.date_to_daynum(
            winner["start_date"], 
            winner["basketball_season"]
        )
        
        def safe_int(val, default: int = 0) -> int:
            """Safely convert to int."""
            if pd.isna(val):
                return default
            return int(val)
        
        result = {
            "Season": safe_int(winner["basketball_season"]),
            "DayNum": safe_int(day_num),
            "WTeamID": winner["team"],
            "WScore": safe_int(winner["team_score"]),
            "LTeamID": loser["team"],
            "LScore": safe_int(loser["team_score"]),
            "WLoc": wloc,
            "NumOT": 0,  # Not tracked in current schema
        }
        
        # Add box score stats for winner
        for db_col, kaggle_col in self.STAT_COLS:
            result[f"W{kaggle_col}"] = safe_int(winner.get(f"team_{db_col}"))
            result[f"L{kaggle_col}"] = safe_int(loser.get(f"team_{db_col}"))
        
        # Add possession data if available
        if "team_possessions" in winner and "team_possessions" in loser:
            result["WPossessions"] = safe_int(winner.get("team_possessions"))
            result["LPossessions"] = safe_int(loser.get("team_possessions"))
            result["WPace"] = safe_int(winner.get("pace"))
            result["LPace"] = safe_int(loser.get("pace"))
        
        # Add game type if requested
        if include_game_type:
            result["GameType"] = winner.get("game_type", "regular")
        
        # Add gender if provided
        if gender:
            result["Gender"] = gender
        
        return result
    
    def add_seeds(
        self, 
        df: pd.DataFrame, 
        seed_df: pd.DataFrame
    ) -> pd.DataFrame:
        """Add seed information to tournament games.
        
        Args:
            df: Games DataFrame
            seed_df: DataFrame with seed info (columns: team, seed, season)
            
        Returns:
            DataFrame with seed columns added
        """
        if seed_df.empty or df.empty:
            return df
        
        # Create seed lookup
        seed_lookup = seed_df.set_index(["team", "season"])["seed"].to_dict()
        
        # Add seeds
        df["WSeed"] = df.apply(
            lambda x: seed_lookup.get((x["WTeamID"], x["Season"]), None), 
            axis=1
        )
        df["LSeed"] = df.apply(
            lambda x: seed_lookup.get((x["LTeamID"], x["Season"]), None), 
            axis=1
        )
        
        return df


class FeatureEngineer:
    """Create efficiency model features from raw game data.
    
    This class transforms Kaggle-format data into features suitable
    for training the efficiency model.
    
    Example:
        engineer = FeatureEngineer()
        features = engineer.create_efficiency_features(games_df)
    """
    
    def create_efficiency_features(
        self,
        games_df: pd.DataFrame,
        seasons: Optional[List[int]] = None
    ) -> pd.DataFrame:
        """Create efficiency model features from game data.
        
        Args:
            games_df: Games in Kaggle format
            seasons: Optional list of seasons to filter
            
        Returns:
            DataFrame with efficiency features
        """
        if games_df.empty:
            return pd.DataFrame()
        
        # Filter by season if specified
        if seasons:
            games_df = games_df[games_df["Season"].isin(seasons)].copy()
        
        if games_df.empty:
            return pd.DataFrame()
        
        # Calculate team stats
        team_stats = self._calculate_team_stats(games_df)
        
        # Create feature rows
        features = []
        
        for _, game in games_df.iterrows():
            season = game["Season"]
            
            # Get team stats up to this game
            w_team = game["WTeamID"]
            l_team = game["LTeamID"]
            
            # Calculate features (simplified - full implementation would
            # calculate adjusted efficiencies)
            feature_row = {
                "Season": season,
                "DayNum": game["DayNum"],
                "WTeamID": w_team,
                "LTeamID": l_team,
                "WScore": game["WScore"],
                "LScore": game["LScore"],
                "WLoc": game["WLoc"],
                "NumOT": game["NumOT"],
                "Margin": game["WScore"] - game["LScore"],
            }
            
            features.append(feature_row)
        
        return pd.DataFrame(features)
    
    def _calculate_team_stats(
        self, 
        games_df: pd.DataFrame
    ) -> dict:
        """Calculate aggregate team statistics.
        
        Args:
            games_df: Games DataFrame
            
        Returns:
            Dictionary with team stats by season
        """
        stats = {}
        
        for season in games_df["Season"].unique():
            season_games = games_df[games_df["Season"] == season]
            
            # Collect all team appearances
            team_data = []
            
            for _, game in season_games.iterrows():
                # Winner stats
                team_data.append({
                    "season": season,
                    "team": game["WTeamID"],
                    "points_for": game["WScore"],
                    "points_against": game["LScore"],
                    "is_home": game["WLoc"] == "H",
                    "is_away": game["WLoc"] == "A",
                    "is_neutral": game["WLoc"] == "N",
                })
                
                # Loser stats
                team_data.append({
                    "season": season,
                    "team": game["LTeamID"],
                    "points_for": game["LScore"],
                    "points_against": game["WScore"],
                    "is_home": game["WLoc"] == "A",
                    "is_away": game["WLoc"] == "H",
                    "is_neutral": game["WLoc"] == "N",
                })
            
            team_df = pd.DataFrame(team_data)
            
            # Calculate aggregates
            season_stats = team_df.groupby("team").agg({
                "points_for": ["sum", "count"],
                "points_against": "sum",
                "is_home": "sum",
                "is_away": "sum",
                "is_neutral": "sum",
            })
            
            stats[season] = season_stats
        
        return stats
