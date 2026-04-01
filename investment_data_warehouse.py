"""Investment data warehouse — dimensional modelling, star schema management, SCD, portfolio/performance structures."""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class ScdType(Enum):
    TYPE1 = "type1"
    TYPE2 = "type2"
    TYPE3 = "type3"


class DimensionStatus(Enum):
    ACTIVE = "active"
    EXPIRED = "expired"
    PENDING = "pending"


class FactTableType(Enum):
    TRANSACTION = "transaction"
    SNAPSHOT = "snapshot"
    ACCUMULATING = "accumulating"


class ReportingDomain(Enum):
    PORTFOLIO_VALUATION = "portfolio_valuation"
    PERFORMANCE_ATTRIBUTION = "performance_attribution"
    RISK_ANALYTICS = "risk_analytics"
    REGULATORY_DISCLOSURE = "regulatory_disclosure"
    HOLDINGS = "holdings"


@dataclass
class DimensionColumn:
    name: str
    data_type: str
    is_natural_key: bool = False
    is_scd_tracked: bool = False
    nullable: bool = True

    def is_key(self) -> bool:
        return self.is_natural_key


@dataclass
class DimensionTable:
    dim_id: str
    name: str
    scd_type: ScdType
    description: str
    columns: list[DimensionColumn] = field(default_factory=list)
    status: DimensionStatus = DimensionStatus.ACTIVE
    row_count: int = 0

    def add_column(self, col: DimensionColumn) -> None:
        self.columns.append(col)

    def natural_keys(self) -> list[str]:
        return [c.name for c in self.columns if c.is_natural_key]

    def scd_tracked_columns(self) -> list[str]:
        return [c.name for c in self.columns if c.is_scd_tracked]

    def is_scd2(self) -> bool:
        return self.scd_type == ScdType.TYPE2

    def is_active(self) -> bool:
        return self.status == DimensionStatus.ACTIVE


@dataclass
class FactTable:
    fact_id: str
    name: str
    fact_type: FactTableType
    reporting_domain: ReportingDomain
    description: str
    foreign_keys: list[str] = field(default_factory=list)
    measure_columns: list[str] = field(default_factory=list)
    row_count: int = 0

    def add_foreign_key(self, fk: str) -> None:
        if fk not in self.foreign_keys:
            self.foreign_keys.append(fk)

    def add_measure(self, measure: str) -> None:
        if measure not in self.measure_columns:
            self.measure_columns.append(measure)

    def is_valid(self) -> bool:
        return len(self.foreign_keys) > 0 and len(self.measure_columns) > 0

    def fk_count(self) -> int:
        return len(self.foreign_keys)


@dataclass
class EtlPipelineRun:
    run_id: str
    pipeline_name: str
    source: str
    target_table: str
    rows_extracted: int = 0
    rows_loaded: int = 0
    rows_rejected: int = 0
    succeeded: bool = False

    def load_success_rate(self) -> float:
        if self.rows_extracted == 0:
            return 0.0
        return round(self.rows_loaded / self.rows_extracted * 100, 1)

    def rejection_rate(self) -> float:
        if self.rows_extracted == 0:
            return 0.0
        return round(self.rows_rejected / self.rows_extracted * 100, 1)

    def complete(self, loaded: int, rejected: int) -> None:
        self.rows_loaded = loaded
        self.rows_rejected = rejected
        self.succeeded = True


class InvestmentDataWarehouse:
    """Manages investment data warehouse: dimension and fact tables, SCD tracking, ETL pipeline runs."""

    def __init__(self, warehouse_name: str):
        self.warehouse_name = warehouse_name
        self._dimensions: dict[str, DimensionTable] = {}
        self._facts: dict[str, FactTable] = {}
        self._etl_runs: list[EtlPipelineRun] = []

    def register_dimension(self, dim: DimensionTable) -> None:
        self._dimensions[dim.dim_id] = dim

    def get_dimension(self, dim_id: str) -> Optional[DimensionTable]:
        return self._dimensions.get(dim_id)

    def scd2_dimensions(self) -> list[DimensionTable]:
        return [d for d in self._dimensions.values() if d.is_scd2()]

    def active_dimensions(self) -> list[DimensionTable]:
        return [d for d in self._dimensions.values() if d.is_active()]

    def register_fact(self, fact: FactTable) -> None:
        self._facts[fact.fact_id] = fact

    def get_fact(self, fact_id: str) -> Optional[FactTable]:
        return self._facts.get(fact_id)

    def facts_for_domain(self, domain: ReportingDomain) -> list[FactTable]:
        return [f for f in self._facts.values() if f.reporting_domain == domain]

    def valid_facts(self) -> list[FactTable]:
        return [f for f in self._facts.values() if f.is_valid()]

    def record_etl_run(self, run: EtlPipelineRun) -> None:
        self._etl_runs.append(run)

    def successful_runs(self) -> list[EtlPipelineRun]:
        return [r for r in self._etl_runs if r.succeeded]

    def pipeline_success_rate(self) -> float:
        if not self._etl_runs:
            return 0.0
        return round(len(self.successful_runs()) / len(self._etl_runs) * 100, 1)

    def total_rows_loaded(self) -> int:
        return sum(r.rows_loaded for r in self.successful_runs())

    def warehouse_summary(self) -> dict:
        return {
            "warehouse": self.warehouse_name,
            "dimensions": len(self._dimensions),
            "scd2_dimensions": len(self.scd2_dimensions()),
            "fact_tables": len(self._facts),
            "valid_facts": len(self.valid_facts()),
            "etl_runs": len(self._etl_runs),
            "pipeline_success_rate": self.pipeline_success_rate(),
            "total_rows_loaded": self.total_rows_loaded(),
        }
