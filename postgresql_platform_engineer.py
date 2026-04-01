"""PostgreSQL platform engineering — schema management, indexing strategy, partitioning, access controls."""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class IndexType(Enum):
    BTREE = "btree"
    HASH = "hash"
    GIN = "gin"
    BRIN = "brin"
    PARTIAL = "partial"


class PartitionStrategy(Enum):
    RANGE = "range"
    LIST = "list"
    HASH = "hash"
    NONE = "none"


class AccessRole(Enum):
    READ_ONLY = "read_only"
    READ_WRITE = "read_write"
    SCHEMA_OWNER = "schema_owner"
    SUPERUSER = "superuser"


class BackupStatus(Enum):
    SCHEDULED = "scheduled"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class SchemaType(Enum):
    RAW = "raw"
    STAGING = "staging"
    WAREHOUSE = "warehouse"
    REPORTING = "reporting"
    AUDIT = "audit"


@dataclass
class IndexDefinition:
    index_id: str
    table_name: str
    columns: list[str]
    index_type: IndexType
    is_unique: bool = False
    partial_condition: Optional[str] = None

    def is_composite(self) -> bool:
        return len(self.columns) > 1

    def is_partial_index(self) -> bool:
        return self.partial_condition is not None

    def column_count(self) -> int:
        return len(self.columns)


@dataclass
class TablePartition:
    partition_id: str
    table_name: str
    strategy: PartitionStrategy
    partition_key: str
    partition_count: int = 0

    def is_partitioned(self) -> bool:
        return self.strategy != PartitionStrategy.NONE

    def estimated_partitions(self) -> int:
        return self.partition_count


@dataclass
class RoleGrant:
    grant_id: str
    role: AccessRole
    schema_name: str
    table_name: Optional[str]
    grantee: str

    def is_read_only(self) -> bool:
        return self.role == AccessRole.READ_ONLY

    def is_privileged(self) -> bool:
        return self.role in (AccessRole.SCHEMA_OWNER, AccessRole.SUPERUSER)

    def is_table_level(self) -> bool:
        return self.table_name is not None


@dataclass
class BackupJob:
    job_id: str
    schema_name: str
    status: BackupStatus = BackupStatus.SCHEDULED
    size_mb: float = 0.0
    error_message: Optional[str] = None

    def is_completed(self) -> bool:
        return self.status == BackupStatus.COMPLETED

    def is_failed(self) -> bool:
        return self.status == BackupStatus.FAILED

    def complete(self, size_mb: float) -> None:
        self.status = BackupStatus.COMPLETED
        self.size_mb = size_mb

    def fail(self, error: str) -> None:
        self.status = BackupStatus.FAILED
        self.error_message = error


class PostgreSqlPlatformEngineer:
    """Manages PostgreSQL platform: schema registry, index strategies, partitioning, RBAC, backup jobs."""

    def __init__(self, platform_name: str):
        self.platform_name = platform_name
        self._schemas: dict[str, SchemaType] = {}
        self._indexes: dict[str, IndexDefinition] = {}
        self._partitions: dict[str, TablePartition] = {}
        self._grants: dict[str, RoleGrant] = {}
        self._backup_jobs: list[BackupJob] = []

    def register_schema(self, schema_name: str, schema_type: SchemaType) -> None:
        self._schemas[schema_name] = schema_type

    def get_schema_type(self, schema_name: str) -> Optional[SchemaType]:
        return self._schemas.get(schema_name)

    def schemas_of_type(self, schema_type: SchemaType) -> list[str]:
        return [name for name, stype in self._schemas.items() if stype == schema_type]

    def add_index(self, index: IndexDefinition) -> None:
        self._indexes[index.index_id] = index

    def get_index(self, index_id: str) -> Optional[IndexDefinition]:
        return self._indexes.get(index_id)

    def indexes_for_table(self, table_name: str) -> list[IndexDefinition]:
        return [i for i in self._indexes.values() if i.table_name == table_name]

    def unique_indexes(self) -> list[IndexDefinition]:
        return [i for i in self._indexes.values() if i.is_unique]

    def composite_indexes(self) -> list[IndexDefinition]:
        return [i for i in self._indexes.values() if i.is_composite()]

    def add_partition(self, partition: TablePartition) -> None:
        self._partitions[partition.partition_id] = partition

    def get_partition(self, partition_id: str) -> Optional[TablePartition]:
        return self._partitions.get(partition_id)

    def partitioned_tables(self) -> list[TablePartition]:
        return [p for p in self._partitions.values() if p.is_partitioned()]

    def add_grant(self, grant: RoleGrant) -> None:
        self._grants[grant.grant_id] = grant

    def get_grant(self, grant_id: str) -> Optional[RoleGrant]:
        return self._grants.get(grant_id)

    def grants_for_schema(self, schema_name: str) -> list[RoleGrant]:
        return [g for g in self._grants.values() if g.schema_name == schema_name]

    def privileged_grants(self) -> list[RoleGrant]:
        return [g for g in self._grants.values() if g.is_privileged()]

    def schedule_backup(self, job: BackupJob) -> None:
        self._backup_jobs.append(job)

    def completed_backups(self) -> list[BackupJob]:
        return [b for b in self._backup_jobs if b.is_completed()]

    def failed_backups(self) -> list[BackupJob]:
        return [b for b in self._backup_jobs if b.is_failed()]

    def backup_success_rate(self) -> float:
        if not self._backup_jobs:
            return 0.0
        return round(len(self.completed_backups()) / len(self._backup_jobs) * 100, 1)

    def platform_summary(self) -> dict:
        return {
            "platform": self.platform_name,
            "schemas": len(self._schemas),
            "indexes": len(self._indexes),
            "unique_indexes": len(self.unique_indexes()),
            "partitioned_tables": len(self.partitioned_tables()),
            "access_grants": len(self._grants),
            "backup_success_rate": self.backup_success_rate(),
        }
