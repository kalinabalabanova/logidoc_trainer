"""
File processing service for LogiDoc Trainer.
"""

import os
import mimetypes
from pathlib import Path
from typing import List, Iterator, Optional, Set
from dataclasses import dataclass
from datetime import datetime

from ..config.logging import LoggerMixin


@dataclass
class FileInfo:
    """Information about a discovered file."""
    
    path: Path
    name: str
    size_bytes: int
    modified_at: datetime
    mime_type: Optional[str]
    extension: str
    
    @property
    def size_mb(self) -> float:
        """Get file size in megabytes."""
        return self.size_bytes / (1024 * 1024)


class FileProcessor(LoggerMixin):
    """
    File discovery and validation service.
    
    Handles recursive directory scanning, file format validation,
    and file metadata extraction.
    """
    
    def __init__(self, supported_formats: List[str], max_file_size_mb: int = 50):
        """
        Initialize file processor.
        
        Args:
            supported_formats: List of supported file extensions (e.g., ['.pdf', '.jpg'])
            max_file_size_mb: Maximum file size in megabytes
        """
        self.supported_formats = {fmt.lower() for fmt in supported_formats}
        self.max_file_size_bytes = max_file_size_mb * 1024 * 1024
        self.logger.info(
            "FileProcessor initialized",
            supported_formats=list(self.supported_formats),
            max_file_size_mb=max_file_size_mb
        )
    
    def discover_files(self, directory: Path, resume_from: Optional[str] = None) -> Iterator[FileInfo]:
        """
        Recursively discover supported files in directory.
        
        Args:
            directory: Directory to scan
            resume_from: Optional filename to resume from
            
        Yields:
            FileInfo objects for valid files
            
        Raises:
            ValueError: If directory doesn't exist or isn't accessible
        """
        if not directory.exists():
            raise ValueError(f"Directory does not exist: {directory}")
        
        if not directory.is_dir():
            raise ValueError(f"Path is not a directory: {directory}")
        
        self.logger.info("Starting file discovery", directory=str(directory), resume_from=resume_from)
        
        total_files = 0
        valid_files = 0
        skipped_files = 0
        resume_found = resume_from is None  # If no resume point, start immediately
        
        try:
            # Get all files recursively and sort for consistent ordering
            all_files = sorted(directory.rglob("*"))
            
            for file_path in all_files:
                if not file_path.is_file():
                    continue
                
                total_files += 1
                
                # Handle resume functionality
                if not resume_found:
                    if file_path.name == resume_from:
                        resume_found = True
                        self.logger.info("Resume point found", file=file_path.name)
                    else:
                        continue
                
                # Validate file
                try:
                    file_info = self._create_file_info(file_path)
                    
                    if self._is_valid_file(file_info):
                        valid_files += 1
                        self.logger.debug("Valid file discovered", file=file_info.name, size_mb=file_info.size_mb)
                        yield file_info
                    else:
                        skipped_files += 1
                        
                except Exception as e:
                    skipped_files += 1
                    self.logger.warning("Failed to process file", file=str(file_path), error=str(e))
        
        except Exception as e:
            self.logger.error("File discovery failed", directory=str(directory), error=str(e))
            raise
        
        self.logger.info(
            "File discovery completed",
            total_files=total_files,
            valid_files=valid_files,
            skipped_files=skipped_files
        )
    
    def _create_file_info(self, file_path: Path) -> FileInfo:
        """
        Create FileInfo object from file path.
        
        Args:
            file_path: Path to file
            
        Returns:
            FileInfo object
            
        Raises:
            OSError: If file cannot be accessed
        """
        try:
            stat = file_path.stat()
            mime_type, _ = mimetypes.guess_type(str(file_path))
            
            return FileInfo(
                path=file_path,
                name=file_path.name,
                size_bytes=stat.st_size,
                modified_at=datetime.fromtimestamp(stat.st_mtime),
                mime_type=mime_type,
                extension=file_path.suffix.lower()
            )
        except OSError as e:
            raise OSError(f"Cannot access file {file_path}: {e}")
    
    def _is_valid_file(self, file_info: FileInfo) -> bool:
        """
        Validate if file meets processing criteria.
        
        Args:
            file_info: File information
            
        Returns:
            True if file is valid for processing
        """
        # Check file extension
        if file_info.extension not in self.supported_formats:
            self.logger.debug(
                "File skipped: unsupported format",
                file=file_info.name,
                extension=file_info.extension
            )
            return False
        
        # Check file size
        if file_info.size_bytes > self.max_file_size_bytes:
            self.logger.debug(
                "File skipped: too large",
                file=file_info.name,
                size_mb=file_info.size_mb,
                max_size_mb=self.max_file_size_bytes / (1024 * 1024)
            )
            return False
        
        # Check if file is readable
        try:
            with open(file_info.path, 'rb') as f:
                # Try to read first few bytes
                f.read(1024)
        except (OSError, PermissionError) as e:
            self.logger.debug("File skipped: not readable", file=file_info.name, error=str(e))
            return False
        
        return True
    
    def validate_file_format(self, file_info: FileInfo) -> bool:
        """
        Perform additional format-specific validation.
        
        Args:
            file_info: File information
            
        Returns:
            True if file format is valid
        """
        try:
            if file_info.extension == '.pdf':
                return self._validate_pdf(file_info.path)
            elif file_info.extension in ['.jpg', '.jpeg', '.png', '.tiff']:
                return self._validate_image(file_info.path)
            elif file_info.extension == '.txt':
                return self._validate_text(file_info.path)
            elif file_info.extension == '.docx':
                return self._validate_docx(file_info.path)
            else:
                return True  # Unknown format, assume valid
                
        except Exception as e:
            self.logger.warning("Format validation failed", file=file_info.name, error=str(e))
            return False
    
    def _validate_pdf(self, file_path: Path) -> bool:
        """Validate PDF file format."""
        try:
            with open(file_path, 'rb') as f:
                header = f.read(5)
                return header == b'%PDF-'
        except Exception:
            return False
    
    def _validate_image(self, file_path: Path) -> bool:
        """Validate image file format."""
        try:
            # Basic validation - check file headers
            with open(file_path, 'rb') as f:
                header = f.read(10)
                
            # Check common image signatures
            if header.startswith(b'\xff\xd8\xff'):  # JPEG
                return True
            elif header.startswith(b'\x89PNG\r\n\x1a\n'):  # PNG
                return True
            elif header.startswith(b'II*\x00') or header.startswith(b'MM\x00*'):  # TIFF
                return True
            
            return False
        except Exception:
            return False
    
    def _validate_text(self, file_path: Path) -> bool:
        """Validate text file format."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                # Try to read first line
                f.readline()
            return True
        except (UnicodeDecodeError, Exception):
            return False
    
    def _validate_docx(self, file_path: Path) -> bool:
        """Validate DOCX file format."""
        try:
            with open(file_path, 'rb') as f:
                header = f.read(4)
                # DOCX files are ZIP archives
                return header == b'PK\x03\x04'
        except Exception:
            return False
    
    def get_processing_stats(self, files: List[FileInfo]) -> dict:
        """
        Get statistics about files to be processed.
        
        Args:
            files: List of file information
            
        Returns:
            Dictionary with processing statistics
        """
        if not files:
            return {
                "total_files": 0,
                "total_size_mb": 0.0,
                "formats": {},
                "avg_size_mb": 0.0
            }
        
        total_size = sum(f.size_bytes for f in files)
        formats = {}
        
        for file_info in files:
            ext = file_info.extension
            if ext not in formats:
                formats[ext] = 0
            formats[ext] += 1
        
        return {
            "total_files": len(files),
            "total_size_mb": total_size / (1024 * 1024),
            "formats": formats,
            "avg_size_mb": (total_size / len(files)) / (1024 * 1024)
        }
