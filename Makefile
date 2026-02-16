.PHONY: help install test lint format clean status extract

# Default target
help:
	@echo "NCAA File Preparation - Available Commands"
	@echo ""
	@echo "  make install     - Install dependencies with uv"
	@echo "  make status      - Check database connection and status"
	@echo "  make extract     - Extract recent training data (2022-2025)"
	@echo "  make test        - Run tests"
	@echo "  make lint        - Run linting (ruff)"
	@echo "  make format      - Format code (ruff)"
	@echo "  make clean       - Remove build artifacts"
	@echo ""
	@echo "CLI Commands:"
	@echo "  uv run ncaa-prep --help"
	@echo "  uv run ncaa-prep status"
	@echo "  uv run ncaa-prep extract-seasons 2022 2023 2024 2025"
	@echo "  uv run ncaa-prep list-datasets"

# Install dependencies
install:
	uv sync

# Check status
status:
	uv run ncaa-prep status

# Extract training data
extract:
	uv run ncaa-prep extract-seasons 2022 2023 2024 2025
	uv run ncaa-prep extract-tournament NCAA 2022 2023 2024 2025

# Run tests
test:
	uv run pytest tests/ -v --cov=ncaa_file_prep --cov-report=term-missing

# Lint code
lint:
	uv run ruff check src/ scripts/ tests/
	uv run mypy src/ncaa_file_prep

# Format code
format:
	uv run ruff format src/ scripts/ tests/
	uv run ruff check --fix src/ scripts/ tests/

# Clean build artifacts
clean:
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info/
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache/
	rm -rf .coverage
	rm -rf htmlcov/

# Initialize data directories
init-dirs:
	mkdir -p data/raw data/processed
