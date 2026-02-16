#!/usr/bin/env python3
"""Extract tournament data (NCAA, NIT, etc.) for backtesting.

Usage:
    uv run scripts/extract_tournament_data.py NCAA 2022 2023 2024 2025
    uv run scripts/extract_tournament_data.py NIT 2022 2023 2024
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import argparse
from ncaa_file_prep import DataExtractor, ParquetStore


def main():
    """Extract tournament data for specified seasons."""
    parser = argparse.ArgumentParser(
        description="Extract tournament data for backtesting"
    )
    parser.add_argument(
        "tournament",
        type=str,
        choices=["NCAA", "NIT", "secondary"],
        help="Tournament type to extract"
    )
    parser.add_argument(
        "seasons",
        type=int,
        nargs="+",
        help="Season years to extract"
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
    print("NCAA File Prep - Extract Tournament Data")
    print(f"{'='*60}\n")
    
    print(f"Tournament: {args.tournament}")
    print(f"Seasons: {args.seasons}\n")
    
    # Initialize extractor
    extractor = DataExtractor()
    store = ParquetStore()
    
    # Extract tournament data
    if args.tournament == "NCAA":
        print("Extracting NCAA tournament data...")
        df = extractor.get_ncaa_tournament(seasons=args.seasons)
    elif args.tournament == "NIT":
        print("Extracting NIT data...")
        df = extractor.get_secondary_tournaments(seasons=args.seasons)
        # Filter for NIT only
        if "tournament" in df.columns:
            df = df[df["tournament"] == "NIT"]
    else:  # secondary
        print("Extracting secondary tournament data (NIT, CBI, CIT)...")
        df = extractor.get_secondary_tournaments(seasons=args.seasons)
    
    if df.empty:
        print("\n❌ No data extracted!")
        sys.exit(1)
    
    print(f"\n✅ Extracted {len(df):,} games")
    
    # Generate output key
    if args.output:
        key = args.output.replace(".parquet", "")
    else:
        seasons_str = "_".join(map(str, args.seasons))
        key = f"{args.tournament.lower()}_{seasons_str}"
    
    # Save to parquet
    path = store.save(df, key)
    
    print(f"\n{'='*60}")
    print(f"✅ Saved to: {path}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
