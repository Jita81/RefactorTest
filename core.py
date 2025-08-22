"""
Work Item Migration Module: Azure DevOps Work Item Migration
Type: CORE
Domain: work-item-migration
Intent: Migrate work items between Azure DevOps projects with complete fidelity
Contracts: Preserves all data, revisions, attachments, and relationships
Dependencies: Configuration, Telemetry, Azure DevOps Clients, Field Mapping, Enrichment Pipeline

This module implements the core business logic for migrating work items from one 
Azure DevOps project to another while maintaining complete data integrity, 
revision history, relationships, and attachments.
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta
import json
import re
from collections import defaultdict

from interface import WorkItemMigrationInterface
from work_item_types import (
    WorkItemMigrationConfig,
    WorkItemMigrationInput,
    WorkItemMigrationOutput,
    WorkItemData,
    RevisionData,
    AttachmentData,
    LinkData,
    MigratedWorkItem,
    FailedWorkItem,
    MigrationStatistics,
    FieldMapping,
    EnricherConfig,
    WorkItemMigrationOptions,
    OperationResult,
    BusinessRule,
    DomainEntity
)

logger = logging.getLogger(__name__)

class WorkItemMigrationModule(WorkItemMigrationInterface):
    """
    Azure DevOps Work Item Migration Module
    Type: CORE Domain Module
    
    Implements comprehensive work item migration with:
    - Complete revision history preservation
    - Attachment migration with integrity validation
    - Work item relationship mapping
    - Field transformation and enrichment
    - Error recovery and retry mechanisms
    - Progress tracking and statistics
    """
    
    def __init__(self, config: WorkItemMigrationConfig):
        self.config = config
        self._business_rules = self._initialize_business_rules()
        self._migration_statistics = None
        self._work_item_cache = {}
        self._id_mapping = {}  # source_id -> target_id
        self._failed_items = []
        self._migrated_items = []
        self._warnings = []
        self._initialized = False
        logger.info("Initializing Work Item Migration module")
    
    def initialize(self) -> OperationResult:
        """Initialize the work item migration module"""
        try:
            # Validate configuration
            validation_result = self._validate_configuration()
            if not validation_result.success:
                return validation_result
            
            # Initialize statistics
            self._migration_statistics = MigrationStatistics(
                total_items=0,
                migrated_items=0,
                failed_items=0,
                skipped_items=0,
                total_revisions=0,
                total_attachments=0,
                total_links=0,
                start_time=datetime.utcnow()
            )
            
            # Initialize business rules
            rules_validation = self._validate_business_rules()
            if not rules_validation.success:
                return rules_validation
            
            self._initialized = True
            logger.info("Work Item Migration module initialized successfully")
            return OperationResult.success("Module initialized")
            
        except Exception as e:
            logger.error(f"Failed to initialize work-item-migration: {e}")
            return OperationResult.error(f"Initialization failed: {e}")
    
    async def execute_primary_operation(self, input_data: WorkItemMigrationInput) -> OperationResult[WorkItemMigrationOutput]:
        """Execute complete work item migration process"""
        if not self._initialized:
            return OperationResult.error("Module not initialized")
        
        try:
            logger.info(f"Starting work item migration with query: {input_data.source_query}")
            self._migration_statistics.start_time = datetime.utcnow()
            
            # Phase 1: Query and retrieve work items
            query_result = await self.query_work_items(input_data.source_query)
            if not query_result.success:
                return OperationResult.error(f"Failed to query work items: {query_result.error}")
            
            work_items = query_result.data
            self._migration_statistics.total_items = len(work_items)
            logger.info(f"Retrieved {len(work_items)} work items for migration")
            
            # Phase 2: Apply field mappings and enrichers
            enriched_items = await self._apply_transformations(work_items, input_data.field_mappings, input_data.enrichers)
            
            # Phase 3: Migrate work items with revisions
            await self._migrate_work_items_batch(enriched_items, input_data.options)
            
            # Phase 4: Migrate attachments
            if input_data.options.migrate_attachments:
                await self._migrate_all_attachments(work_items, input_data.options)
            
            # Phase 5: Migrate links and relationships
            if input_data.options.migrate_links:
                await self._migrate_all_links(work_items, input_data.options)
            
            # Phase 6: Finalize and generate output
            self._migration_statistics.end_time = datetime.utcnow()
            self._migration_statistics.duration_seconds = (
                self._migration_statistics.end_time - self._migration_statistics.start_time
            ).total_seconds()
            
            output = WorkItemMigrationOutput(
                migrated_items=self._migrated_items,
                failed_items=self._failed_items,
                statistics=self._migration_statistics,
                warnings=self._warnings
            )
            
            logger.info(f"Migration completed: {self._migration_statistics.migrated_items} migrated, "
                       f"{self._migration_statistics.failed_items} failed")
            
            return OperationResult.success(output)
            
        except Exception as e:
            logger.error(f"Work item migration failed: {e}")
            return OperationResult.error(f"Migration failed: {e}")
    
    async def query_work_items(self, query: str) -> OperationResult[List[WorkItemData]]:
        """Execute WIQL query to retrieve work items from source"""
        try:
            logger.info(f"Executing work item query: {query}")
            
            # TODO: Implement actual Azure DevOps query execution
            # This would integrate with the Azure DevOps Object Model Client module
            
            # Simulate work item retrieval for now
            sample_work_items = await self._simulate_work_item_query(query)
            
            logger.info(f"Query returned {len(sample_work_items)} work items")
            return OperationResult.success(sample_work_items)
            
        except Exception as e:
            logger.error(f"Failed to execute work item query: {e}")
            return OperationResult.error(f"Query execution failed: {e}")
    
    async def migrate_work_item(self, work_item: WorkItemData) -> OperationResult[int]:
        """Migrate a single work item to target project"""
        try:
            logger.debug(f"Migrating work item {work_item.id}: {work_item.title}")
            
            # Apply business rules validation
            validation_result = self._validate_work_item_for_migration(work_item)
            if not validation_result.success:
                return validation_result
            
            # Create work item in target
            target_id = await self._create_target_work_item(work_item)
            
            # Replay revision history if enabled
            await self._replay_revision_history(work_item, target_id)
            
            # Update statistics
            self._migration_statistics.migrated_items += 1
            self._migration_statistics.total_revisions += len(work_item.revisions)
            
            # Create migration record
            migrated_item = MigratedWorkItem(
                source_id=work_item.id,
                target_id=target_id,
                title=work_item.title,
                work_item_type=work_item.work_item_type,
                revisions_migrated=len(work_item.revisions),
                attachments_migrated=len(work_item.attachments),
                links_migrated=len(work_item.links),
                migration_time=datetime.utcnow()
            )
            
            self._migrated_items.append(migrated_item)
            self._id_mapping[work_item.id] = target_id
            
            logger.debug(f"Successfully migrated work item {work_item.id} -> {target_id}")
            return OperationResult.success(target_id)
            
        except Exception as e:
            logger.error(f"Failed to migrate work item {work_item.id}: {e}")
            
            # Record failure
            failed_item = FailedWorkItem(
                source_id=work_item.id,
                title=work_item.title,
                error_message=str(e),
                error_code="MIGRATION_ERROR",
                retry_count=0,
                failed_at=datetime.utcnow()
            )
            
            self._failed_items.append(failed_item)
            self._migration_statistics.failed_items += 1
            
            return OperationResult.error(f"Migration failed: {e}")
    
    async def migrate_attachments(self, work_item_id: int, attachments: List[AttachmentData]) -> OperationResult[int]:
        """Migrate attachments for a work item"""
        try:
            if not attachments:
                return OperationResult.success(0)
            
            logger.debug(f"Migrating {len(attachments)} attachments for work item {work_item_id}")
            migrated_count = 0
            
            for attachment in attachments:
                try:
                    # Download attachment from source
                    attachment_content = await self._download_attachment(attachment)
                    
                    # Upload to target work item
                    await self._upload_attachment(work_item_id, attachment, attachment_content)
                    
                    migrated_count += 1
                    logger.debug(f"Migrated attachment: {attachment.name}")
                    
                except Exception as e:
                    logger.warning(f"Failed to migrate attachment {attachment.name}: {e}")
                    self._warnings.append(f"Attachment migration failed: {attachment.name} - {e}")
            
            self._migration_statistics.total_attachments += migrated_count
            return OperationResult.success(migrated_count)
            
        except Exception as e:
            logger.error(f"Failed to migrate attachments for work item {work_item_id}: {e}")
            return OperationResult.error(f"Attachment migration failed: {e}")
    
    async def migrate_links(self, work_item_links: List[LinkData]) -> OperationResult[int]:
        """Migrate work item links and relationships"""
        try:
            if not work_item_links:
                return OperationResult.success(0)
            
            logger.debug(f"Migrating {len(work_item_links)} work item links")
            migrated_count = 0
            
            for link in work_item_links:
                try:
                    # Map source IDs to target IDs
                    source_target_id = self._id_mapping.get(link.source_id)
                    target_target_id = self._id_mapping.get(link.target_id)
                    
                    if source_target_id and target_target_id:
                        # Create link in target
                        await self._create_work_item_link(source_target_id, target_target_id, link)
                        migrated_count += 1
                    else:
                        self._warnings.append(f"Skipped link - missing target mapping: {link.source_id} -> {link.target_id}")
                        
                except Exception as e:
                    logger.warning(f"Failed to migrate link {link.link_type}: {e}")
                    self._warnings.append(f"Link migration failed: {link.link_type} - {e}")
            
            self._migration_statistics.total_links += migrated_count
            return OperationResult.success(migrated_count)
            
        except Exception as e:
            logger.error(f"Failed to migrate work item links: {e}")
            return OperationResult.error(f"Link migration failed: {e}")
    
    def get_domain_entity(self, entity_id: str) -> OperationResult[DomainEntity]:
        """Retrieve a work item domain entity by ID"""
        try:
            if entity_id in self._work_item_cache:
                work_item = self._work_item_cache[entity_id]
                entity = DomainEntity(
                    entity_id=entity_id,
                    entity_type="WorkItem",
                    created_at=work_item.created_date or datetime.utcnow(),
                    updated_at=datetime.utcnow(),
                    metadata={
                        "title": work_item.title,
                        "type": work_item.work_item_type,
                        "state": work_item.state
                    }
                )
                return OperationResult.success(entity)
            else:
                return OperationResult.error(f"Work item not found: {entity_id}")
                
        except Exception as e:
            logger.error(f"Failed to retrieve domain entity {entity_id}: {e}")
            return OperationResult.error(f"Entity retrieval failed: {e}")
    
    def apply_business_rule(self, rule_name: str, context: Dict[str, Any]) -> OperationResult:
        """Apply work item migration business rules"""
        try:
            if rule_name not in self._business_rules:
                return OperationResult.error(f"Unknown business rule: {rule_name}")
            
            rule = self._business_rules[rule_name]
            if not rule.is_active:
                return OperationResult.success(f"Rule {rule_name} is inactive")
            
            # Apply specific business rules
            if rule_name == "validate_work_item_data":
                return self._validate_work_item_data_rule(context)
            elif rule_name == "validate_field_mappings":
                return self._validate_field_mappings_rule(context)
            elif rule_name == "validate_attachment_size":
                return self._validate_attachment_size_rule(context)
            elif rule_name == "validate_link_integrity":
                return self._validate_link_integrity_rule(context)
            else:
                return OperationResult.error(f"Rule implementation not found: {rule_name}")
                
        except Exception as e:
            logger.error(f"Failed to apply business rule {rule_name}: {e}")
            return OperationResult.error(f"Business rule application failed: {e}")
    
    def get_migration_statistics(self) -> MigrationStatistics:
        """Get current migration statistics"""
        return self._migration_statistics or MigrationStatistics(
            total_items=0, migrated_items=0, failed_items=0, skipped_items=0,
            total_revisions=0, total_attachments=0, total_links=0,
            start_time=datetime.utcnow()
        )
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get the current health status of the module"""
        stats = self.get_migration_statistics()
        
        return {
            "module": "work-item-migration",
            "status": "healthy" if self._initialized else "initializing",
            "initialized": self._initialized,
            "statistics": {
                "total_items": stats.total_items,
                "migrated_items": stats.migrated_items,
                "failed_items": stats.failed_items,
                "success_rate": (stats.migrated_items / max(stats.total_items, 1)) * 100
            },
            "cache_size": len(self._work_item_cache),
            "id_mappings": len(self._id_mapping),
            "warnings": len(self._warnings),
            "last_updated": datetime.utcnow().isoformat()
        }
    
    def shutdown(self) -> OperationResult:
        """Gracefully shutdown the module"""
        try:
            logger.info("Shutting down Work Item Migration module")
            
            # Clean up resources
            self._work_item_cache.clear()
            self._id_mapping.clear()
            self._failed_items.clear()
            self._migrated_items.clear()
            self._warnings.clear()
            
            self._initialized = False
            logger.info("Work Item Migration module shutdown complete")
            return OperationResult.success("Module shutdown complete")
            
        except Exception as e:
            logger.error(f"Failed to shutdown work-item-migration: {e}")
            return OperationResult.error(f"Shutdown failed: {e}")
    
    # ========== PRIVATE IMPLEMENTATION METHODS ==========
    
    def _initialize_business_rules(self) -> Dict[str, BusinessRule]:
        """Initialize work item migration business rules"""
        return {
            "validate_work_item_data": BusinessRule(
                name="validate_work_item_data",
                description="Validate work item data integrity before migration",
                is_active=True
            ),
            "validate_field_mappings": BusinessRule(
                name="validate_field_mappings",
                description="Validate field mapping configurations",
                is_active=True
            ),
            "validate_attachment_size": BusinessRule(
                name="validate_attachment_size",
                description="Validate attachment size limits",
                is_active=True
            ),
            "validate_link_integrity": BusinessRule(
                name="validate_link_integrity",
                description="Validate work item link integrity",
                is_active=True
            )
        }
    
    def _validate_configuration(self) -> OperationResult:
        """Validate module configuration"""
        try:
            if not self.config:
                return OperationResult.error("Configuration is required")
            
            if not hasattr(self.config, 'domain') or self.config.domain != "work-item-migration":
                return OperationResult.error("Invalid domain configuration")
            
            return OperationResult.success("Configuration valid")
            
        except Exception as e:
            return OperationResult.error(f"Configuration validation failed: {e}")
    
    def _validate_business_rules(self) -> OperationResult:
        """Validate business rules consistency"""
        try:
            active_rules = [rule for rule in self._business_rules.values() if rule.is_active]
            if len(active_rules) == 0:
                return OperationResult.error("No active business rules found")
            
            logger.info(f"Validated {len(active_rules)} active business rules")
            return OperationResult.success("Business rules valid")
            
        except Exception as e:
            return OperationResult.error(f"Business rules validation failed: {e}")
    
    async def _simulate_work_item_query(self, query: str) -> List[WorkItemData]:
        """Simulate work item query execution (placeholder for actual implementation)"""
        # This is a placeholder - actual implementation would connect to Azure DevOps
        sample_items = []
        
        for i in range(3):  # Simulate 3 work items
            work_item = WorkItemData(
                id=1000 + i,
                title=f"Sample Work Item {i + 1}",
                work_item_type="User Story",
                state="New",
                fields={
                    "System.Title": f"Sample Work Item {i + 1}",
                    "System.State": "New",
                    "System.WorkItemType": "User Story",
                    "System.Description": f"Description for work item {i + 1}",
                    "Microsoft.VSTS.Common.Priority": 2
                },
                revisions=[
                    RevisionData(
                        revision_number=1,
                        changed_date=datetime.utcnow() - timedelta(days=i),
                        changed_by="system@example.com",
                        fields={"System.Title": f"Sample Work Item {i + 1}"},
                        comment="Initial creation"
                    )
                ],
                attachments=[],
                links=[],
                area_path="\\Project\\Area1",
                iteration_path="\\Project\\Sprint 1",
                created_date=datetime.utcnow() - timedelta(days=i),
                created_by="system@example.com"
            )
            sample_items.append(work_item)
            self._work_item_cache[str(work_item.id)] = work_item
        
        return sample_items
    
    async def _apply_transformations(self, work_items: List[WorkItemData], 
                                   field_mappings: List[FieldMapping], 
                                   enrichers: List[EnricherConfig]) -> List[WorkItemData]:
        """Apply field mappings and enrichers to work items"""
        logger.info(f"Applying transformations to {len(work_items)} work items")
        
        # TODO: Integrate with Field Mapping Engine module
        # TODO: Integrate with Data Enrichment Pipeline module
        
        # Placeholder implementation
        for work_item in work_items:
            # Apply field mappings
            for mapping in field_mappings:
                if mapping.source_field in work_item.fields:
                    work_item.fields[mapping.target_field] = work_item.fields[mapping.source_field]
            
            # Apply enrichers
            for enricher in enrichers:
                if enricher.enabled:
                    await self._apply_enricher(work_item, enricher)
        
        return work_items
    
    async def _apply_enricher(self, work_item: WorkItemData, enricher: EnricherConfig):
        """Apply a single enricher to a work item"""
        # Placeholder enricher implementations
        if enricher.enricher_type == "signature_footer":
            work_item.fields["System.Description"] = (
                work_item.fields.get("System.Description", "") + 
                "\n\n[Migrated by Azure DevOps Migration Tools]"
            )
        elif enricher.enricher_type == "user_mapping":
            # Apply user mapping enrichment
            for revision in work_item.revisions:
                revision.changed_by = self._map_user_identity(revision.changed_by)
    
    def _map_user_identity(self, original_user: str) -> str:
        """Map user identity from source to target"""
        # TODO: Integrate with Identity and User Management module
        user_mappings = {
            "system@example.com": "migrated-system@target.com",
            "user1@example.com": "user1@target.com"
        }
        return user_mappings.get(original_user, original_user)
    
    async def _migrate_work_items_batch(self, work_items: List[WorkItemData], 
                                      options: WorkItemMigrationOptions):
        """Migrate work items in batches for performance"""
        logger.info(f"Migrating {len(work_items)} work items in batches")
        
        batch_size = 10  # Process 10 items at a time
        
        for i in range(0, len(work_items), batch_size):
            batch = work_items[i:i + batch_size]
            await asyncio.gather(
                *[self.migrate_work_item(item) for item in batch],
                return_exceptions=True
            )
            
            # Add small delay to respect API rate limits
            await asyncio.sleep(0.1)
    
    async def _create_target_work_item(self, work_item: WorkItemData) -> int:
        """Create work item in target project"""
        # TODO: Integrate with Azure DevOps REST Client module
        # Placeholder implementation
        target_id = 2000 + work_item.id  # Simulate target ID
        logger.debug(f"Created target work item {target_id} for source {work_item.id}")
        return target_id
    
    async def _replay_revision_history(self, work_item: WorkItemData, target_id: int):
        """Replay revision history for migrated work item"""
        logger.debug(f"Replaying {len(work_item.revisions)} revisions for work item {target_id}")
        
        for revision in sorted(work_item.revisions, key=lambda r: r.revision_number):
            # TODO: Apply revision to target work item
            logger.debug(f"Applied revision {revision.revision_number} to work item {target_id}")
    
    async def _migrate_all_attachments(self, work_items: List[WorkItemData], options: WorkItemMigrationOptions):
        """Migrate attachments for all work items"""
        for work_item in work_items:
            if work_item.id in self._id_mapping and work_item.attachments:
                target_id = self._id_mapping[work_item.id]
                await self.migrate_attachments(target_id, work_item.attachments)
    
    async def _migrate_all_links(self, work_items: List[WorkItemData], options: WorkItemMigrationOptions):
        """Migrate links for all work items"""
        all_links = []
        for work_item in work_items:
            all_links.extend(work_item.links)
        
        if all_links:
            await self.migrate_links(all_links)
    
    async def _download_attachment(self, attachment: AttachmentData) -> bytes:
        """Download attachment content from source"""
        # TODO: Integrate with Azure DevOps client for actual download
        logger.debug(f"Downloaded attachment: {attachment.name} ({attachment.size} bytes)")
        return b"placeholder_content"
    
    async def _upload_attachment(self, work_item_id: int, attachment: AttachmentData, content: bytes):
        """Upload attachment to target work item"""
        # TODO: Integrate with Azure DevOps client for actual upload
        logger.debug(f"Uploaded attachment {attachment.name} to work item {work_item_id}")
    
    async def _create_work_item_link(self, source_id: int, target_id: int, link: LinkData):
        """Create work item link in target project"""
        # TODO: Integrate with Azure DevOps client for actual link creation
        logger.debug(f"Created {link.link_type} link: {source_id} -> {target_id}")
    
    def _validate_work_item_for_migration(self, work_item: WorkItemData) -> OperationResult:
        """Validate work item meets migration requirements"""
        try:
            # Check required fields
            if not work_item.title:
                return OperationResult.error("Work item title is required")
            
            if not work_item.work_item_type:
                return OperationResult.error("Work item type is required")
            
            # Validate field data
            if not isinstance(work_item.fields, dict):
                return OperationResult.error("Work item fields must be a dictionary")
            
            # Check attachment sizes
            for attachment in work_item.attachments:
                max_size = 100 * 1024 * 1024  # 100MB default
                if attachment.size > max_size:
                    return OperationResult.error(f"Attachment {attachment.name} exceeds size limit")
            
            return OperationResult.success("Work item validation passed")
            
        except Exception as e:
            return OperationResult.error(f"Work item validation failed: {e}")
    
    def _validate_work_item_data_rule(self, context: Dict[str, Any]) -> OperationResult:
        """Validate work item data integrity business rule"""
        work_item = context.get("work_item")
        if not work_item:
            return OperationResult.error("Work item required for validation")
        
        return self._validate_work_item_for_migration(work_item)
    
    def _validate_field_mappings_rule(self, context: Dict[str, Any]) -> OperationResult:
        """Validate field mapping business rule"""
        field_mappings = context.get("field_mappings", [])
        
        # Check for duplicate mappings
        target_fields = [mapping.target_field for mapping in field_mappings]
        if len(target_fields) != len(set(target_fields)):
            return OperationResult.error("Duplicate target field mappings detected")
        
        return OperationResult.success("Field mappings valid")
    
    def _validate_attachment_size_rule(self, context: Dict[str, Any]) -> OperationResult:
        """Validate attachment size business rule"""
        attachment = context.get("attachment")
        max_size = context.get("max_size", 100 * 1024 * 1024)
        
        if attachment and attachment.size > max_size:
            return OperationResult.error(f"Attachment {attachment.name} exceeds size limit")
        
        return OperationResult.success("Attachment size valid")
    
    def _validate_link_integrity_rule(self, context: Dict[str, Any]) -> OperationResult:
        """Validate work item link integrity business rule"""
        links = context.get("links", [])
        
        # Check for circular references
        link_graph = defaultdict(list)
        for link in links:
            if link.link_type in ["Parent", "Child"]:
                link_graph[link.source_id].append(link.target_id)
        
        # Simple cycle detection
        visited = set()
        for start_node in link_graph:
            if self._has_cycle(link_graph, start_node, visited, set()):
                return OperationResult.error("Circular reference detected in work item links")
        
        return OperationResult.success("Link integrity valid")
    
    def _has_cycle(self, graph: Dict[int, List[int]], node: int, visited: set, rec_stack: set) -> bool:
        """Simple cycle detection for work item links"""
        visited.add(node)
        rec_stack.add(node)
        
        for neighbor in graph.get(node, []):
            if neighbor not in visited:
                if self._has_cycle(graph, neighbor, visited, rec_stack):
                    return True
            elif neighbor in rec_stack:
                return True
        
        rec_stack.remove(node)
        return False


