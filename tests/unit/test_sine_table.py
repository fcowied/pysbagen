"""Unit tests for SineTable."""

import pytest

from pysbagen._core.sine_table import SineTable, get_sine_table

# The legacy sbagen.c sine table is scaled before the final 16-bit conversion.
ST_AMP = 0x7FFFF


def test_sine_table_singleton():
    """Test that SineTable is a singleton."""
    table1 = SineTable()
    table2 = SineTable()
    assert table1 is table2


def test_get_sine_table():
    """Test get_sine_table function."""
    table = get_sine_table()
    assert isinstance(table, SineTable)
    assert len(table.table) == 16384


def test_table_size():
    """Test table size."""
    table = SineTable()
    assert len(table.table) == 16384


def test_table_values():
    """Test that table values are in expected range."""
    table = SineTable()
    for val in table.table:
        assert -ST_AMP <= val <= ST_AMP


def test_lookup_at_peak():
    """Test that peak values are correct."""
    table = SineTable()
    assert table.table[0] == pytest.approx(0, abs=1)
    assert table.table[4096] == pytest.approx(ST_AMP, abs=1)
    assert table.table[8192] == pytest.approx(0, abs=1)
    assert table.table[12288] == pytest.approx(-ST_AMP, abs=1)
