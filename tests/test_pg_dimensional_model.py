"""Tests for PostgreSQL investment data warehouse dimensional model with SCD Type 1/2."""
import pytest
from warehouse.pg_dimensional_model import (
    ColumnRole,
    DimColumn,
    DimensionTable,
    FactTable,
    PostgresStarSchema,
    SCDType,
)


@pytest.fixture
def schema():
    return PostgresStarSchema("investment", "InvestmentDW")


@pytest.fixture
def fund_dim():
    d = DimensionTable("dim_fund", SCDType.TYPE_2)
    d.columns = [
        DimColumn("fund_id", ColumnRole.NATURAL_KEY),
        DimColumn("fund_sk", ColumnRole.SURROGATE_KEY),
        DimColumn("fund_name", ColumnRole.ATTRIBUTE),
        DimColumn("strategy", ColumnRole.ATTRIBUTE),
    ]
    return d


@pytest.fixture
def investor_dim():
    return DimensionTable("dim_investor", SCDType.TYPE_1)


@pytest.fixture
def fact_performance():
    f = FactTable("fact_performance", "one row per fund per valuation date")
    f.columns = [
        DimColumn("fund_sk", ColumnRole.FOREIGN_KEY),
        DimColumn("date_sk", ColumnRole.FOREIGN_KEY),
        DimColumn("nav", ColumnRole.MEASURE),
        DimColumn("return_pct", ColumnRole.MEASURE),
    ]
    return f


# DimColumn tests

def test_column_natural_key_is_key():
    col = DimColumn("fund_id", ColumnRole.NATURAL_KEY)
    assert col.is_key


def test_column_attribute_not_key():
    col = DimColumn("fund_name", ColumnRole.ATTRIBUTE)
    assert not col.is_key


# DimensionTable SCD tests

def test_dim_type2_upsert_new_key(fund_dim):
    row = fund_dim.upsert("FUND001", {"fund_name": "Alpha Fund", "strategy": "Long/Short"})
    assert row.natural_key == "FUND001"
    assert row.is_current


def test_dim_type2_upsert_existing_expires_old(fund_dim):
    fund_dim.upsert("FUND001", {"fund_name": "Alpha Fund", "strategy": "Long/Short"}, "2026-01-01")
    fund_dim.upsert("FUND001", {"fund_name": "Alpha Fund Renamed", "strategy": "Long/Short"}, "2026-06-01")
    rows = fund_dim.get_history_for_key("FUND001")
    assert len(rows) == 2
    expired = [r for r in rows if not r.is_current]
    assert len(expired) == 1
    assert expired[0].effective_to == "2026-06-01"


def test_dim_type2_is_scd2(fund_dim):
    assert fund_dim.is_scd_type2


def test_dim_type1_upsert_overwrites(investor_dim):
    investor_dim.upsert("INV001", {"name": "John Smith"})
    investor_dim.upsert("INV001", {"name": "John A Smith"})
    current = investor_dim.get_current_rows()
    assert len(current) == 1
    assert current[0].attributes["name"] == "John A Smith"


def test_dim_type1_not_scd2(investor_dim):
    assert not investor_dim.is_scd_type2


def test_dim_get_current_rows(fund_dim):
    fund_dim.upsert("FUND001", {"strategy": "Long/Short"}, "2026-01-01")
    fund_dim.upsert("FUND001", {"strategy": "Macro"}, "2026-06-01")
    fund_dim.upsert("FUND002", {"strategy": "Fixed Income"})
    current = fund_dim.get_current_rows()
    assert len(current) == 2


def test_dim_row_count(fund_dim):
    fund_dim.upsert("FUND001", {})
    fund_dim.upsert("FUND001", {})  # SCD2 creates new row
    assert fund_dim.row_count == 2


def test_dim_natural_key_columns(fund_dim):
    assert "fund_id" in fund_dim.natural_key_columns


# FactTable tests

def test_fact_load_increments(fact_performance):
    fact_performance.load(10000)
    assert fact_performance.row_count == 10000


def test_fact_measure_columns(fact_performance):
    measures = fact_performance.measure_columns
    assert len(measures) == 2


def test_fact_foreign_key_columns(fact_performance):
    fks = fact_performance.foreign_key_columns
    assert len(fks) == 2


def test_fact_validate_passes(fact_performance):
    assert fact_performance.validate() == []


def test_fact_validate_no_fks():
    f = FactTable("bad_fact", "test")
    f.columns = [DimColumn("nav", ColumnRole.MEASURE)]
    errors = f.validate()
    assert any("foreign key" in e for e in errors)


def test_fact_validate_no_measures():
    f = FactTable("bad_fact", "test")
    f.columns = [DimColumn("fund_sk", ColumnRole.FOREIGN_KEY)]
    errors = f.validate()
    assert any("measure" in e for e in errors)


# PostgresStarSchema tests

def test_schema_register_and_get_dimension(schema, fund_dim):
    schema.register_dimension(fund_dim)
    assert schema.get_dimension("dim_fund") is not None


def test_schema_get_unknown_dimension_returns_none(schema):
    assert schema.get_dimension("dim_unknown") is None


def test_schema_register_and_get_fact(schema, fact_performance):
    schema.register_fact(fact_performance)
    assert schema.get_fact("fact_performance") is not None


def test_schema_get_scd2_dimensions(schema, fund_dim, investor_dim):
    schema.register_dimension(fund_dim)
    schema.register_dimension(investor_dim)
    scd2 = schema.get_scd2_dimensions()
    assert len(scd2) == 1
    assert scd2[0].table_name == "dim_fund"


def test_schema_validate_passes(schema, fund_dim, fact_performance):
    schema.register_dimension(fund_dim)
    schema.register_fact(fact_performance)
    assert schema.validate_schema() == []


def test_schema_summary(schema, fund_dim, investor_dim, fact_performance):
    fund_dim.upsert("FUND001", {})
    fact_performance.load(50000)
    schema.register_dimension(fund_dim)
    schema.register_dimension(investor_dim)
    schema.register_fact(fact_performance)
    s = schema.get_schema_summary()
    assert s["dimensions"] == 2
    assert s["facts"] == 1
    assert s["scd2_dimensions"] == 1
    assert s["total_fact_rows"] == 50000
