"""
Input validation utilities.
"""

import re
from typing import List, Optional, Dict, Any


def validate_filename(filename: str) -> bool:
    """Validate filename for security and compatibility."""
    if not filename or len(filename) > 255:
        return False
    
    # Check for dangerous patterns
    dangerous_patterns = [
        r'\.\./',  # Path traversal
        r'^\.',    # Hidden files
        r'[<>:"|?*]',  # Windows forbidden characters
        r'[\x00-\x1f]',  # Control characters
    ]
    
    for pattern in dangerous_patterns:
        if re.search(pattern, filename):
            return False
    
    return True


def validate_category_name(name: str) -> Dict[str, Any]:
    """
    Validate category name.
    
    Returns:
        Dict with 'valid' bool and 'message' string
    """
    if not name or not name.strip():
        return {"valid": False, "message": "Category name cannot be empty"}
    
    name = name.strip()
    
    if len(name) < 2:
        return {"valid": False, "message": "Category name must be at least 2 characters long"}
    
    if len(name) > 50:
        return {"valid": False, "message": "Category name must be less than 50 characters"}
    
    # Check for forbidden characters
    if re.search(r'[<>:"|?*\\\/]', name):
        return {"valid": False, "message": "Category name contains forbidden characters"}
    
    return {"valid": True, "message": "Valid category name"}


def validate_query(query: str) -> Dict[str, Any]:
    """
    Validate search query.
    
    Returns:
        Dict with 'valid' bool and 'message' string
    """
    if not query or not query.strip():
        return {"valid": False, "message": "Query cannot be empty"}
    
    query = query.strip()
    
    if len(query) < 3:
        return {"valid": False, "message": "Query must be at least 3 characters long"}
    
    if len(query) > 1000:
        return {"valid": False, "message": "Query is too long (max 1000 characters)"}
    
    return {"valid": True, "message": "Valid query"}


def validate_file_extension(filename: str, allowed_extensions: set) -> bool:
    """Check if file has allowed extension."""
    if not filename or '.' not in filename:
        return False
    
    extension = filename.split('.')[-1].lower()
    return extension in allowed_extensions


def sanitize_input(text: str, max_length: Optional[int] = None) -> str:
    """Sanitize user input by removing dangerous characters."""
    if not text:
        return ""
    
    # Remove control characters and normalize whitespace
    sanitized = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    sanitized = re.sub(r'\s+', ' ', sanitized).strip()
    
    if max_length:
        sanitized = sanitized[:max_length]
    
    return sanitized


def validate_uuid(uuid_string: str) -> bool:
    """Validate UUID format."""
    uuid_pattern = re.compile(
        r'^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$',
        re.IGNORECASE
    )
    return bool(uuid_pattern.match(uuid_string))


def validate_json_structure(data: Any, required_fields: List[str]) -> Dict[str, Any]:
    """
    Validate JSON data structure.
    
    Args:
        data: Data to validate
        required_fields: List of required field names
    
    Returns:
        Dict with 'valid' bool and 'message' string
    """
    if not isinstance(data, dict):
        return {"valid": False, "message": "Data must be a dictionary"}
    
    missing_fields = [field for field in required_fields if field not in data]
    if missing_fields:
        return {
            "valid": False, 
            "message": f"Missing required fields: {', '.join(missing_fields)}"
        }
    
    return {"valid": True, "message": "Valid JSON structure"}