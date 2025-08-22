"""
Contract tests for Work Item Migration Module
Tests the interface contracts and data structure integrity
"""

import pytest
from datetime import datetime
from typing import List
import asyncio

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from interface import WorkItemMigrationInterface
from core import WorkItemMigrationModule
from work_item_types import (
    WorkItemMigrationConfig, WorkItemMigrationInput, WorkItemMigrationOutput,
    WorkItemData, RevisionData, AttachmentData, LinkData, FieldMapping, 
    EnricherConfig, WorkItemMigrationOptions, OperationResult, DomainEntity,
    MigratedWorkItem, FailedWorkItem, MigrationStatistics
)


class TestInterfaceContracts:
    """Test interface contract compliance"""
    
    @pytest.fixture
    def config(self):
        return WorkItemMigrationConfig(domain="work-item-migration")
    
    @pytest.fixture
    def module(self, config):
        return WorkItemMigrationModule(config)
    
    def test_interface_implementation(self, module):
        """Test that module correctly implements interface"""
        assert isinstance(module, WorkItemMigrationInterface)
        
        # Check all required methods exist
        assert hasattr(module, 'initialize')
        assert hasattr(module, 'execute_primary_operation')
        assert hasattr(module, 'query_work_items')
        assert hasattr(module, 'migrate_work_item')
        assert hasattr(module, 'migrate_attachments')
        assert hasattr(module, 'migrate_links')
        assert hasattr(module, 'get_domain_entity')
        assert hasattr(module, 'apply_business_rule')
        assert hasattr(module, 'get_migration_statistics')
        assert hasattr(module, 'get_health_status')
        assert hasattr(module, 'shutdown')
    
    def test_initialize_contract(self, module):
        """Test initialize method contract"""
        result = module.initialize()
        assert isinstance(result, OperationResult)
        assert isinstance(result.success, bool)
        if not result.success:
            assert isinstance(result.error, str)
    
    @pytest.mark.asyncio
    async def test_execute_primary_operation_contract(self, module):
        """Test execute_primary_operation method contract"""
        module.initialize()
        
        input_data = WorkItemMigrationInput(
            source_query="SELECT [System.Id] FROM workitems",
            target_project="TargetProject",
            field_mappings=[],
            enrichers=[],
            options=WorkItemMigrationOptions()
        )
        
        result = await module.execute_primary_operation(input_data)
        assert isinstance(result, OperationResult)
        assert isinstance(result.success, bool)
        
        if result.success:
            assert isinstance(result.data, WorkItemMigrationOutput)
            assert isinstance(result.data.migrated_items, list)
            assert isinstance(result.data.failed_items, list)
            assert isinstance(result.data.statistics, MigrationStatistics)
            assert isinstance(result.data.warnings, list)


class TestDataStructureContracts:
    """Test data structure contracts and integrity"""
    
    def test_work_item_data_structure(self):
        """Test WorkItemData structure integrity"""
        work_item = WorkItemData(
            id=1001,
            title="Test Item",
            work_item_type="Bug",
            state="New",
            fields={"System.Title": "Test Item"},
            revisions=[],
            attachments=[],
            links=[]
        )
        
        # Test required fields
        assert hasattr(work_item, 'id')
        assert hasattr(work_item, 'title')
        assert hasattr(work_item, 'work_item_type')
        assert hasattr(work_item, 'state')
        assert hasattr(work_item, 'fields')
        assert hasattr(work_item, 'revisions')
        assert hasattr(work_item, 'attachments')
        assert hasattr(work_item, 'links')
        
        # Test data types
        assert isinstance(work_item.id, int)
        assert isinstance(work_item.title, str)
        assert isinstance(work_item.fields, dict)
        assert isinstance(work_item.revisions, list)
        assert isinstance(work_item.attachments, list)
        assert isinstance(work_item.links, list)
    
    def test_operation_result_structure(self):
        """Test OperationResult structure integrity"""
        # Test success result
        success_result = OperationResult.success("test data")
        assert success_result.success == True
        assert success_result.data == "test data"
        assert success_result.error is None
        
        # Test error result
        error_result = OperationResult.error("test error", "ERROR_CODE")
        assert error_result.success == False
        assert error_result.data is None
        assert error_result.error == "test error"
        assert error_result.error_code == "ERROR_CODE"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
