"""Financial data quality — validation controls, regulatory compliance (FCA/TPR), reconciliation, audit trail."""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class ValidationCheckType(Enum):
    NULL_CHECK = "null_check"
    RANGE_CHECK = "range_check"
    REFERENTIAL_INTEGRITY = "referential_integrity"
    UNIQUENESS = "uniqueness"
    FRESHNESS = "freshness"
    RECONCILIATION = "reconciliation"


class CheckSeverity(Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class CheckOutcome(Enum):
    PASS = "pass"
    FAIL = "fail"
    WARN = "warn"
    SKIPPED = "skipped"


class RegulatoryFramework(Enum):
    FCA = "fca"
    TPR = "tpr"
    MIFID2 = "mifid2"
    GDPR = "gdpr"


class AuditEventType(Enum):
    DATA_LOAD = "data_load"
    SCHEMA_CHANGE = "schema_change"
    ACCESS_GRANT = "access_grant"
    VALIDATION_FAILURE = "validation_failure"
    REGULATORY_BREACH = "regulatory_breach"


@dataclass
class ValidationControl:
    control_id: str
    name: str
    table_name: str
    check_type: ValidationCheckType
    severity: CheckSeverity
    description: str
    mandatory: bool = True

    def is_mandatory(self) -> bool:
        return self.mandatory

    def is_critical(self) -> bool:
        return self.severity == CheckSeverity.CRITICAL


@dataclass
class ValidationCheckResult:
    result_id: str
    control_id: str
    table_name: str
    outcome: CheckOutcome
    rows_checked: int = 0
    rows_failed: int = 0
    detail: Optional[str] = None

    def failure_rate_pct(self) -> float:
        if self.rows_checked == 0:
            return 0.0
        return round(self.rows_failed / self.rows_checked * 100, 2)

    def passed(self) -> bool:
        return self.outcome == CheckOutcome.PASS

    def failed(self) -> bool:
        return self.outcome == CheckOutcome.FAIL


@dataclass
class ReconciliationReport:
    report_id: str
    source_system: str
    target_table: str
    source_total: float
    target_total: float
    tolerance_pct: float = 0.01

    def variance(self) -> float:
        return abs(self.source_total - self.target_total)

    def variance_pct(self) -> float:
        if self.source_total == 0:
            return 0.0
        return round(self.variance() / abs(self.source_total) * 100, 4)

    def is_reconciled(self) -> bool:
        return self.variance_pct() <= self.tolerance_pct


@dataclass
class RegulatoryCheck:
    check_id: str
    framework: RegulatoryFramework
    rule_name: str
    description: str
    outcome: CheckOutcome = CheckOutcome.SKIPPED
    breach_detail: Optional[str] = None

    def is_compliant(self) -> bool:
        return self.outcome == CheckOutcome.PASS

    def is_breach(self) -> bool:
        return self.outcome == CheckOutcome.FAIL

    def mark_compliant(self) -> None:
        self.outcome = CheckOutcome.PASS
        self.breach_detail = None

    def mark_breach(self, detail: str) -> None:
        self.outcome = CheckOutcome.FAIL
        self.breach_detail = detail


@dataclass
class AuditEvent:
    event_id: str
    event_type: AuditEventType
    source: str
    description: str
    user: str
    severity: CheckSeverity = CheckSeverity.LOW

    def is_high_severity(self) -> bool:
        return self.severity in (CheckSeverity.CRITICAL, CheckSeverity.HIGH)

    def is_regulatory_event(self) -> bool:
        return self.event_type == AuditEventType.REGULATORY_BREACH


class FinancialDataQuality:
    """Financial data quality framework: validation controls, regulatory checks, reconciliation reports, audit trail."""

    def __init__(self, platform_name: str):
        self.platform_name = platform_name
        self._controls: dict[str, ValidationControl] = {}
        self._results: dict[str, ValidationCheckResult] = {}
        self._reconciliations: dict[str, ReconciliationReport] = {}
        self._regulatory_checks: dict[str, RegulatoryCheck] = {}
        self._audit_trail: list[AuditEvent] = []

    def register_control(self, control: ValidationControl) -> None:
        self._controls[control.control_id] = control

    def get_control(self, control_id: str) -> Optional[ValidationControl]:
        return self._controls.get(control_id)

    def mandatory_controls(self) -> list[ValidationControl]:
        return [c for c in self._controls.values() if c.is_mandatory()]

    def critical_controls(self) -> list[ValidationControl]:
        return [c for c in self._controls.values() if c.is_critical()]

    def controls_for_table(self, table_name: str) -> list[ValidationControl]:
        return [c for c in self._controls.values() if c.table_name == table_name]

    def record_result(self, result: ValidationCheckResult) -> None:
        self._results[result.result_id] = result

    def get_result(self, result_id: str) -> Optional[ValidationCheckResult]:
        return self._results.get(result_id)

    def failed_results(self) -> list[ValidationCheckResult]:
        return [r for r in self._results.values() if r.failed()]

    def passed_results(self) -> list[ValidationCheckResult]:
        return [r for r in self._results.values() if r.passed()]

    def overall_pass_rate(self) -> float:
        if not self._results:
            return 0.0
        return round(len(self.passed_results()) / len(self._results) * 100, 1)

    def add_reconciliation(self, report: ReconciliationReport) -> None:
        self._reconciliations[report.report_id] = report

    def get_reconciliation(self, report_id: str) -> Optional[ReconciliationReport]:
        return self._reconciliations.get(report_id)

    def unreconciled_reports(self) -> list[ReconciliationReport]:
        return [r for r in self._reconciliations.values() if not r.is_reconciled()]

    def register_regulatory_check(self, check: RegulatoryCheck) -> None:
        self._regulatory_checks[check.check_id] = check

    def get_regulatory_check(self, check_id: str) -> Optional[RegulatoryCheck]:
        return self._regulatory_checks.get(check_id)

    def breached_checks(self) -> list[RegulatoryCheck]:
        return [c for c in self._regulatory_checks.values() if c.is_breach()]

    def checks_by_framework(self, framework: RegulatoryFramework) -> list[RegulatoryCheck]:
        return [c for c in self._regulatory_checks.values() if c.framework == framework]

    def is_fully_compliant(self) -> bool:
        if not self._regulatory_checks:
            return False
        return all(c.is_compliant() for c in self._regulatory_checks.values())

    def log_audit_event(self, event: AuditEvent) -> None:
        self._audit_trail.append(event)

    def high_severity_events(self) -> list[AuditEvent]:
        return [e for e in self._audit_trail if e.is_high_severity()]

    def regulatory_audit_events(self) -> list[AuditEvent]:
        return [e for e in self._audit_trail if e.is_regulatory_event()]

    def quality_summary(self) -> dict:
        return {
            "platform": self.platform_name,
            "validation_controls": len(self._controls),
            "mandatory_controls": len(self.mandatory_controls()),
            "critical_controls": len(self.critical_controls()),
            "validation_results": len(self._results),
            "failed_results": len(self.failed_results()),
            "overall_pass_rate": self.overall_pass_rate(),
            "unreconciled_reports": len(self.unreconciled_reports()),
            "regulatory_breaches": len(self.breached_checks()),
            "high_severity_audit_events": len(self.high_severity_events()),
        }
