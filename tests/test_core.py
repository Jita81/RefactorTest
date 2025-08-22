"""
Comprehensive tests for Work Item Migration Module core functionality
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import WorkItemMigrationModule, WorkItemQueryBuilder, MigrationValidator
from work_item_types import (
    WorkItemMigrationConfig, WorkItemMigrationInput, WorkItemMigrationOptions,
    WorkItemData, RevisionData, AttachmentData, LinkData, FieldMapping, EnricherConfig,
    OperationResult
)


class TestWorkItemMigrationModule:
    """Test suite for Work Item Migration Module"""
    
    @pytest.fixture
    def config(self):
        """Test configuration"""
        return WorkItemMigrationConfig(
            domain="work-item-migration",
            persist_audit_trail=True,
            max_audit_events=1000
        )
    
    @pytest.fixture
    def migration_module(self, config):
        """Test migration module instance"""
        return WorkItemMigrationModule(config)
    
    @pytest.fixture
    def sample_work_item(self):
        """Sample work item for testing"""
        return WorkItemData(
            id=1001,
            title="Test Work Item",
            work_item_type="Bug",
            state="New",
            fields={
                "System.Title": "Test Work Item",
                "System.State": "New",
                "System.WorkItemType": "Bug",
                "System.Description": "Test description",
                "Microsoft.VSTS.Common.Priority": 1
            },
            revisions=[
                RevisionData(
                    revision_number=1,
                    changed_date=datetime.utcnow(),
                    changed_by="test@example.com",
                    fields={"System.Title": "Test Work Item"},
                    comment="Initial creation"
                )
            ],
            attachments=[
                AttachmentData(
                    id="att-001",
                    name="test.txt",
                    size=1024,
                    url="https://example.com/attachment",
                    content_type="text/plain",
                    created_date=datetime.utcnow(),
                    created_by="test@example.com"
                )
            ],
            links=[
                LinkData(
                    link_type="Related",
                    source_id=1001,
                    target_id=1002,
                    comment="Related work item"
                )
            ],
            area_path="\\TestProject\\Area1",
            iteration_path="\\TestProject\\Sprint 1",
            created_date=datetime.utcnow(),
            created_by="test@example.com"
        )
    
    @pytest.fixture
    def migration_input(self):
        """Sample migration input"""
        return WorkItemMigrationInput(
            source_query="SELECT [System.Id] FROM workitems WHERE [System.TeamProject] = 'TestProject'",
            target_project="TargetProject",
            field_mappings=[
                FieldMapping(
                    source_field="System.Description",
                    target_field="System.Description",
                    transformation_type="direct"
                )
            ],
            enrichers=[
                EnricherConfig(
                    enricher_type="signature_footer",
                    enabled=True
                )
            ],
            options=WorkItemMigrationOptions(
                replay_revisions=True,
                migrate_attachments=True,
                migrate_links=True,
                work_item_create_retry_limit=3
            )
        )
    
    # ========== INITIALIZATION TESTS ==========
    
    def test_module_initialization(self, migration_module):
        """Test module initialization"""
        result = migration_module.initialize()
        assert result.success, f"Initialization failed: {result.error}"
        assert migration_module._initialized
    
    def test_invalid_configuration_initialization(self):
        """Test initialization with invalid configuration"""
        invalid_config = WorkItemMigrationConfig(domain="invalid-domain")
        module = WorkItemMigrationModule(invalid_config)
        result = module.initialize()
        assert not result.success
        assert "Invalid domain configuration" in result.error
    
    # ========== WORK ITEM QUERY TESTS ==========
    
    @pytest.mark.asyncio
    async def test_work_item_query_execution(self, migration_module):
        """Test WIQL query execution"""
        migration_module.initialize()
        
        query = "SELECT [System.Id] FROM workitems WHERE [System.TeamProject] = 'TestProject'"
        result = await migration_module.query_work_items(query)
        
        assert result.success, f"Query failed: {result.error}"
        assert isinstance(result.data, list)
        assert len(result.data) > 0
    
    @pytest.mark.asyncio
    async def test_work_item_query_empty_result(self, migration_module):
        """Test query with no results"""
        migration_module.initialize()
        
        # This would return empty in real implementation
        result = await migration_module.query_work_items("SELECT [System.Id] FROM workitems WHERE 1=0")
        assert result.success
    
    # ========== WORK ITEM MIGRATION TESTS ==========
    
    @pytest.mark.asyncio
    async def test_single_work_item_migration(self, migration_module, sample_work_item):
        """Test migrating a single work item"""
        migration_module.initialize()
        
        result = await migration_module.migrate_work_item(sample_work_item)
        assert result.success, f"Migration failed: {result.error}"
        assert isinstance(result.data, int)  # Target work item ID
        
        # Check statistics updated
        stats = migration_module.get_migration_statistics()
        assert stats.migrated_items == 1
    
    @pytest.mark.asyncio
    async def test_work_item_migration_validation_failure(self, migration_module):
        """Test work item migration with validation failure"""
        migration_module.initialize()
        
        # Create invalid work item (missing title)
        invalid_work_item = WorkItemData(
            id=1002,
            title="",  # Empty title should fail validation
            work_item_type="Bug",
            state="New",
            fields={},
            revisions=[],
            attachments=[],
            links=[]
        )
        
        result = await migration_module.migrate_work_item(invalid_work_item)
        assert not result.success
        assert "title is required" in result.error
    
    # ========== ATTACHMENT MIGRATION TESTS ==========
    
    @pytest.mark.asyncio
    async def test_attachment_migration(self, migration_module):
        """Test attachment migration"""
        migration_module.initialize()
        
        attachments = [
            AttachmentData(
                id="att-001",
                name="test1.txt",
                size=1024,
                url="https://example.com/att1",
                content_type="text/plain",
                created_date=datetime.utcnow(),
                created_by="test@example.com"
            ),
            AttachmentData(
                id="att-002",
                name="test2.pdf",
                size=2048,
                url="https://example.com/att2",
                content_type="application/pdf",
                created_date=datetime.utcnow(),
                created_by="test@example.com"
            )
        ]
        
        result = await migration_module.migrate_attachments(2001, attachments)
        assert result.success, f"Attachment migration failed: {result.error}"
        assert result.data == 2  # Number of migrated attachments
    
    @pytest.mark.asyncio
    async def test_empty_attachment_list(self, migration_module):
        """Test attachment migration with empty list"""
        migration_module.initialize()
        
        result = await migration_module.migrate_attachments(2001, [])
        assert result.success
        assert result.data == 0
    
    # ========== LINK MIGRATION TESTS ==========
    
    @pytest.mark.asyncio
    async def test_link_migration(self, migration_module):
        """Test work item link migration"""
        migration_module.initialize()
        
        # Set up ID mappings
        migration_module._id_mapping = {1001: 2001, 1002: 2002}
        
        links = [
            LinkData(
                link_type="Related",
                source_id=1001,
                target_id=1002,
                comment="Test link"
            )
        ]
        
        result = await migration_module.migrate_links(links)
        assert result.success, f"Link migration failed: {result.error}"
        assert result.data == 1  # Number of migrated links
    
    @pytest.mark.asyncio
    async def test_link_migration_missing_mapping(self, migration_module):
        """Test link migration with missing ID mapping"""
        migration_module.initialize()
        
        links = [
            LinkData(
                link_type="Related",
                source_id=1001,
                target_id=1002,  # No mapping exists
                comment="Test link"
            )
        ]
        
        result = await migration_module.migrate_links(links)
        assert result.success  # Should succeed but skip the link
        assert result.data == 0  # No links migrated
        assert len(migration_module._warnings) > 0  # Warning added
    
    # ========== BUSINESS RULE TESTS ==========
    
    def test_business_rule_validation(self, migration_module, sample_work_item):
        """Test business rule application"""
        migration_module.initialize()
        
        context = {"work_item": sample_work_item}
        result = migration_module.apply_business_rule("validate_work_item_data", context)
        assert result.success, f"Business rule failed: {result.error}"
    
    def test_field_mapping_validation_rule(self, migration_module):
        """Test field mapping validation business rule"""
        migration_module.initialize()
        
        # Test duplicate target field mappings
        duplicate_mappings = [
            FieldMapping("Field1", "TargetField", "direct"),
            FieldMapping("Field2", "TargetField", "direct")  # Duplicate target
        ]
        
        context = {"field_mappings": duplicate_mappings}
        result = migration_module.apply_business_rule("validate_field_mappings", context)
        assert not result.success
        assert "Duplicate target field mappings" in result.error
    
    def test_attachment_size_validation_rule(self, migration_module):
        """Test attachment size validation business rule"""
        migration_module.initialize()
        
        large_attachment = AttachmentData(
            id="large-att",
            name="large_file.zip",
            size=200 * 1024 * 1024,  # 200MB - exceeds 100MB limit
            url="https://example.com/large",
            content_type="application/zip",
            created_date=datetime.utcnow(),
            created_by="test@example.com"
        )
        
        context = {"attachment": large_attachment}
        result = migration_module.apply_business_rule("validate_attachment_size", context)
        assert not result.success
        assert "exceeds size limit" in result.error
    
    # ========== INTEGRATION TESTS ==========
    
    @pytest.mark.asyncio
    async def test_complete_migration_workflow(self, migration_module, migration_input):
        """Test complete end-to-end migration workflow"""
        migration_module.initialize()
        
        result = await migration_module.execute_primary_operation(migration_input)
        assert result.success, f"Complete migration failed: {result.error}"
        
        output = result.data
        assert isinstance(output.migrated_items, list)
        assert isinstance(output.failed_items, list)
        assert isinstance(output.statistics.total_items, int)
        assert output.statistics.total_items > 0
    
    @pytest.mark.asyncio
    async def test_migration_with_validation_only(self, migration_module, migration_input):
        """Test migration in validation-only mode"""
        migration_module.initialize()
        
        # Enable validation-only mode
        migration_input.options.validate_only = True
        
        result = await migration_module.execute_primary_operation(migration_input)
        assert result.success, f"Validation failed: {result.error}"
    
    # ========== HEALTH AND STATUS TESTS ==========
    
    def test_health_status(self, migration_module):
        """Test module health status reporting"""
        migration_module.initialize()
        
        health = migration_module.get_health_status()
        assert health["module"] == "work-item-migration"
        assert health["status"] == "healthy"
        assert health["initialized"] == True
        assert "statistics" in health
        assert "last_updated" in health
    
    def test_migration_statistics(self, migration_module):
        """Test migration statistics tracking"""
        migration_module.initialize()
        
        stats = migration_module.get_migration_statistics()
        assert isinstance(stats, type(migration_module._migration_statistics))
        assert stats.total_items == 0  # No migration run yet
        assert stats.migrated_items == 0
        assert stats.failed_items == 0
    
    # ========== DOMAIN ENTITY TESTS ==========
    
    def test_get_domain_entity_success(self, migration_module, sample_work_item):
        """Test successful domain entity retrieval"""
        migration_module.initialize()
        
        # Add work item to cache
        migration_module._work_item_cache[str(sample_work_item.id)] = sample_work_item
        
        result = migration_module.get_domain_entity(str(sample_work_item.id))
        assert result.success, f"Domain entity retrieval failed: {result.error}"
        
        entity = result.data
        assert entity.entity_id == str(sample_work_item.id)
        assert entity.entity_type == "WorkItem"
        assert entity.metadata["title"] == sample_work_item.title
    
    def test_get_domain_entity_not_found(self, migration_module):
        """Test domain entity retrieval for non-existent entity"""
        migration_module.initialize()
        
        result = migration_module.get_domain_entity("nonexistent")
        assert not result.success
        assert "Work item not found" in result.error
    
    # ========== SHUTDOWN TESTS ==========
    
    def test_module_shutdown(self, migration_module):
        """Test graceful module shutdown"""
        migration_module.initialize()
        
        # Add some test data
        migration_module._work_item_cache["test"] = "data"
        migration_module._id_mapping[1] = 2
        
        result = migration_module.shutdown()
        assert result.success, f"Shutdown failed: {result.error}"
        assert not migration_module._initialized
        assert len(migration_module._work_item_cache) == 0
        assert len(migration_module._id_mapping) == 0


class TestWorkItemQueryBuilder:
    """Test suite for Work Item Query Builder utility"""
    
    def test_build_all_work_items_query(self):
        """Test building query for all work items"""
        query = WorkItemQueryBuilder.build_all_work_items_query("TestProject")
        assert "TestProject" in query
        assert "SELECT" in query
        assert "FROM workitems" in query
        assert "ORDER BY [System.Id]" in query
    
    def test_build_work_items_by_type_query(self):
        """Test building query for specific work item types"""
        types = ["Bug", "User Story", "Task"]
        query = WorkItemQueryBuilder.build_work_items_by_type_query("TestProject", types)
        assert "TestProject" in query
        assert "Bug" in query
        assert "User Story" in query
        assert "Task" in query
        assert "[System.WorkItemType] IN" in query
    
    def test_build_work_items_by_area_query(self):
        """Test building query for specific area path"""
        area_path = "\\TestProject\\Development"
        query = WorkItemQueryBuilder.build_work_items_by_area_query("TestProject", area_path)
        assert "TestProject" in query
        assert area_path in query
        assert "[System.AreaPath] UNDER" in query


class TestMigrationValidator:
    """Test suite for Migration Validator utility"""
    
    def test_validate_work_item_fields_success(self):
        """Test successful work item field validation"""
        work_item = WorkItemData(
            id=1001,
            title="Test",
            work_item_type="Bug",
            state="New",
            fields={
                "System.Title": "Test",
                "System.State": "New",
                "Required.Field": "Value"
            },
            revisions=[],
            attachments=[],
            links=[]
        )
        
        required_fields = ["System.Title", "System.State", "Required.Field"]
        result = MigrationValidator.validate_work_item_fields(work_item, required_fields)
        assert result.success
    
    def test_validate_work_item_fields_missing(self):
        """Test work item field validation with missing fields"""
        work_item = WorkItemData(
            id=1001,
            title="Test",
            work_item_type="Bug",
            state="New",
            fields={
                "System.Title": "Test",
                # Missing System.State and Required.Field
            },
            revisions=[],
            attachments=[],
            links=[]
        )
        
        required_fields = ["System.Title", "System.State", "Required.Field"]
        result = MigrationValidator.validate_work_item_fields(work_item, required_fields)
        assert not result.success
        assert "Missing required fields" in result.error
    
    def test_validate_revision_history_success(self):
        """Test successful revision history validation"""
        revisions = [
            RevisionData(1, datetime.utcnow(), "user1", {}, "Rev 1"),
            RevisionData(2, datetime.utcnow(), "user2", {}, "Rev 2"),
            RevisionData(3, datetime.utcnow(), "user3", {}, "Rev 3")
        ]
        
        result = MigrationValidator.validate_revision_history(revisions)
        assert result.success
    
    def test_validate_revision_history_invalid_sequence(self):
        """Test revision history validation with invalid sequence"""
        revisions = [
            RevisionData(1, datetime.utcnow(), "user1", {}, "Rev 1"),
            RevisionData(3, datetime.utcnow(), "user2", {}, "Rev 3"),  # Missing revision 2
            RevisionData(4, datetime.utcnow(), "user3", {}, "Rev 4")
        ]
        
        result = MigrationValidator.validate_revision_history(revisions)
        assert not result.success
        assert "Invalid revision sequence" in result.error
    
    def test_validate_empty_revision_history(self):
        """Test validation of empty revision history"""
        result = MigrationValidator.validate_revision_history([])
        assert result.success


# ========== PERFORMANCE TESTS ==========

class TestPerformance:
    """Performance and scalability tests"""
    
    @pytest.mark.asyncio
    async def test_batch_processing(self, migration_module):
        """Test batch processing of multiple work items"""
        migration_module.initialize()
        
        # Create multiple work items
        work_items = []
        for i in range(25):  # Test with 25 items (should create 3 batches of 10)
            work_item = WorkItemData(
                id=2000 + i,
                title=f"Batch Test Item {i}",
                work_item_type="Task",
                state="New",
                fields={"System.Title": f"Batch Test Item {i}"},
                revisions=[],
                attachments=[],
                links=[]
            )
            work_items.append(work_item)
        
        options = WorkItemMigrationOptions()
        await migration_module._migrate_work_items_batch(work_items, options)
        
        stats = migration_module.get_migration_statistics()
        assert stats.migrated_items == 25
    
    @pytest.mark.asyncio
    async def test_large_attachment_handling(self, migration_module):
        """Test handling of large attachments"""
        migration_module.initialize()
        
        # Test attachment size validation
        large_attachment = AttachmentData(
            id="large-001",
            name="large_file.zip",
            size=150 * 1024 * 1024,  # 150MB
            url="https://example.com/large",
            content_type="application/zip",
            created_date=datetime.utcnow(),
            created_by="test@example.com"
        )
        
        work_item = WorkItemData(
            id=3001,
            title="Test with Large Attachment",
            work_item_type="Bug",
            state="New",
            fields={},
            revisions=[],
            attachments=[large_attachment],
            links=[]
        )
        
        # This should fail validation due to size
        result = await migration_module.migrate_work_item(work_item)
        assert not result.success
        assert "exceeds size limit" in result.error


# ========== ERROR HANDLING TESTS ==========

class TestErrorHandling:
    """Error handling and recovery tests"""
    
    @pytest.mark.asyncio
    async def test_network_failure_simulation(self, migration_module, sample_work_item):
        """Test handling of network failures during migration"""
        migration_module.initialize()
        
        # Mock network failure
        with patch.object(migration_module, '_create_target_work_item', side_effect=Exception("Network timeout")):
            result = await migration_module.migrate_work_item(sample_work_item)
            assert not result.success
            assert "Network timeout" in result.error
            
            # Check failure was recorded
            assert len(migration_module._failed_items) == 1
            assert migration_module._failed_items[0].source_id == sample_work_item.id
    
    def test_invalid_business_rule(self, migration_module):
        """Test handling of invalid business rule"""
        migration_module.initialize()
        
        result = migration_module.apply_business_rule("nonexistent_rule", {})
        assert not result.success
        assert "Unknown business rule" in result.error
    
    def test_uninitialized_module_operation(self, migration_module, migration_input):
        """Test operation on uninitialized module"""
        # Don't initialize the module
        
        result = asyncio.run(migration_module.execute_primary_operation(migration_input))
        assert not result.success
        assert "Module not initialized" in result.error


# ========== INTEGRATION TESTS ==========

class TestIntegration:
    """Integration tests for module interactions"""
    
    @pytest.mark.asyncio
    async def test_field_mapping_integration(self, migration_module):
        """Test integration with field mapping"""
        migration_module.initialize()
        
        work_items = [
            WorkItemData(
                id=4001,
                title="Field Mapping Test",
                work_item_type="Bug",
                state="New",
                fields={"Source.Field": "Test Value"},
                revisions=[],
                attachments=[],
                links=[]
            )
        ]
        
        field_mappings = [
            FieldMapping(
                source_field="Source.Field",
                target_field="Target.Field",
                transformation_type="direct"
            )
        ]
        
        enrichers = []
        
        result = await migration_module._apply_transformations(work_items, field_mappings, enrichers)
        assert len(result) == 1
        assert "Target.Field" in result[0].fields
        assert result[0].fields["Target.Field"] == "Test Value"
    
    @pytest.mark.asyncio
    async def test_enricher_integration(self, migration_module):
        """Test integration with enrichers"""
        migration_module.initialize()
        
        work_items = [
            WorkItemData(
                id=4002,
                title="Enricher Test",
                work_item_type="Bug",
                state="New",
                fields={"System.Description": "Original description"},
                revisions=[
                    RevisionData(1, datetime.utcnow(), "original@example.com", {}, "")
                ],
                attachments=[],
                links=[]
            )
        ]
        
        enrichers = [
            EnricherConfig(enricher_type="signature_footer", enabled=True),
            EnricherConfig(enricher_type="user_mapping", enabled=True)
        ]
        
        result = await migration_module._apply_transformations(work_items, [], enrichers)
        assert len(result) == 1
        
        # Check signature footer was added
        description = result[0].fields["System.Description"]
        assert "[Migrated by Azure DevOps Migration Tools]" in description
        
        # Check user mapping was applied
        assert result[0].revisions[0].changed_by != "original@example.com"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])