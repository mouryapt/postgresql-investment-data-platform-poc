"""Tests for PostgreSQL investment data quality rules and FCA/TPR compliance framework."""
import pytest
from quality.compliance_framework import (
    ComplianceRegulation,
    ComplianceRequirement,
    DataQualityReport,
    DataQualityRule,
    FCAComplianceFramework,
    QualityRuleType,
    ViolationSeverity,
)


@pytest.fixture
def framework():
    return FCAComplianceFramework("Investment Data Platform")


@pytest.fixture
def null_rule():
    return DataQualityRule("DQ-001", "NAV Not Null", QualityRuleType.NULL_CHECK, "nav",
                           severity=ViolationSeverity.CRITICAL)


@pytest.fixture
def range_rule():
    return DataQualityRule("DQ-002", "Return Range", QualityRuleType.RANGE_CHECK, "return_pct",
                           parameters={"min": -100, "max": 500})


@pytest.fixture
def reconciliation_rule():
    return DataQualityRule("DQ-003", "NAV Reconciliation", QualityRuleType.RECONCILIATION, "nav",
                           parameters={"source_count": 1000, "tolerance_pct": 1.0},
                           severity=ViolationSeverity.CRITICAL)


@pytest.fixture
def freshness_rule():
    return DataQualityRule("DQ-004", "Data Freshness", QualityRuleType.FRESHNESS, "last_updated",
                           parameters={"max_age_hours": 24})


@pytest.fixture
def fca_req():
    return ComplianceRequirement("FCA-001", ComplianceRegulation.FCA,
                                 "Transaction data must be retained for 7 years", is_mandatory=True)


@pytest.fixture
def tpr_req():
    return ComplianceRequirement("TPR-001", ComplianceRegulation.TPR,
                                 "Pension fund valuations must be reported quarterly", is_mandatory=True)


@pytest.fixture
def gdpr_req():
    return ComplianceRequirement("GDPR-001", ComplianceRegulation.GDPR,
                                 "PII fields must be masked in analytics tables", is_mandatory=False)


# DataQualityRule tests

def test_null_check_passes(null_rule):
    assert null_rule.evaluate(1250000.0) is None


def test_null_check_fails(null_rule):
    v = null_rule.evaluate(None)
    assert v is not None
    assert v.severity == ViolationSeverity.CRITICAL


def test_range_check_passes(range_rule):
    assert range_rule.evaluate(12.5) is None


def test_range_check_fails_below(range_rule):
    v = range_rule.evaluate(-101)
    assert v is not None


def test_range_check_fails_above(range_rule):
    v = range_rule.evaluate(501)
    assert v is not None


def test_range_check_boundary_passes(range_rule):
    assert range_rule.evaluate(-100) is None
    assert range_rule.evaluate(500) is None


def test_reconciliation_passes_within_tolerance(reconciliation_rule):
    assert reconciliation_rule.evaluate(995) is None  # 0.5% variance


def test_reconciliation_fails_exceeds_tolerance(reconciliation_rule):
    v = reconciliation_rule.evaluate(970)  # 3% variance
    assert v is not None
    assert v.severity == ViolationSeverity.CRITICAL


def test_freshness_passes(freshness_rule):
    assert freshness_rule.evaluate(12) is None


def test_freshness_fails_stale(freshness_rule):
    v = freshness_rule.evaluate(36)
    assert v is not None


# DataQualityReport tests

def test_report_add_violation(null_rule):
    report = DataQualityReport("fact_performance")
    v = null_rule.evaluate(None)
    report.add_violation(v)
    assert report.total_violations == 1


def test_report_has_critical_violations(null_rule):
    report = DataQualityReport("fact_performance")
    v = null_rule.evaluate(None)
    report.add_violation(v)
    assert report.has_critical_violations


def test_report_no_critical_violations():
    report = DataQualityReport("fact_performance")
    assert not report.has_critical_violations


def test_report_violations_by_severity(null_rule, freshness_rule):
    report = DataQualityReport("fact_performance")
    report.add_violation(null_rule.evaluate(None))
    v_warning = freshness_rule.evaluate(36)
    v_warning.severity = ViolationSeverity.WARNING
    report.add_violation(v_warning)
    assert len(report.get_violations_by_severity(ViolationSeverity.CRITICAL)) == 1
    assert len(report.get_violations_by_severity(ViolationSeverity.WARNING)) == 1


def test_report_summary(null_rule):
    report = DataQualityReport("fact_performance")
    report.record_rule_run()
    report.record_rule_run()
    report.add_violation(null_rule.evaluate(None))
    s = report.get_report_summary()
    assert s["rules_run"] == 2
    assert s["total_violations"] == 1
    assert s["critical"] == 1
    assert s["passed"] == 1


# ComplianceRequirement tests

def test_requirement_not_met_by_default(fca_req):
    assert not fca_req.is_met


def test_requirement_mark_met(fca_req):
    fca_req.mark_met()
    assert fca_req.is_met


def test_requirement_mark_unmet(fca_req):
    fca_req.mark_met()
    fca_req.mark_unmet()
    assert not fca_req.is_met


# FCAComplianceFramework tests

def test_framework_add_and_get_requirement(framework, fca_req):
    framework.add_requirement(fca_req)
    assert framework.get_requirement("FCA-001") is not None


def test_framework_get_unknown_returns_none(framework):
    assert framework.get_requirement("UNKNOWN") is None


def test_framework_get_by_regulation(framework, fca_req, tpr_req, gdpr_req):
    framework.add_requirement(fca_req)
    framework.add_requirement(tpr_req)
    framework.add_requirement(gdpr_req)
    fca_reqs = framework.get_requirements_by_regulation(ComplianceRegulation.FCA)
    assert len(fca_reqs) == 1


def test_framework_unmet_requirements(framework, fca_req, tpr_req):
    framework.add_requirement(fca_req)
    framework.add_requirement(tpr_req)
    fca_req.mark_met()
    unmet = framework.get_unmet_requirements()
    assert len(unmet) == 1


def test_framework_mandatory_unmet(framework, fca_req, gdpr_req):
    framework.add_requirement(fca_req)
    framework.add_requirement(gdpr_req)
    mandatory_unmet = framework.get_mandatory_unmet()
    assert len(mandatory_unmet) == 1  # gdpr is not mandatory


def test_framework_not_compliant_with_unmet(framework, fca_req):
    framework.add_requirement(fca_req)
    assert not framework.is_compliant()


def test_framework_compliant_when_all_mandatory_met(framework, fca_req, gdpr_req):
    framework.add_requirement(fca_req)
    framework.add_requirement(gdpr_req)
    fca_req.mark_met()
    assert framework.is_compliant()  # gdpr not mandatory, so ok


def test_framework_compliance_summary(framework, fca_req, tpr_req):
    framework.add_requirement(fca_req)
    framework.add_requirement(tpr_req)
    fca_req.mark_met()
    s = framework.get_compliance_summary()
    assert s["total_requirements"] == 2
    assert s["met"] == 1
    assert s["unmet"] == 1
    assert s["mandatory_unmet"] == 1
    assert not s["is_compliant"]
