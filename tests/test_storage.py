"""Tests for ParquetStore."""

import tempfile
from pathlib import Path

import pandas as pd
import pytest

from ncaa_file_prep.storage import ParquetStore


class TestParquetStore:
    """Test cases for ParquetStore."""
    
    @pytest.fixture
    def temp_store(self):
        """Create a temporary ParquetStore."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield ParquetStore(tmpdir)
    
    @pytest.fixture
    def sample_df(self):
        """Create a sample DataFrame."""
        return pd.DataFrame({
            "Season": [2024, 2024, 2025],
            "Team": ["Duke", "UNC", "Duke"],
            "Score": [80, 75, 85],
        })
    
    def test_save_and_load(self, temp_store, sample_df):
        """Test saving and loading data."""
        key = "test_data"
        
        # Save
        path = temp_store.save(sample_df, key)
        assert path.exists()
        
        # Load
        loaded = temp_store.load(key)
        assert loaded is not None
        assert len(loaded) == len(sample_df)
        assert list(loaded.columns) == list(sample_df.columns)
    
    def test_exists(self, temp_store, sample_df):
        """Test exists method."""
        key = "test_exists"
        
        assert not temp_store.exists(key)
        
        temp_store.save(sample_df, key)
        assert temp_store.exists(key)
    
    def test_delete(self, temp_store, sample_df):
        """Test delete method."""
        key = "test_delete"
        
        temp_store.save(sample_df, key)
        assert temp_store.exists(key)
        
        assert temp_store.delete(key)
        assert not temp_store.exists(key)
        
        # Deleting non-existent returns False
        assert not temp_store.delete(key)
    
    def test_list_keys(self, temp_store, sample_df):
        """Test list_keys method."""
        keys = ["data_a", "data_b", "data_c"]
        
        for key in keys:
            temp_store.save(sample_df, key)
        
        listed = temp_store.list_keys()
        assert sorted(listed) == sorted(keys)
    
    def test_sanitize_key(self, temp_store):
        """Test key sanitization."""
        # Path separators should be replaced
        path = temp_store.get_path("data/2024/test")
        assert "_" in str(path)
        assert "/" not in path.stem
    
    def test_get_info(self, temp_store, sample_df):
        """Test get_info method."""
        key = "test_info"
        
        # Non-existent
        assert temp_store.get_info(key) is None
        
        # Save and check info
        temp_store.save(sample_df, key)
        info = temp_store.get_info(key)
        
        assert info is not None
        assert info["key"] == key
        assert "size_bytes" in info
        assert "size_mb" in info
    
    def test_clear(self, temp_store, sample_df):
        """Test clear method."""
        keys = ["data_a", "data_b"]
        
        for key in keys:
            temp_store.save(sample_df, key)
        
        count = temp_store.clear()
        assert count == len(keys)
        assert len(temp_store.list_keys()) == 0
