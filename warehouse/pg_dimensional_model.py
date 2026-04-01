"""PostgreSQL investment data warehouse — dimensional modelling with SCD Type 1/2 and star schema."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
import datetime


class SCDType(Enum):
    TYPE_1 = "Type1"   # Overwrite
    TYPE_2 = "Type2"   # Historical versioning


class ColumnRole(Enum):
    NATURAL_KEY = "NaturalKey"
    SURROGATE_KEY = "SurrogateKey"
    ATTRIBUTE = "Attribute"
    MEASURE = "Measure"
    FOREIGN_KEY = "ForeignKey"
    DATE_KEY = "DateKey"


class TableType(Enum):
    FACT = "Fact"
    DIMENSION = "Dimension"
    BRIDGE = "Bridge"


@dataclass
class DimColumn:
    """Column in a PostgreSQL dimensional table."""

    column_name: str
    role: ColumnRole
    data_type: str = "TEXT"
    nullable: bool = True

    @property
    def is_key(self) -> bool:
        return self.role in (ColumnRole.NATURAL_KEY, ColumnRole.SURROGATE_KEY)


@dataclass
class DimensionRow:
    """A single row in a slowly changing dimension."""

    surrogate_key: int
    natural_key: str
    attributes: dict
    effective_from: str
    effective_to: Optional[str] = None
    is_current: bool = True


@dataclass
class DimensionTable:
    """PostgreSQL dimension table with SCD Type 1 (overwrite) or Type 2 (versioned history)."""

    table_name: str
    scd_type: SCDType
    columns: list[DimColumn] = field(default_factory=list)
    _rows: list[DimensionRow] = field(default_factory=list)
    _sk_counter: int = 1

    def upsert(self, natural_key: str, attributes: dict, effective_date: str = "2026-01-01") -> DimensionRow:
        existing = next((r for r in self._rows if r.natural_key == natural_key and r.is_current), None)
        if existing is None:
            row = DimensionRow(self._sk_counter, natural_key, attributes, effective_date)
            self._sk_counter += 1
            self._rows.append(row)
            return row
        if self.scd_type == SCDType.TYPE_1:
            existing.attributes = attributes
            return existing
        # TYPE_2: expire current, insert new
        existing.effective_to = effective_date
        existing.is_current = False
        new_row = DimensionRow(self._sk_counter, natural_key, attributes, effective_date)
        self._sk_counter += 1
        self._rows.append(new_row)
        return new_row

    def get_current_rows(self) -> list[DimensionRow]:
        return [r for r in self._rows if r.is_current]

    def get_history_for_key(self, natural_key: str) -> list[DimensionRow]:
        return [r for r in self._rows if r.natural_key == natural_key]

    @property
    def is_scd_type2(self) -> bool:
        return self.scd_type == SCDType.TYPE_2

    @property
    def row_count(self) -> int:
        return len(self._rows)

    @property
    def natural_key_columns(self) -> list[str]:
        return [c.column_name for c in self.columns if c.role == ColumnRole.NATURAL_KEY]


@dataclass
class FactTable:
    """PostgreSQL fact table for investment/financial metrics."""

    table_name: str
    grain_description: str
    columns: list[DimColumn] = field(default_factory=list)
    row_count: int = 0

    def load(self, row_count: int) -> None:
        self.row_count += row_count

    @property
    def measure_columns(self) -> list[DimColumn]:
        return [c for c in self.columns if c.role == ColumnRole.MEASURE]

    @property
    def foreign_key_columns(self) -> list[DimColumn]:
        return [c for c in self.columns if c.role == ColumnRole.FOREIGN_KEY]

    def validate(self) -> list[str]:
        errors = []
        if not self.foreign_key_columns:
            errors.append(f"Fact table '{self.table_name}' has no foreign keys to dimensions")
        if not self.measure_columns:
            errors.append(f"Fact table '{self.table_name}' has no measure columns")
        return errors


class PostgresStarSchema:
    """PostgreSQL investment data warehouse star schema with dimension and fact table registry."""

    def __init__(self, schema_name: str, database_name: str):
        self.schema_name = schema_name
        self.database_name = database_name
        self._dimensions: dict[str, DimensionTable] = {}
        self._facts: dict[str, FactTable] = {}

    def register_dimension(self, dim: DimensionTable) -> None:
        self._dimensions[dim.table_name] = dim

    def register_fact(self, fact: FactTable) -> None:
        self._facts[fact.table_name] = fact

    def get_dimension(self, name: str) -> Optional[DimensionTable]:
        return self._dimensions.get(name)

    def get_fact(self, name: str) -> Optional[FactTable]:
        return self._facts.get(name)

    def get_scd2_dimensions(self) -> list[DimensionTable]:
        return [d for d in self._dimensions.values() if d.is_scd_type2]

    def validate_schema(self) -> list[str]:
        errors = []
        for fact in self._facts.values():
            errors.extend(fact.validate())
        return errors

    def get_schema_summary(self) -> dict:
        return {
            "schema": self.schema_name,
            "dimensions": len(self._dimensions),
            "facts": len(self._facts),
            "scd2_dimensions": len(self.get_scd2_dimensions()),
            "total_dimension_rows": sum(d.row_count for d in self._dimensions.values()),
            "total_fact_rows": sum(f.row_count for f in self._facts.values()),
        }
