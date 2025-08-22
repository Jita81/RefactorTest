"""
Type definitions for work-item-migration
"""

from typing import Dict, Any, List, Optional, Generic, TypeVar
from dataclasses import dataclass
from enum import Enum
from datetime import datetime

T = TypeVar('T')

@dataclass
class WorkItemMigrationConfig:
    """Configuration for work-item-migration module"""
    
    # Configuration fields
    domain: str = "work-item-migration"
    persist_audit_trail: bool = True
    max_audit_events: int = 1000
    # AI_TODO: Add domain-specific configuration
    


@dataclass
class FieldMapping:
    """Field mapping configuration"""
    source_field: str
    target_field: str
    transformation_type: str
    transformation_config: Dict[str, Any] = None

@dataclass
class EnricherConfig:
    """Enricher configuration"""
    enricher_type: str
    enabled: bool = True
    options: Dict[str, Any] = None

@dataclass
class WorkItemMigrationOptions:
    """Work item migration options"""
    replay_revisions: bool = True
    migrate_attachments: bool = True
    migrate_links: bool = True
    work_item_create_retry_limit: int = 5
    attachment_max_size: int = 100 * 1024 * 1024  # 100MB
    skip_existing: bool = False
    validate_only: bool = False

@dataclass
class WorkItemMigrationInput:
    """Input data for work-item-migration operations"""
    source_query: str
    target_project: str
    field_mappings: List[FieldMapping]
    enrichers: List[EnricherConfig]
    options: WorkItemMigrationOptions

@dataclass
class AttachmentData:
    """Work item attachment data"""
    id: str
    name: str
    size: int
    url: str
    content_type: str
    created_date: datetime
    created_by: str

@dataclass
class LinkData:
    """Work item link data"""
    link_type: str
    source_id: int
    target_id: int
    comment: str = None
    locked: bool = False

@dataclass
class RevisionData:
    """Work item revision data"""
    revision_number: int
    changed_date: datetime
    changed_by: str
    fields: Dict[str, Any]
    comment: str = None

@dataclass
class WorkItemData:
    """Complete work item data"""
    id: int
    title: str
    work_item_type: str
    state: str
    fields: Dict[str, Any]
    revisions: List[RevisionData]
    attachments: List[AttachmentData]
    links: List[LinkData]
    area_path: str = None
    iteration_path: str = None
    created_date: datetime = None
    created_by: str = None

@dataclass
class MigratedWorkItem:
    """Successfully migrated work item"""
    source_id: int
    target_id: int
    title: str
    work_item_type: str
    revisions_migrated: int
    attachments_migrated: int
    links_migrated: int
    migration_time: datetime

@dataclass
class FailedWorkItem:
    """Failed work item migration"""
    source_id: int
    title: str
    error_message: str
    error_code: str
    retry_count: int
    failed_at: datetime

@dataclass
class MigrationStatistics:
    """Migration statistics"""
    total_items: int
    migrated_items: int
    failed_items: int
    skipped_items: int
    total_revisions: int
    total_attachments: int
    total_links: int
    start_time: datetime
    end_time: datetime = None
    duration_seconds: float = 0.0

@dataclass
class WorkItemMigrationOutput:
    """Output data from work-item-migration operations"""
    migrated_items: List[MigratedWorkItem]
    failed_items: List[FailedWorkItem]
    statistics: MigrationStatistics
    warnings: List[str]

@dataclass
class DomainEntity:
    """Core domain entity for work-item-migration"""
    entity_id: str
    entity_type: str
    created_at: datetime
    updated_at: datetime
    metadata: Dict[str, Any] = None

@dataclass
class BusinessRule:
    """Business rule definition"""
    name: str
    description: str
    validation_function: callable = None
    is_active: bool = True



class OperationResult(Generic[T]):
    """Standard result wrapper for all operations"""
    
    def __init__(self, success: bool, data: T = None, error: str = None, error_code: str = None):
        self.success = success
        self.data = data
        self.error = error
        self.error_code = error_code
        self.timestamp = datetime.utcnow()
    
    @classmethod
    def success(cls, data: T = None) -> 'OperationResult[T]':
        """Create a successful result"""
        return cls(success=True, data=data)
    
    @classmethod
    def error(cls, error: str, error_code: str = None) -> 'OperationResult[T]':
        """Create an error result"""
        return cls(success=False, error=error, error_code=error_code)
    
    def __bool__(self) -> bool:
        return self.success

class ModuleStatus(Enum):
    """Module status enumeration"""
    INITIALIZING = "initializing"
    HEALTHY = "healthy"
    UNHEALTHY = "unhealthy"
    SHUTTING_DOWN = "shutting_down"
    SHUTDOWN = "shutdown"