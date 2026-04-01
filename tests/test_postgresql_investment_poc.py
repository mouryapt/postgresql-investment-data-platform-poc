"""Tests for PostgreSQL Investment Data Platform POC — 90+ tests across all three modules."""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from investment_data_warehouse import (
    InvestmentDataWarehouse, DimensionTable, DimensionColumn, FactTable, EtlPipelineRun,
    ScdType, DimensionStatus, FactTableType, ReportingDomain,
)
from postgresql_platform_engineer import (
    PostgreSqlPlatformEngineer, IndexDefinition, TablePartition, RoleGrant, BackupJob,
    IndexType, PartitionStrategy, AccessRole, BackupStatus, SchemaType,
)
from financial_data_quality import (
    FinancialDataQuality, ValidationControl, ValidationCheckResult, ReconciliationReport,
    RegulatoryCheck, AuditEvent,
    ValidationCheckType, CheckSeverity, CheckOutcome, RegulatoryFramework, AuditEventType,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def warehouse():
    return InvestmentDataWarehouse("Investment DWH")


@pytest.fixture
def pg():
    return PostgreSqlPlatformEngineer("Investment PostgreSQL Platform")


@pytest.fixture
def quality():
    return FinancialDataQuality("Investment DWH")


@pytest.fixture
def dim_fund():
    return DimensionTable(
        dim_id="DIM001", name="dim_fund",
        scd_type=ScdType.TYPE2,
        description="Fund master dimension",
        status=DimensionStatus.ACTIVE,
    )


@pytest.fixture
def fact_holdings():
    return FactTable(
        fact_id="FACT001", name="fact_holdings",
        fact_type=FactTableType.SNAPSHOT,
        reporting_domain=ReportingDomain.HOLDINGS,
        description="Daily portfolio holdings snapshot",
        foreign_keys=["fund_key", "security_key", "date_key"],
        measure_columns=["market_value", "quantity", "cost_basis"],
    )


@pytest.fixture
def index():
    return IndexDefinition(
        index_id="IDX001", table_name="fact_holdings",
        columns=["fund_key", "valuation_date"],
        index_type=IndexType.BTREE, is_unique=False,
    )


@pytest.fixture
def validation_control():
    return ValidationControl(
        control_id="VC001", name="Market Value Not Null",
        table_name="fact_holdings",
        check_type=ValidationCheckType.NULL_CHECK,
        severity=CheckSeverity.CRITICAL,
        description="Market value must not be null for active holdings",
    )


# ===========================================================================
# investment_data_warehouse.py
# ===========================================================================

class TestDimensionColumn:
    def test_is_key_true(self):
        col = DimensionColumn("isin", "VARCHAR", is_natural_key=True)
        assert col.is_key() is True

    def test_is_key_false(self):
        col = DimensionColumn("fund_name", "VARCHAR")
        assert col.is_key() is False


class TestDimensionTable:
    def test_is_scd2_true(self, dim_fund):
        assert dim_fund.is_scd2() is True

    def test_is_scd2_false(self):
        dim = DimensionTable("D2", "dim_currency", ScdType.TYPE1, "Currency")
        assert dim.is_scd2() is False

    def test_is_active_true(self, dim_fund):
        assert dim_fund.is_active() is True

    def test_is_active_false(self):
        dim = DimensionTable("D3", "dim_old", ScdType.TYPE1, "Deprecated",
                             status=DimensionStatus.EXPIRED)
        assert dim.is_active() is False

    def test_add_column_and_natural_keys(self, dim_fund):
        dim_fund.add_column(DimensionColumn("fund_code", "VARCHAR", is_natural_key=True))
        dim_fund.add_column(DimensionColumn("fund_name", "VARCHAR"))
        assert "fund_code" in dim_fund.natural_keys()
        assert "fund_name" not in dim_fund.natural_keys()

    def test_scd_tracked_columns(self, dim_fund):
        dim_fund.add_column(DimensionColumn("manager_name", "VARCHAR", is_scd_tracked=True))
        dim_fund.add_column(DimensionColumn("fund_code", "VARCHAR", is_scd_tracked=False))
        assert "manager_name" in dim_fund.scd_tracked_columns()
        assert "fund_code" not in dim_fund.scd_tracked_columns()


class TestFactTable:
    def test_is_valid_true(self, fact_holdings):
        assert fact_holdings.is_valid() is True

    def test_is_valid_false_no_fks(self):
        f = FactTable("F2", "bare_fact", FactTableType.TRANSACTION,
                      ReportingDomain.RISK_ANALYTICS, "desc")
        assert f.is_valid() is False

    def test_add_foreign_key(self, fact_holdings):
        fact_holdings.add_foreign_key("currency_key")
        assert "currency_key" in fact_holdings.foreign_keys

    def test_add_foreign_key_no_duplicate(self, fact_holdings):
        fact_holdings.add_foreign_key("fund_key")
        assert fact_holdings.foreign_keys.count("fund_key") == 1

    def test_add_measure(self, fact_holdings):
        fact_holdings.add_measure("unrealised_pnl")
        assert "unrealised_pnl" in fact_holdings.measure_columns

    def test_fk_count(self, fact_holdings):
        assert fact_holdings.fk_count() == 3


class TestEtlPipelineRun:
    def test_load_success_rate(self):
        run = EtlPipelineRun("R1", "databricks_to_pg", "delta_lake", "fact_holdings",
                             rows_extracted=10000)
        run.complete(9950, 50)
        assert run.load_success_rate() == 99.5

    def test_rejection_rate(self):
        run = EtlPipelineRun("R2", "pipe", "src", "tgt", rows_extracted=1000)
        run.complete(950, 50)
        assert run.rejection_rate() == 5.0

    def test_load_success_rate_zero_extracted(self):
        run = EtlPipelineRun("R3", "pipe", "src", "tgt")
        assert run.load_success_rate() == 0.0

    def test_complete_sets_succeeded(self):
        run = EtlPipelineRun("R4", "pipe", "src", "tgt", rows_extracted=500)
        run.complete(490, 10)
        assert run.succeeded is True


class TestInvestmentDataWarehouse:
    def test_register_and_get_dimension(self, warehouse, dim_fund):
        warehouse.register_dimension(dim_fund)
        assert warehouse.get_dimension("DIM001") is dim_fund

    def test_get_dimension_missing(self, warehouse):
        assert warehouse.get_dimension("MISSING") is None

    def test_scd2_dimensions(self, warehouse, dim_fund):
        warehouse.register_dimension(dim_fund)
        type1 = DimensionTable("D4", "dim_currency", ScdType.TYPE1, "Currency")
        warehouse.register_dimension(type1)
        assert len(warehouse.scd2_dimensions()) == 1

    def test_active_dimensions(self, warehouse, dim_fund):
        warehouse.register_dimension(dim_fund)
        expired = DimensionTable("D5", "dim_old", ScdType.TYPE1, "Expired",
                                  status=DimensionStatus.EXPIRED)
        warehouse.register_dimension(expired)
        assert len(warehouse.active_dimensions()) == 1

    def test_register_and_get_fact(self, warehouse, fact_holdings):
        warehouse.register_fact(fact_holdings)
        assert warehouse.get_fact("FACT001") is fact_holdings

    def test_facts_for_domain(self, warehouse, fact_holdings):
        warehouse.register_fact(fact_holdings)
        risk_fact = FactTable("F3", "fact_risk", FactTableType.SNAPSHOT,
                              ReportingDomain.RISK_ANALYTICS, "desc",
                              foreign_keys=["fk1"], measure_columns=["var"])
        warehouse.register_fact(risk_fact)
        holdings_facts = warehouse.facts_for_domain(ReportingDomain.HOLDINGS)
        assert len(holdings_facts) == 1

    def test_valid_facts(self, warehouse, fact_holdings):
        warehouse.register_fact(fact_holdings)
        invalid = FactTable("F4", "bare", FactTableType.TRANSACTION,
                            ReportingDomain.REGULATORY_DISCLOSURE, "desc")
        warehouse.register_fact(invalid)
        assert len(warehouse.valid_facts()) == 1

    def test_pipeline_success_rate(self, warehouse):
        r1 = EtlPipelineRun("R5", "p1", "src", "tgt", rows_extracted=1000)
        r1.complete(1000, 0)
        r2 = EtlPipelineRun("R6", "p2", "src", "tgt", rows_extracted=500)
        warehouse.record_etl_run(r1)
        warehouse.record_etl_run(r2)
        assert warehouse.pipeline_success_rate() == 50.0

    def test_total_rows_loaded(self, warehouse):
        r1 = EtlPipelineRun("R7", "p1", "src", "tgt", rows_extracted=5000)
        r1.complete(4900, 100)
        r2 = EtlPipelineRun("R8", "p2", "src", "tgt", rows_extracted=3000)
        r2.complete(2980, 20)
        warehouse.record_etl_run(r1)
        warehouse.record_etl_run(r2)
        assert warehouse.total_rows_loaded() == 7880

    def test_warehouse_summary_keys(self, warehouse):
        summary = warehouse.warehouse_summary()
        assert "warehouse" in summary
        assert "scd2_dimensions" in summary
        assert "pipeline_success_rate" in summary


# ===========================================================================
# postgresql_platform_engineer.py
# ===========================================================================

class TestIndexDefinition:
    def test_is_composite_true(self, index):
        assert index.is_composite() is True

    def test_is_composite_false(self):
        idx = IndexDefinition("IDX002", "dim_fund", ["fund_key"], IndexType.BTREE)
        assert idx.is_composite() is False

    def test_is_partial_index_true(self):
        idx = IndexDefinition("IDX003", "fact_holdings", ["fund_key"],
                              IndexType.PARTIAL, partial_condition="WHERE active = true")
        assert idx.is_partial_index() is True

    def test_is_partial_index_false(self, index):
        assert index.is_partial_index() is False

    def test_column_count(self, index):
        assert index.column_count() == 2


class TestTablePartition:
    def test_is_partitioned_true(self):
        p = TablePartition("P1", "fact_holdings", PartitionStrategy.RANGE,
                           "valuation_date", partition_count=12)
        assert p.is_partitioned() is True

    def test_is_partitioned_false(self):
        p = TablePartition("P2", "small_table", PartitionStrategy.NONE, "")
        assert p.is_partitioned() is False

    def test_estimated_partitions(self):
        p = TablePartition("P3", "fact_perf", PartitionStrategy.RANGE, "date", partition_count=24)
        assert p.estimated_partitions() == 24


class TestRoleGrant:
    def test_is_read_only_true(self):
        g = RoleGrant("G1", AccessRole.READ_ONLY, "warehouse", None, "analyst_role")
        assert g.is_read_only() is True

    def test_is_privileged_true(self):
        g = RoleGrant("G2", AccessRole.SCHEMA_OWNER, "warehouse", None, "de_role")
        assert g.is_privileged() is True

    def test_is_privileged_false(self):
        g = RoleGrant("G3", AccessRole.READ_WRITE, "staging", None, "etl_role")
        assert g.is_privileged() is False

    def test_is_table_level_true(self):
        g = RoleGrant("G4", AccessRole.READ_ONLY, "warehouse", "fact_holdings", "analyst_role")
        assert g.is_table_level() is True

    def test_is_table_level_false(self):
        g = RoleGrant("G5", AccessRole.READ_ONLY, "warehouse", None, "analyst_role")
        assert g.is_table_level() is False


class TestBackupJob:
    def test_complete(self):
        job = BackupJob("B1", "warehouse")
        job.complete(1024.5)
        assert job.is_completed() is True
        assert job.size_mb == 1024.5

    def test_fail(self):
        job = BackupJob("B2", "staging")
        job.fail("Disk full")
        assert job.is_failed() is True
        assert job.error_message == "Disk full"

    def test_initial_status_scheduled(self):
        job = BackupJob("B3", "audit")
        assert job.status == BackupStatus.SCHEDULED


class TestPostgreSqlPlatformEngineer:
    def test_register_and_get_schema(self, pg):
        pg.register_schema("warehouse", SchemaType.WAREHOUSE)
        assert pg.get_schema_type("warehouse") == SchemaType.WAREHOUSE

    def test_schemas_of_type(self, pg):
        pg.register_schema("warehouse", SchemaType.WAREHOUSE)
        pg.register_schema("staging", SchemaType.STAGING)
        pg.register_schema("reporting", SchemaType.REPORTING)
        warehouse_schemas = pg.schemas_of_type(SchemaType.WAREHOUSE)
        assert "warehouse" in warehouse_schemas
        assert len(warehouse_schemas) == 1

    def test_add_and_get_index(self, pg, index):
        pg.add_index(index)
        assert pg.get_index("IDX001") is index

    def test_indexes_for_table(self, pg, index):
        pg.add_index(index)
        other = IndexDefinition("IDX004", "dim_fund", ["fund_key"], IndexType.BTREE)
        pg.add_index(other)
        holdings_indexes = pg.indexes_for_table("fact_holdings")
        assert len(holdings_indexes) == 1

    def test_unique_indexes(self, pg):
        unique = IndexDefinition("IDX005", "dim_fund", ["isin"], IndexType.BTREE, is_unique=True)
        non_unique = IndexDefinition("IDX006", "fact_holdings", ["fund_key"], IndexType.BTREE)
        pg.add_index(unique)
        pg.add_index(non_unique)
        assert len(pg.unique_indexes()) == 1

    def test_composite_indexes(self, pg, index):
        pg.add_index(index)
        single = IndexDefinition("IDX007", "dim_security", ["isin"], IndexType.BTREE)
        pg.add_index(single)
        assert len(pg.composite_indexes()) == 1

    def test_add_partition_and_partitioned_tables(self, pg):
        part = TablePartition("P4", "fact_holdings", PartitionStrategy.RANGE,
                              "valuation_date", 12)
        none_part = TablePartition("P5", "dim_fund", PartitionStrategy.NONE, "")
        pg.add_partition(part)
        pg.add_partition(none_part)
        assert len(pg.partitioned_tables()) == 1

    def test_add_grant_and_privileged(self, pg):
        owner = RoleGrant("G6", AccessRole.SCHEMA_OWNER, "warehouse", None, "de_team")
        reader = RoleGrant("G7", AccessRole.READ_ONLY, "warehouse", None, "analyst_team")
        pg.add_grant(owner)
        pg.add_grant(reader)
        assert len(pg.privileged_grants()) == 1

    def test_grants_for_schema(self, pg):
        g1 = RoleGrant("G8", AccessRole.READ_ONLY, "warehouse", None, "a")
        g2 = RoleGrant("G9", AccessRole.READ_ONLY, "staging", None, "b")
        pg.add_grant(g1)
        pg.add_grant(g2)
        assert len(pg.grants_for_schema("warehouse")) == 1

    def test_backup_success_rate(self, pg):
        b1 = BackupJob("B4", "warehouse")
        b1.complete(500.0)
        b2 = BackupJob("B5", "staging")
        b2.fail("Timeout")
        pg.schedule_backup(b1)
        pg.schedule_backup(b2)
        assert pg.backup_success_rate() == 50.0

    def test_platform_summary_keys(self, pg):
        summary = pg.platform_summary()
        assert "platform" in summary
        assert "unique_indexes" in summary
        assert "backup_success_rate" in summary


# ===========================================================================
# financial_data_quality.py
# ===========================================================================

class TestValidationControl:
    def test_is_mandatory_true(self, validation_control):
        assert validation_control.is_mandatory() is True

    def test_is_critical_true(self, validation_control):
        assert validation_control.is_critical() is True

    def test_is_critical_false(self):
        vc = ValidationControl("VC002", "Low Check", "dim_fund",
                               ValidationCheckType.FRESHNESS, CheckSeverity.LOW, "desc")
        assert vc.is_critical() is False


class TestValidationCheckResult:
    def test_failure_rate_pct(self):
        r = ValidationCheckResult("VCR001", "VC001", "fact_holdings",
                                  CheckOutcome.FAIL, rows_checked=5000, rows_failed=100)
        assert r.failure_rate_pct() == 2.0

    def test_failure_rate_zero_rows(self):
        r = ValidationCheckResult("VCR002", "VC001", "fact_holdings", CheckOutcome.PASS)
        assert r.failure_rate_pct() == 0.0

    def test_passed_true(self):
        r = ValidationCheckResult("VCR003", "VC001", "tbl", CheckOutcome.PASS)
        assert r.passed() is True

    def test_failed_true(self):
        r = ValidationCheckResult("VCR004", "VC001", "tbl", CheckOutcome.FAIL)
        assert r.failed() is True


class TestReconciliationReport:
    def test_variance(self):
        rpt = ReconciliationReport("RPT001", "bloomberg", "dim_pricing", 1_000_000.0, 999_500.0)
        assert rpt.variance() == 500.0

    def test_variance_pct(self):
        rpt = ReconciliationReport("RPT002", "custodian", "fact_holdings", 100_000.0, 99_900.0)
        assert rpt.variance_pct() == 0.1

    def test_is_reconciled_within_tolerance(self):
        rpt = ReconciliationReport("RPT003", "src", "tgt", 1_000_000.0, 999_990.0, tolerance_pct=0.01)
        assert rpt.is_reconciled() is True

    def test_is_reconciled_exceeds_tolerance(self):
        rpt = ReconciliationReport("RPT004", "src", "tgt", 1_000_000.0, 990_000.0, tolerance_pct=0.5)
        assert rpt.is_reconciled() is False

    def test_variance_pct_zero_source(self):
        rpt = ReconciliationReport("RPT005", "src", "tgt", 0, 0)
        assert rpt.variance_pct() == 0.0


class TestRegulatoryCheck:
    def test_mark_compliant(self):
        chk = RegulatoryCheck("RC001", RegulatoryFramework.FCA, "FCA Data Retention",
                              "7-year data retention for regulated instruments")
        chk.mark_compliant()
        assert chk.is_compliant() is True

    def test_mark_breach(self):
        chk = RegulatoryCheck("RC002", RegulatoryFramework.TPR, "TPR Reporting",
                              "Quarterly TPR reporting requirement")
        chk.mark_breach("Report not submitted within 30-day window")
        assert chk.is_breach() is True
        assert chk.breach_detail is not None

    def test_initial_outcome_skipped(self):
        chk = RegulatoryCheck("RC003", RegulatoryFramework.MIFID2, "MiFID2 Best Ex",
                              "Best execution reporting")
        assert chk.outcome == CheckOutcome.SKIPPED


class TestAuditEvent:
    def test_is_high_severity_true(self):
        evt = AuditEvent("E1", AuditEventType.REGULATORY_BREACH, "fca_check",
                         "FCA threshold breached", "system", CheckSeverity.CRITICAL)
        assert evt.is_high_severity() is True

    def test_is_high_severity_false(self):
        evt = AuditEvent("E2", AuditEventType.DATA_LOAD, "etl",
                         "Daily load completed", "etl_user", CheckSeverity.LOW)
        assert evt.is_high_severity() is False

    def test_is_regulatory_event_true(self):
        evt = AuditEvent("E3", AuditEventType.REGULATORY_BREACH, "tpr_check",
                         "TPR breach detected", "system")
        assert evt.is_regulatory_event() is True

    def test_is_regulatory_event_false(self):
        evt = AuditEvent("E4", AuditEventType.DATA_LOAD, "etl", "Load complete", "user")
        assert evt.is_regulatory_event() is False


class TestFinancialDataQuality:
    def test_register_and_get_control(self, quality, validation_control):
        quality.register_control(validation_control)
        assert quality.get_control("VC001") is validation_control

    def test_mandatory_controls(self, quality, validation_control):
        quality.register_control(validation_control)
        opt = ValidationControl("VC003", "Optional", "dim_fund",
                                ValidationCheckType.FRESHNESS, CheckSeverity.LOW, "d", mandatory=False)
        quality.register_control(opt)
        assert len(quality.mandatory_controls()) == 1

    def test_critical_controls(self, quality, validation_control):
        quality.register_control(validation_control)
        medium = ValidationControl("VC004", "Medium", "dim_security",
                                   ValidationCheckType.RANGE_CHECK, CheckSeverity.MEDIUM, "d")
        quality.register_control(medium)
        assert len(quality.critical_controls()) == 1

    def test_controls_for_table(self, quality, validation_control):
        quality.register_control(validation_control)
        other = ValidationControl("VC005", "Other", "dim_fund",
                                  ValidationCheckType.NULL_CHECK, CheckSeverity.HIGH, "d")
        quality.register_control(other)
        assert len(quality.controls_for_table("fact_holdings")) == 1

    def test_failed_and_passed_results(self, quality):
        r1 = ValidationCheckResult("VCR005", "VC001", "tbl", CheckOutcome.PASS)
        r2 = ValidationCheckResult("VCR006", "VC002", "tbl", CheckOutcome.FAIL)
        quality.record_result(r1)
        quality.record_result(r2)
        assert len(quality.passed_results()) == 1
        assert len(quality.failed_results()) == 1

    def test_overall_pass_rate(self, quality):
        quality.record_result(ValidationCheckResult("VCR007", "V1", "t", CheckOutcome.PASS))
        quality.record_result(ValidationCheckResult("VCR008", "V2", "t", CheckOutcome.PASS))
        quality.record_result(ValidationCheckResult("VCR009", "V3", "t", CheckOutcome.FAIL))
        assert quality.overall_pass_rate() == round(2/3 * 100, 1)

    def test_add_reconciliation_unreconciled(self, quality):
        ok = ReconciliationReport("RPT006", "bloomberg", "fact_holdings",
                                  1_000_000.0, 999_999.0, tolerance_pct=0.01)
        bad = ReconciliationReport("RPT007", "custodian", "fact_perf",
                                   500_000.0, 490_000.0, tolerance_pct=0.5)
        quality.add_reconciliation(ok)
        quality.add_reconciliation(bad)
        assert len(quality.unreconciled_reports()) == 1

    def test_register_regulatory_check_and_breached(self, quality):
        chk = RegulatoryCheck("RC004", RegulatoryFramework.FCA, "Rule", "desc")
        chk.mark_breach("Missed deadline")
        quality.register_regulatory_check(chk)
        assert len(quality.breached_checks()) == 1

    def test_checks_by_framework(self, quality):
        fca = RegulatoryCheck("RC005", RegulatoryFramework.FCA, "FCA Rule", "desc")
        tpr = RegulatoryCheck("RC006", RegulatoryFramework.TPR, "TPR Rule", "desc")
        quality.register_regulatory_check(fca)
        quality.register_regulatory_check(tpr)
        assert len(quality.checks_by_framework(RegulatoryFramework.FCA)) == 1

    def test_is_fully_compliant_true(self, quality):
        chk = RegulatoryCheck("RC007", RegulatoryFramework.FCA, "Rule", "desc")
        chk.mark_compliant()
        quality.register_regulatory_check(chk)
        assert quality.is_fully_compliant() is True

    def test_is_fully_compliant_false(self, quality):
        chk = RegulatoryCheck("RC008", RegulatoryFramework.MIFID2, "Rule", "desc")
        chk.mark_breach("Breach")
        quality.register_regulatory_check(chk)
        assert quality.is_fully_compliant() is False

    def test_is_fully_compliant_no_checks(self, quality):
        assert quality.is_fully_compliant() is False

    def test_audit_trail_high_severity(self, quality):
        e1 = AuditEvent("E5", AuditEventType.REGULATORY_BREACH, "fca",
                        "FCA breach", "sys", CheckSeverity.CRITICAL)
        e2 = AuditEvent("E6", AuditEventType.DATA_LOAD, "etl",
                        "Load done", "user", CheckSeverity.LOW)
        quality.log_audit_event(e1)
        quality.log_audit_event(e2)
        assert len(quality.high_severity_events()) == 1

    def test_regulatory_audit_events(self, quality):
        e = AuditEvent("E7", AuditEventType.REGULATORY_BREACH, "tpr", "TPR breach", "sys")
        quality.log_audit_event(e)
        assert len(quality.regulatory_audit_events()) == 1

    def test_quality_summary_keys(self, quality):
        summary = quality.quality_summary()
        assert "platform" in summary
        assert "mandatory_controls" in summary
        assert "regulatory_breaches" in summary
        assert "high_severity_audit_events" in summary
