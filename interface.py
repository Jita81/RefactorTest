"""
Interface definition for work-item-migration
"""

from abc import ABC, abstractmethod
from typing import Dict, Any


from work_item_types import (
    WorkItemMigrationConfig, WorkItemMigrationInput, WorkItemMigrationOutput, 
    OperationResult, DomainEntity, WorkItemData, MigrationStatistics,
    AttachmentData, LinkData
)


class WorkItemMigrationInterface(ABC):
    """
    Interface for work-item-migration module
    Type: CORE
    
    Defines the contract that all work-item-migration implementations must follow.
    """
    
    @abstractmethod
    def initialize(self) -> OperationResult:
        """
        Initialize the module
        
        Returns:
            OperationResult indicating success or failure
        """
        pass
    
    
    @abstractmethod
    def execute_primary_operation(self, input_data: WorkItemMigrationInput) -> OperationResult[WorkItemMigrationOutput]:
        """
        Execute the primary business operation
        
        Args:
            input_data: Input data for the operation
            
        Returns:
            OperationResult containing the operation output or error
        """
        pass
    
    @abstractmethod
    def get_domain_entity(self, entity_id: str) -> OperationResult[DomainEntity]:
        """
        Retrieve a domain entity by ID
        
        Args:
            entity_id: Unique identifier for the entity
            
        Returns:
            OperationResult containing the domain entity or error
        """
        pass
    
    @abstractmethod
    def apply_business_rule(self, rule_name: str, context: Dict[str, Any]) -> OperationResult:
        """
        Apply a specific business rule
        
        Args:
            rule_name: Name of the business rule to apply
            context: Context data for rule evaluation
            
        Returns:
            OperationResult indicating rule application success or failure
        """
        pass
    
    @abstractmethod
    async def query_work_items(self, query: str) -> OperationResult[list[WorkItemData]]:
        """
        Execute WIQL query to retrieve work items from source
        
        Args:
            query: WIQL query string
            
        Returns:
            OperationResult containing list of work items or error
        """
        pass
    
    @abstractmethod
    async def migrate_work_item(self, work_item: WorkItemData) -> OperationResult[int]:
        """
        Migrate a single work item to target project
        
        Args:
            work_item: Work item data to migrate
            
        Returns:
            OperationResult containing target work item ID or error
        """
        pass
    
    @abstractmethod
    async def migrate_attachments(self, work_item_id: int, attachments: list[AttachmentData]) -> OperationResult[int]:
        """
        Migrate attachments for a work item
        
        Args:
            work_item_id: Target work item ID
            attachments: List of attachments to migrate
            
        Returns:
            OperationResult containing number of migrated attachments or error
        """
        pass
    
    @abstractmethod
    async def migrate_links(self, work_item_links: list[LinkData]) -> OperationResult[int]:
        """
        Migrate work item links and relationships
        
        Args:
            work_item_links: List of links to migrate
            
        Returns:
            OperationResult containing number of migrated links or error
        """
        pass
    
    @abstractmethod
    def get_migration_statistics(self) -> MigrationStatistics:
        """
        Get current migration statistics
        
        Returns:
            Current migration statistics
        """
        pass
    
    @abstractmethod
    def get_health_status(self) -> Dict[str, Any]:
        """
        Get the current health status of the module
        
        Returns:
            Dictionary containing health status information
        """
        pass
    
    @abstractmethod
    def shutdown(self) -> OperationResult:
        """
        Gracefully shutdown the module
        
        Returns:
            OperationResult indicating shutdown success or failure
        """
        pass