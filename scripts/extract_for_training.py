#!/usr/bin/env python3
"""Extract training data for the efficiency model.

This script extracts regular season data for multiple seasons and saves
it as parquet files ready for the efficiency_models_api.

Usage:
    uv run scripts/extract_for_training.py 2022 2023 2024 2025
    uv run scripts/extract_for_training.py 2022 2023 --no-conf-tourney
    uv run scripts/extract_for_training.py --all-seasons
    uv run scripts/extract_for_training.py --all-seasons --all-genders
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import argparse
from ncaa_file_prep import DataExtractor, ParquetStore


def main():
    """Extract training data for specified seasons."""
    parser = argparse.ArgumentParser(
        description="Extract training data for the efficiency model"
    )
    parser.add_argument(
        "seasons",
        type=int,
        nargs="*",
        help="Season years to extract (e.g., 2022 2023 2024). Omit if using --all-seasons."
    )
    parser.add_argument(
        "--all-seasons",
        action="store_true",
        help="Extract all available seasons from the database"
    )
    parser.add_argument(
        "--all-genders",
        action="store_true",
        help="Extract both men and women (default: men only)"
    )
    parser.add_argument(
        "--no-conf-tourney",
        action="store_true",
        help="Exclude conference tournament games"
    )
    parser.add_argument(
        "--include-game-type",
        action="store_true",
        help="Include game_type column in output for filtering"
    )
    parser.add_argument(
        "--output",
        "-o",
        type=str,
        default=None,
        help="Output filename (auto-generated if not specified)"
    )
    
    args = parser.parse_args()
    
    print(f"\n{'='*60}")
    print("NCAA File Prep - Extract Training Data")
    print(f"{'='*60}\n")
    
    # Validate args
    if not args.seasons and not args.all_seasons:
        parser.error("Must specify either seasons or --all-seasons")
    
    # Initialize extractor
    extractor = DataExtractor()
    store = ParquetStore()
    
    # Determine seasons to extract
    if args.all_seasons:
        available_seasons = extractor.get_seasons()
        print(f"Found {len(available_seasons)} seasons: {available_seasons}")
        seasons = available_seasons
    else:
        seasons = args.seasons
    
    print(f"Seasons: {seasons}")
    print(f"Include conference tournaments: {not args.no_conf_tourney}")
    print(f"All genders: {args.all_genders}")
    print(f"Include game_type column: {args.include_game_type}\n")
    
    # Extract data
    all_data = []
    genders = ["men", "women"] if args.all_genders else ["men"]
    
    for gender in genders:
        print(f"\nExtracting {gender} data...")
        df = extractor.get_regular_season(
            seasons=seasons,
            include_conf_tourney=not args.no_conf_tourney,
            gender=gender,
            include_game_type=args.include_game_type
        )
        
        if not df.empty:
            print(f"  ✅ {gender}: {len(df):,} games")
            all_data.append(df)
        else:
            print(f"  ⚠️  {gender}: No data found")
    
    if not all_data:
        print("\n❌ No data extracted!")
        sys.exit(1)
    
    # Combine all data
    import pandas as pd
    df = pd.concat(all_data, ignore_index=True)
    
    print(f"\n{'='*60}")
    print(f"✅ Total extracted: {len(df):,} games")
    print(f"Columns: {list(df.columns)}")
    print(f"Seasons: {sorted(df['Season'].unique())}")
    if 'Gender' in df.columns:
        print(f"Genders: {df['Gender'].unique()}")
    if 'GameType' in df.columns:
        print(f"Game types: {df['GameType'].unique()}")
    
    # Generate output key
    if args.output:
        key = args.output.replace(".parquet", "")
    else:
        if args.all_seasons:
            key = "training_all_seasons"
        else:
            seasons_str = "_".join(map(str, seasons))
            key = f"training_{seasons_str}"
        if args.all_genders:
            key += "_all_genders"
    
    # Save to parquet
    path = store.save(df, key)
    
    print(f"\n{'='*60}")
    print(f"✅ Saved to: {path}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
