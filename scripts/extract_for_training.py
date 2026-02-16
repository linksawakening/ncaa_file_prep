#!/usr/bin/env python3
"""Extract training data for the efficiency model.

This script extracts regular season data for multiple seasons and saves
it as parquet files ready for the efficiency_models_api.

Usage:
    uv run scripts/extract_for_training.py 2022 2023 2024 2025
    uv run scripts/extract_for_training.py 2022 2023 --no-conf-tourney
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
        nargs="+",
        help="Season years to extract (e.g., 2022 2023 2024)"
    )
    parser.add_argument(
        "--no-conf-tourney",
        action="store_true",
        help="Exclude conference tournament games"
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
    
    print(f"Seasons: {args.seasons}")
    print(f"Include conference tournaments: {not args.no_conf_tourney}\n")
    
    # Initialize extractor
    extractor = DataExtractor()
    store = ParquetStore()
    
    # Extract regular season data
    print("Extracting regular season data...")
    df = extractor.get_regular_season(
        seasons=args.seasons,
        include_conf_tourney=not args.no_conf_tourney
    )
    
    if df.empty:
        print("\n❌ No data extracted!")
        sys.exit(1)
    
    print(f"\n✅ Extracted {len(df):,} games")
    print(f"Columns: {list(df.columns)}")
    
    # Generate output key
    if args.output:
        key = args.output.replace(".parquet", "")
    else:
        seasons_str = "_".join(map(str, args.seasons))
        key = f"training_{seasons_str}"
    
    # Save to parquet
    path = store.save(df, key)
    
    print(f"\n{'='*60}")
    print(f"✅ Saved to: {path}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
