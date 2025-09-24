"""
File operation utilities.
"""

import os
import shutil
from typing import List, Optional


def ensure_directory_exists(path: str) -> None:
    """Create directory if it doesn't exist."""
    os.makedirs(path, exist_ok=True)


def safe_filename(filename: str) -> str:
    """Create a safe filename by removing/replacing dangerous characters."""
    # Remove path separators and other dangerous characters
    dangerous_chars = ['/', '\\', ':', '*', '?', '"', '<', '>', '|']
    safe_name = filename
    for char in dangerous_chars:
        safe_name = safe_name.replace(char, '_')
    return safe_name


def get_file_extension(filename: str) -> str:
    """Get file extension in lowercase."""
    return filename.split('.')[-1].lower() if '.' in filename else ''


def is_allowed_file(filename: str, allowed_extensions: set) -> bool:
    """Check if file has an allowed extension."""
    return get_file_extension(filename) in allowed_extensions


def get_file_size(file_path: str) -> int:
    """Get file size in bytes."""
    try:
        return os.path.getsize(file_path)
    except OSError:
        return 0


def list_files_in_directory(directory: str, extensions: Optional[List[str]] = None) -> List[str]:
    """List files in directory, optionally filtered by extensions."""
    if not os.path.exists(directory):
        return []
    
    files = []
    for filename in os.listdir(directory):
        file_path = os.path.join(directory, filename)
        if os.path.isfile(file_path):
            if extensions is None or get_file_extension(filename) in extensions:
                files.append(filename)
    
    return sorted(files)


def remove_file_safely(file_path: str) -> bool:
    """Remove file safely, return True if successful."""
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
            return True
        return False
    except OSError:
        return False


def move_file_safely(src: str, dst: str) -> bool:
    """Move file safely, return True if successful."""
    try:
        # Ensure destination directory exists
        ensure_directory_exists(os.path.dirname(dst))
        shutil.move(src, dst)
        return True
    except (OSError, shutil.Error):
        return False


def copy_file_safely(src: str, dst: str) -> bool:
    """Copy file safely, return True if successful."""
    try:
        # Ensure destination directory exists
        ensure_directory_exists(os.path.dirname(dst))
        shutil.copy2(src, dst)
        return True
    except (OSError, shutil.Error):
        return False


def cleanup_empty_directories(root_path: str) -> int:
    """Remove empty directories recursively. Returns count of removed directories."""
    removed_count = 0
    
    for dirpath, dirnames, filenames in os.walk(root_path, topdown=False):
        # Skip the root directory
        if dirpath == root_path:
            continue
            
        try:
            # Try to remove if empty
            if not dirnames and not filenames:
                os.rmdir(dirpath)
                removed_count += 1
        except OSError:
            # Directory not empty or permission error
            pass
    
    return removed_count