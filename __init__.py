"""
work-item-operations - AI_TODO: Add module description

This module provides AI_TODO: describe what this module provides.
"""

from .core import WorkItemOperationsModule
from .interface import WorkItemOperationsInterface
from .types import (
    WorkItemOperationsConfig,
    
    WorkItemOperationsInput,
    WorkItemOperationsOutput,
    DomainEntity,
    BusinessRule,
    
    OperationResult,
    ModuleStatus
)

# Public API
__all__ = [
    "WorkItemOperationsModule",
    "WorkItemOperationsInterface",
    "WorkItemOperationsConfig",
    
    "WorkItemOperationsInput",
    "WorkItemOperationsOutput",
    "DomainEntity",
    "BusinessRule",
    
    "OperationResult",
    "ModuleStatus"
]

# Version information
__version__ = "1.0.0"
__author__ = "AI_TODO: Add author information"