# NCAA File Preparation

Bridge between PostgreSQL database and model-ready parquet files.

## Overview

This module handles:
- **Extracting** data from PostgreSQL (ncaa_data_pipeline)
- **Transforming** it into model-ready formats
- **Storing** as optimized parquet files for efficiency_models_api

## Architecture

```
┌─────────────────────┐     ┌─────────────────────┐     ┌─────────────────────┐
│ ncaa_data_pipeline  │────▶│   ncaa_file_prep    │────▶│ efficiency_models   │
│  (PostgreSQL store) │     │  (Parquet exporter) │     │   (Model training)  │
└─────────────────────┘     └─────────────────────┘     └─────────────────────┘
         │                            │                            │
         ▼                            ▼                            ▼
   Downloads from API          Reads from PG                Reads parquet
   Stores raw data             Writes parquet files         Trains models
```

## Quick Start

### 1. Setup

```bash
# Install dependencies
uv sync

# Copy environment template
cp .env.example .env
```

### 2. Extract Training Data

```bash
# Extract regular season data for specific seasons
uv run ncaa-prep extract-seasons 2022 2023 2024 2025

# Extract with conference tournaments
uv run ncaa-prep extract-seasons 2022 2023 2024 --include-conf-tourney

# Extract NCAA tournament games
uv run ncaa-prep extract-tournament NCAA 2022 2023 2024 2025
```

### 3. Python API

```python
from ncaa_file_prep import DataExtractor, ParquetStore

# Initialize extractor
extractor = DataExtractor()

# Extract regular season games
df = extractor.get_regular_season(seasons=[2024, 2025])

# Save to parquet
store = ParquetStore("./data/processed")
store.save(df, "training_2024_2025")

# Load for modeling
df = store.load("training_2024_2025")
```

## Project Structure

```
ncaa_file_prep/
├── src/ncaa_file_prep/     # Core library
│   ├── __init__.py
│   ├── config.py           # Configuration management
│   ├── database.py         # PostgreSQL connection wrapper
│   ├── extractor.py        # Data extraction logic
│   ├── transformer.py      # Data transformation
│   ├── storage.py          # Parquet storage (moved from ncaa_data_pipeline)
│   └── cli.py              # Command line interface
├── scripts/                # Standalone scripts
│   ├── extract_for_training.py
│   └── build_model_inputs.py
├── data/
│   ├── raw/                # Raw extracted data
│   └── processed/          # Model-ready parquet files
└── tests/
```

## Data Outputs

### Regular Season Data
- Format: Kaggle-compatible (winner-loser perspective)
- Columns: 34 box score stats + metadata
- Path: `data/processed/regular_season_{seasons}.parquet`

### NCAA Tournament Data
- Format: Kaggle-compatible with seeds
- Includes: Team seeds, tournament round info
- Path: `data/processed/ncaa_tournament_{seasons}.parquet`

### Model Training Data
- Format: Feature-engineered for efficiency models
- Includes: AdjOE, AdjDE, pace, HCA features
- Path: `data/processed/training_features_{seasons}.parquet`

## Dependencies

- **ncaa_data_pipeline**: For PostgreSQL database access
- **efficiency_models_api**: Consumes the parquet outputs

## License

MIT
