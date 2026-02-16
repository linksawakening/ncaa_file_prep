"""Command line interface for ncaa_file_prep."""

import logging
import sys
from pathlib import Path
from typing import List, Optional

import typer
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn

from . import __version__
from .config import get_config
from .database import DatabaseConnection
from .extractor import DataExtractor
from .storage import ParquetStore

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

app = typer.Typer(
    name="ncaa-prep",
    help="NCAA Basketball Data File Preparation - Extract from PostgreSQL to Parquet",
    no_args_is_help=True,
)
console = Console()


def version_callback(value: bool) -> None:
    """Print version and exit."""
    if value:
        console.print(f"ncaa-file-prep version {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Optional[bool] = typer.Option(
        None, "--version", "-v", callback=version_callback, is_eager=True
    ),
) -> None:
    """NCAA File Preparation - Bridge between PostgreSQL and Parquet."""
    pass


@app.command()
def status() -> None:
    """Check database connection and show status."""
    config = get_config()
    
    console.print("\n[bold blue]NCAA File Preparation Status[/bold blue]\n")
    
    # Check database connection
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Checking database connection...", total=None)
        
        db = DatabaseConnection()
        connected = db.test_connection()
        
        progress.update(task, completed=True)
    
    if connected:
        console.print("✅ [green]Database connection: OK[/green]")
        
        # Get database stats
        seasons = db.get_seasons()
        total_games = db.get_game_count()
        
        console.print(f"\n📊 Database Stats:")
        console.print(f"   Seasons: {len(seasons)} ({min(seasons) if seasons else 'N/A'} - {max(seasons) if seasons else 'N/A'})")
        console.print(f"   Total games: {total_games:,}")
        
        # Games by season
        if seasons:
            console.print(f"\n   Games per season:")
            for season in sorted(seasons):
                count = db.get_game_count(season)
                console.print(f"     {season}: {count:,} games")
    else:
        console.print("❌ [red]Database connection: FAILED[/red]")
        console.print(f"\n   Connection URL: {config.database_url.replace(config.postgres_password, '***')}")
        console.print("\n   Check your .env file and ensure PostgreSQL is running.")
        sys.exit(1)
    
    # Check data directories
    console.print(f"\n📁 Data directories:")
    console.print(f"   Raw: {config.raw_data_dir}")
    console.print(f"   Processed: {config.processed_data_dir}")
    
    # Check for existing files
    store = ParquetStore()
    keys = store.list_keys()
    
    if keys:
        console.print(f"\n💾 Existing datasets ({len(keys)}):")
        for key in keys:
            info = store.get_info(key)
            if info:
                console.print(f"   {key}: {info['size_mb']:.2f} MB")
    else:
        console.print("\n💾 No existing datasets")


@app.command()
def extract_seasons(
    seasons: List[int] = typer.Argument(..., help="Season years to extract"),
    include_conf_tourney: bool = typer.Option(
        True, "--include-conf-tourney/--no-conf-tourney",
        help="Include conference tournament games"
    ),
    output: Optional[str] = typer.Option(
        None, "--output", "-o",
        help="Output filename (auto-generated if not specified)"
    ),
) -> None:
    """Extract regular season data to parquet."""
    config = get_config()
    
    console.print(f"\n[bold blue]Extracting Regular Season Data[/bold blue]\n")
    console.print(f"Seasons: {', '.join(map(str, seasons))}")
    console.print(f"Include conference tournaments: {include_conf_tourney}")
    
    # Extract data
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Extracting from database...", total=None)
        
        extractor = DataExtractor()
        df = extractor.get_regular_season(
            seasons=seasons,
            include_conf_tourney=include_conf_tourney
        )
        
        progress.update(task, completed=True)
    
    if df.empty:
        console.print("\n❌ [red]No data extracted[/red]")
        sys.exit(1)
    
    console.print(f"\n✅ Extracted {len(df):,} games")
    console.print(f"Columns: {len(df.columns)}")
    
    # Save to parquet
    store = ParquetStore()
    
    if output:
        key = output.replace(".parquet", "")
    else:
        seasons_str = "_".join(map(str, seasons))
        key = f"regular_season_{seasons_str}"
    
    path = store.save(df, key)
    
    console.print(f"\n💾 Saved to: {path}")


@app.command()
def extract_tournament(
    tournament: str = typer.Argument(
        ..., 
        help="Tournament type (NCAA, NIT, or secondary)"
    ),
    seasons: List[int] = typer.Argument(..., help="Season years to extract"),
    output: Optional[str] = typer.Option(
        None, "--output", "-o",
        help="Output filename (auto-generated if not specified)"
    ),
) -> None:
    """Extract tournament data to parquet."""
    console.print(f"\n[bold blue]Extracting Tournament Data[/bold blue]\n")
    console.print(f"Tournament: {tournament}")
    console.print(f"Seasons: {', '.join(map(str, seasons))}")
    
    # Extract data
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Extracting from database...", total=None)
        
        extractor = DataExtractor()
        
        if tournament.upper() == "NCAA":
            df = extractor.get_ncaa_tournament(seasons=seasons)
        elif tournament.lower() in ("nit", "cbi", "cit"):
            df = extractor.get_secondary_tournaments(seasons=seasons)
        elif tournament.lower() == "secondary":
            df = extractor.get_secondary_tournaments(seasons=seasons)
        else:
            console.print(f"\n❌ [red]Unknown tournament: {tournament}[/red]")
            sys.exit(1)
        
        progress.update(task, completed=True)
    
    if df.empty:
        console.print("\n❌ [red]No data extracted[/red]")
        sys.exit(1)
    
    console.print(f"\n✅ Extracted {len(df):,} games")
    
    # Save to parquet
    store = ParquetStore()
    
    if output:
        key = output.replace(".parquet", "")
    else:
        seasons_str = "_".join(map(str, seasons))
        key = f"{tournament.lower()}_tournament_{seasons_str}"
    
    path = store.save(df, key)
    
    console.print(f"\n💾 Saved to: {path}")


@app.command()
def list_datasets() -> None:
    """List all available datasets."""
    store = ParquetStore()
    keys = store.list_keys()
    
    if not keys:
        console.print("\nNo datasets found.\n")
        return
    
    table = Table(title="Available Datasets")
    table.add_column("Key", style="cyan")
    table.add_column("Size (MB)", justify="right", style="green")
    table.add_column("Path", style="dim")
    
    for key in keys:
        info = store.get_info(key)
        if info:
            table.add_row(
                key,
                f"{info['size_mb']:.2f}",
                str(info['path'])
            )
    
    console.print()
    console.print(table)
    console.print()


@app.command()
def delete_dataset(
    key: str = typer.Argument(..., help="Dataset key to delete"),
    force: bool = typer.Option(False, "--force", "-f", help="Skip confirmation"),
) -> None:
    """Delete a dataset."""
    store = ParquetStore()
    
    if not store.exists(key):
        console.print(f"\n❌ Dataset '{key}' not found\n")
        sys.exit(1)
    
    if not force:
        confirm = typer.confirm(f"Are you sure you want to delete '{key}'?")
        if not confirm:
            console.print("Cancelled.")
            raise typer.Exit()
    
    if store.delete(key):
        console.print(f"\n✅ Deleted '{key}'\n")
    else:
        console.print(f"\n❌ Failed to delete '{key}'\n")
        sys.exit(1)


# Entry point for direct execution
if __name__ == "__main__":
    app()
