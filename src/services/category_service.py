"""
Category management service for CRUD operations on categories.
"""

import json
import os
from typing import List, Dict, Any

from ..config.settings import settings
from ..models.entities import Category
from ..utils.exceptions import CategoryError
from ..utils.logging_utils import get_logger, log_error
from ..utils.validation import validate_category_name, validate_uuid
from ..utils.file_utils import ensure_directory_exists

logger = get_logger(__name__)


class CategoryManager:
    """Service for managing document categories."""
    
    def __init__(self):
        """Initialize category manager."""
        self.categories: Dict[str, Category] = {}
        
        # Ensure data directory exists
        ensure_directory_exists(settings.data_dir)
        
        # Load existing categories
        self._load_categories()
        logger.info(f"Category manager initialized with {len(self.categories)} categories")
    
    def _load_categories(self) -> None:
        """Load categories from JSON file."""
        try:
            if not os.path.exists(settings.categories_file):
                logger.info("No categories file found, starting with empty categories")
                return
            
            with open(settings.categories_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Handle legacy format (simple list of strings)
            if isinstance(data, list):
                logger.info(f"Migrating legacy category format: {data}")
                self.categories = {}
                for category_name in data:
                    category = Category.create_new(category_name)
                    self.categories[category.id] = category
                
                # Save the migrated format immediately
                self._save_categories()
                logger.info(f"Migrated to new category format with {len(self.categories)} categories")
                return
            
            # Handle new format (dictionary with UUIDs)
            elif isinstance(data, dict):
                self.categories = {}
                for category_id, category_data in data.items():
                    try:
                        category = Category.from_dict(category_data)
                        self.categories[category_id] = category
                    except Exception as e:
                        log_error(logger, f"Error loading category {category_id}", e)
                        continue
                
                category_names = [cat.name for cat in self.categories.values()]
                logger.info(f"Loaded categories: {category_names}")
                return
            
        except Exception as e:
            log_error(logger, "Error loading categories", e)
            self.categories = {}
    
    def _save_categories(self) -> None:
        """Save categories to JSON file."""
        try:
            # Convert categories to dictionary format for JSON
            categories_dict = {}
            for category_id, category in self.categories.items():
                categories_dict[category_id] = category.to_dict()
            
            with open(settings.categories_file, 'w', encoding='utf-8') as f:
                json.dump(categories_dict, f, indent=2, ensure_ascii=False)
            
            category_names = [cat.name for cat in self.categories.values()]
            logger.info(f"Saved categories: {category_names}")
            
        except Exception as e:
            log_error(logger, "Error saving categories", e)
            raise CategoryError(f"Failed to save categories: {str(e)}")
    
    def create_category(self, name: str, description: str = "") -> Category:
        """
        Create a new category.
        
        Args:
            name: Category name
            description: Category description
        
        Returns:
            Created category
        
        Raises:
            CategoryError: If creation fails or category already exists
        """
        try:
            # Validate category name
            validation = validate_category_name(name)
            if not validation["valid"]:
                raise CategoryError(validation["message"])
            
            name = name.strip()
            
            # Check if category already exists by name
            existing_names = [cat.name.lower() for cat in self.categories.values()]
            if name.lower() in existing_names:
                raise CategoryError(f"Category '{name}' already exists")
            
            # Create new category
            category = Category.create_new(name, description.strip())
            self.categories[category.id] = category
            
            # Create directory for FAISS index
            category_faiss_path = settings.get_faiss_path(name)
            ensure_directory_exists(category_faiss_path)
            
            # Save changes
            self._save_categories()
            
            logger.info(f"Created new category: {name} with ID: {category.id}")
            return category
            
        except Exception as e:
            if isinstance(e, CategoryError):
                raise
            log_error(logger, f"Error creating category {name}", e)
            raise CategoryError(f"Failed to create category: {str(e)}")
    
    def get_category_by_id(self, category_id: str) -> Category:
        """
        Get category by ID.
        
        Args:
            category_id: Category UUID
        
        Returns:
            Category object
        
        Raises:
            CategoryError: If category not found
        """
        if not validate_uuid(category_id):
            raise CategoryError(f"Invalid category ID format: {category_id}")
        
        if category_id not in self.categories:
            raise CategoryError(f"Category with ID '{category_id}' not found")
        
        return self.categories[category_id]
    
    def get_category_by_name(self, name: str) -> Category:
        """
        Get category by name.
        
        Args:
            name: Category name
        
        Returns:
            Category object
        
        Raises:
            CategoryError: If category not found
        """
        name = name.strip()
        for category in self.categories.values():
            if category.name.lower() == name.lower():
                return category
        
        raise CategoryError(f"Category '{name}' not found")
    
    def get_all_categories(self) -> List[Category]:
        """
        Get all categories.
        
        Returns:
            List of all categories
        """
        return list(self.categories.values())
    
    def get_category_names(self) -> List[str]:
        """
        Get all category names.
        
        Returns:
            List of category names
        """
        return [category.name for category in self.categories.values()]
    
    def update_category(self, category_id: str, name: str = None, description: str = None) -> Category:
        """
        Update a category.
        
        Args:
            category_id: Category UUID
            name: New category name (optional)
            description: New category description (optional)
        
        Returns:
            Updated category
        
        Raises:
            CategoryError: If update fails or category not found
        """
        try:
            category = self.get_category_by_id(category_id)
            old_name = category.name
            
            # Update name if provided
            if name is not None:
                name = name.strip()
                if name != category.name:
                    # Validate new name
                    validation = validate_category_name(name)
                    if not validation["valid"]:
                        raise CategoryError(validation["message"])
                    
                    # Check if new name already exists
                    existing_names = [cat.name.lower() for cat in self.categories.values() 
                                    if cat.id != category_id]
                    if name.lower() in existing_names:
                        raise CategoryError(f"Category '{name}' already exists")
                    
                    category.name = name
            
            # Update description if provided
            if description is not None:
                category.description = description.strip()
            
            # Update timestamp
            category.update_timestamp()
            
            # Save changes
            self._save_categories()
            
            logger.info(f"Updated category {category_id}: '{old_name}' -> '{category.name}'")
            return category
            
        except Exception as e:
            if isinstance(e, CategoryError):
                raise
            log_error(logger, f"Error updating category {category_id}", e)
            raise CategoryError(f"Failed to update category: {str(e)}")
    
    def delete_category(self, category_id: str) -> Category:
        """
        Delete a category.
        
        Args:
            category_id: Category UUID
        
        Returns:
            Deleted category
        
        Raises:
            CategoryError: If deletion fails or category not found
        """
        try:
            category = self.get_category_by_id(category_id)
            category_name = category.name
            
            # Remove from categories dictionary
            del self.categories[category_id]
            
            # Save changes
            self._save_categories()
            
            logger.info(f"Deleted category: {category_name} (ID: {category_id})")
            return category
            
        except Exception as e:
            if isinstance(e, CategoryError):
                raise
            log_error(logger, f"Error deleting category {category_id}", e)
            raise CategoryError(f"Failed to delete category: {str(e)}")
    
    def rename_category(self, category_id: str, new_name: str) -> Category:
        """
        Rename a category (convenience method).
        
        Args:
            category_id: Category UUID
            new_name: New category name
        
        Returns:
            Updated category
        """
        return self.update_category(category_id, name=new_name)
    
    def update_document_count(self, category_name: str, count: int, save: bool = True) -> None:
        """
        Update document count for a category.
        
        Args:
            category_name: Category name
            count: New document count
            save: Whether to save changes immediately (default: True)
        """
        try:
            category = self.get_category_by_name(category_name)
            category.document_count = count
            category.update_timestamp()
            if save:
                self._save_categories()
            logger.debug(f"Updated document count for category '{category_name}': {count}")
        except CategoryError:
            logger.warning(f"Could not update document count for non-existent category: {category_name}")
    
    def batch_update_document_counts(self, category_counts: Dict[str, int]) -> None:
        """
        Update document counts for multiple categories in a batch.
        
        Args:
            category_counts: Dictionary mapping category names to counts
        """
        try:
            for category_name, count in category_counts.items():
                self.update_document_count(category_name, count, save=False)
            self._save_categories()
            logger.debug(f"Batch updated document counts for {len(category_counts)} categories")
        except Exception as e:
            log_error(logger, "Error in batch update document counts", e)
    
    def category_exists(self, name: str) -> bool:
        """
        Check if a category exists by name.
        
        Args:
            name: Category name
        
        Returns:
            True if category exists, False otherwise
        """
        try:
            self.get_category_by_name(name)
            return True
        except CategoryError:
            return False
    
    def get_categories_summary(self) -> Dict[str, Any]:
        """
        Get summary information about all categories.
        
        Returns:
            Dictionary with category summary information
        """
        return {
            "total_categories": len(self.categories),
            "category_names": self.get_category_names(),
            "categories_with_details": [category.to_dict() for category in self.categories.values()]
        }
    
    def validate_category_integrity(self) -> Dict[str, Any]:
        """
        Validate the integrity of category data.
        
        Returns:
            Dictionary with validation results
        """
        issues = []
        
        # Check for duplicate names
        names = [cat.name.lower() for cat in self.categories.values()]
        duplicates = [name for name in set(names) if names.count(name) > 1]
        if duplicates:
            issues.append(f"Duplicate category names found: {duplicates}")
        
        # Check for invalid UUIDs
        invalid_ids = [cat_id for cat_id in self.categories.keys() if not validate_uuid(cat_id)]
        if invalid_ids:
            issues.append(f"Invalid category IDs found: {invalid_ids}")
        
        # Check for empty names
        empty_names = [cat.id for cat in self.categories.values() if not cat.name.strip()]
        if empty_names:
            issues.append(f"Categories with empty names: {empty_names}")
        
        return {
            "is_valid": len(issues) == 0,
            "issues": issues,
            "total_categories": len(self.categories)
        }