# PostgreSQL Investment Data Platform POC

Python proof-of-concept demonstrating a PostgreSQL-based investment data warehouse with dimensional modelling, platform engineering, and financial-grade data quality — built for a Senior AWS Data Engineer role in regulated financial services.

## What This Demonstrates

- **Investment Data Warehouse** — dimensional modelling (SCD Type 1/2/3), star schema fact and dimension management, ETL pipeline run tracking, reporting domain organisation
- **PostgreSQL Platform Engineering** — schema registry, index strategy (B-tree, partial, composite), table partitioning, RBAC access controls, backup job management
- **Financial Data Quality** — validation control engine, FCA/TPR regulatory compliance checks, portfolio reconciliation with tolerance thresholds, and full audit trail

## Modules

### `investment_data_warehouse.py`
- `InvestmentDataWarehouse` — dimension/fact registry, SCD2 tracking, ETL run history
- `DimensionTable` — TYPE1/TYPE2/TYPE3 SCD; natural key management; ACTIVE/EXPIRED lifecycle
- `FactTable` — 5 reporting domains (PORTFOLIO_VALUATION, PERFORMANCE_ATTRIBUTION, RISK_ANALYTICS, REGULATORY_DISCLOSURE, HOLDINGS)
- `EtlPipelineRun` — row-level load tracking; Databricks-to-PostgreSQL migration pattern

### `postgresql_platform_engineer.py`
- `PostgreSqlPlatformEngineer` — schema registry, index/partition/grant/backup management
- `IndexDefinition` — BTREE/HASH/GIN/BRIN/PARTIAL index types; composite and partial index detection
- `TablePartition` — RANGE/LIST/HASH strategies
- `RoleGrant` — READ_ONLY/READ_WRITE/SCHEMA_OWNER/SUPERUSER; schema and table-level grants
- `BackupJob` — SCHEDULED -> COMPLETED/FAILED lifecycle with backup success rate

### `financial_data_quality.py`
- `FinancialDataQuality` — validation engine, reconciliation, regulatory checks, audit trail
- `ValidationControl` — 6 check types; CRITICAL/HIGH/MEDIUM/LOW severity
- `ReconciliationReport` — financial value reconciliation with configurable tolerance (e.g. 0.01%)
- `RegulatoryCheck` — FCA/TPR/MIFID2/GDPR compliance; breach detection
- `AuditEvent` — DATA_LOAD/SCHEMA_CHANGE/REGULATORY_BREACH event types

## Running Tests

```bash
pip install pytest
pytest tests/test_postgresql_investment_poc.py -v
```

**89 tests — all passing.**

## Requirements

- Python 3.10+
- `pytest` (tests only)
