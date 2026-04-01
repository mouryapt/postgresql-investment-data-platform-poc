"""PostgreSQL investment data platform — data quality and FCA/TPR compliance framework."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class QualityRuleType(Enum):
    NULL_CHECK = "NullCheck"
    RANGE_CHECK = "RangeCheck"
    RECONCILIATION = "Reconciliation"
    REFERENTIAL = "Referential"
    FRESHNESS = "Freshness"


class ComplianceRegulation(Enum):
    FCA = "FCA"
    TPR = "TPR"
    GDPR = "GDPR"
    MIFID2 = "MiFID2"


class ViolationSeverity(Enum):
    INFO = "Info"
    WARNING = "Warning"
    CRITICAL = "Critical"


@dataclass
class QualityViolation:
    """A data quality rule violation with severity and description."""

    rule_id: str
    column_name: str
    severity: ViolationSeverity
    description: str
    row_count_affected: int = 0


@dataclass
class DataQualityRule:
    """Investment data quality rule with evaluation logic."""

    rule_id: str
    rule_name: str
    rule_type: QualityRuleType
    column_name: str
    parameters: dict = field(default_factory=dict)
    severity: ViolationSeverity = ViolationSeverity.WARNING

    def evaluate(self, value) -> Optional[QualityViolation]:
        if self.rule_type == QualityRuleType.NULL_CHECK:
            if value is None:
                return QualityViolation(self.rule_id, self.column_name, self.severity,
                                        f"NULL value in required column '{self.column_name}'")
        elif self.rule_type == QualityRuleType.RANGE_CHECK:
            min_val = self.parameters.get("min")
            max_val = self.parameters.get("max")
            if min_val is not None and value is not None and value < min_val:
                return QualityViolation(self.rule_id, self.column_name, self.severity,
                                        f"Value {value} below minimum {min_val}")
            if max_val is not None and value is not None and value > max_val:
                return QualityViolation(self.rule_id, self.column_name, self.severity,
                                        f"Value {value} above maximum {max_val}")
        elif self.rule_type == QualityRuleType.RECONCILIATION:
            threshold_pct = self.parameters.get("tolerance_pct", 0.0)
            source = self.parameters.get("source_count", 0)
            if source > 0 and value is not None:
                diff_pct = abs(value - source) / source * 100
                if diff_pct > threshold_pct:
                    return QualityViolation(self.rule_id, self.column_name, self.severity,
                                            f"Reconciliation failed: {diff_pct:.1f}% variance exceeds {threshold_pct}%")
        elif self.rule_type == QualityRuleType.FRESHNESS:
            max_age_hours = self.parameters.get("max_age_hours", 24)
            if value is not None and value > max_age_hours:
                return QualityViolation(self.rule_id, self.column_name, self.severity,
                                        f"Data age {value}h exceeds freshness limit {max_age_hours}h")
        return None


@dataclass
class ComplianceRequirement:
    """A single FCA/TPR/GDPR compliance requirement."""

    requirement_id: str
    regulation: ComplianceRegulation
    description: str
    is_mandatory: bool = True
    is_met: bool = False

    def mark_met(self) -> None:
        self.is_met = True

    def mark_unmet(self) -> None:
        self.is_met = False


class DataQualityReport:
    """Aggregated data quality report for a PostgreSQL investment data table."""

    def __init__(self, table_name: str):
        self.table_name = table_name
        self._violations: list[QualityViolation] = []
        self._rules_run: int = 0

    def add_violation(self, violation: QualityViolation) -> None:
        self._violations.append(violation)

    def record_rule_run(self) -> None:
        self._rules_run += 1

    def get_violations_by_severity(self, severity: ViolationSeverity) -> list[QualityViolation]:
        return [v for v in self._violations if v.severity == severity]

    @property
    def has_critical_violations(self) -> bool:
        return len(self.get_violations_by_severity(ViolationSeverity.CRITICAL)) > 0

    @property
    def total_violations(self) -> int:
        return len(self._violations)

    def get_report_summary(self) -> dict:
        return {
            "table": self.table_name,
            "rules_run": self._rules_run,
            "total_violations": self.total_violations,
            "critical": len(self.get_violations_by_severity(ViolationSeverity.CRITICAL)),
            "warnings": len(self.get_violations_by_severity(ViolationSeverity.WARNING)),
            "passed": self._rules_run - self.total_violations,
        }


class FCAComplianceFramework:
    """FCA/TPR regulatory compliance framework for PostgreSQL investment data platform."""

    def __init__(self, platform_name: str):
        self.platform_name = platform_name
        self._requirements: dict[str, ComplianceRequirement] = {}

    def add_requirement(self, req: ComplianceRequirement) -> None:
        self._requirements[req.requirement_id] = req

    def get_requirement(self, req_id: str) -> Optional[ComplianceRequirement]:
        return self._requirements.get(req_id)

    def get_requirements_by_regulation(self, regulation: ComplianceRegulation) -> list[ComplianceRequirement]:
        return [r for r in self._requirements.values() if r.regulation == regulation]

    def get_unmet_requirements(self) -> list[ComplianceRequirement]:
        return [r for r in self._requirements.values() if not r.is_met]

    def get_mandatory_unmet(self) -> list[ComplianceRequirement]:
        return [r for r in self._requirements.values() if r.is_mandatory and not r.is_met]

    def is_compliant(self) -> bool:
        return len(self.get_mandatory_unmet()) == 0

    def get_compliance_summary(self) -> dict:
        reqs = list(self._requirements.values())
        met = [r for r in reqs if r.is_met]
        return {
            "platform": self.platform_name,
            "total_requirements": len(reqs),
            "met": len(met),
            "unmet": len(reqs) - len(met),
            "mandatory_unmet": len(self.get_mandatory_unmet()),
            "is_compliant": self.is_compliant(),
        }