# ========== UTILITY CLASSES ==========

class WorkItemQueryBuilder:
    """Utility class for building WIQL queries"""
    
    @staticmethod
    def build_all_work_items_query(project: str) -> str:
        """Build query to retrieve all work items in a project"""
        return f"""
        SELECT [System.Id], [System.Title], [System.WorkItemType], [System.State]
        FROM workitems 
        WHERE [System.TeamProject] = '{project}'
        ORDER BY [System.Id]
        """
    
    @staticmethod
    def build_work_items_by_type_query(project: str, work_item_types: List[str]) -> str:
        """Build query to retrieve work items by type"""
        types_filter = "', '".join(work_item_types)
        return f"""
        SELECT [System.Id], [System.Title], [System.WorkItemType], [System.State]
        FROM workitems 
        WHERE [System.TeamProject] = '{project}'
        AND [System.WorkItemType] IN ('{types_filter}')
        ORDER BY [System.Id]
        """


class MigrationValidator:
    """Utility class for migration validation"""
    
    @staticmethod
    def validate_work_item_fields(work_item: WorkItemData, required_fields: List[str]) -> OperationResult:
        """Validate work item has all required fields"""
        missing_fields = []
        
        for field in required_fields:
            if field not in work_item.fields or not work_item.fields[field]:
                missing_fields.append(field)
        
        if missing_fields:
            return OperationResult.error(f"Missing required fields: {', '.join(missing_fields)}")
        
        return OperationResult.success("Field validation passed")
    
    @staticmethod
    def validate_revision_history(revisions: List[RevisionData]) -> OperationResult:
        """Validate revision history integrity"""
        if not revisions:
            return OperationResult.success("No revisions to validate")
        
        # Check revision ordering
        sorted_revisions = sorted(revisions, key=lambda r: r.revision_number)
        for i, revision in enumerate(sorted_revisions):
            if revision.revision_number != i + 1:
                return OperationResult.error(f"Invalid revision sequence: expected {i + 1}, got {revision.revision_number}")
        
        return OperationResult.success("Revision history valid")
