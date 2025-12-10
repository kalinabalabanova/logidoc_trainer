"""
PDF processing service for LogiDoc Trainer.
"""

import io
import base64
from typing import List, Optional, Tuple
from pathlib import Path

try:
    from pdf2image import convert_from_bytes
    from PIL import Image
    PDF_PROCESSING_AVAILABLE = True
except ImportError:
    PDF_PROCESSING_AVAILABLE = False

from ..config.logging import LoggerMixin


class PDFProcessor(LoggerMixin):
    """
    PDF processing service for converting PDFs to images.
    
    Handles in-memory PDF to image conversion for visual analysis
    by ChatGPT vision API.
    """
    
    def __init__(self, dpi: int = 200, max_pages: int = 5):
        """
        Initialize PDF processor.
        
        Args:
            dpi: Resolution for PDF to image conversion
            max_pages: Maximum number of pages to process per PDF
        """
        self.dpi = dpi
        self.max_pages = max_pages
        
        if not PDF_PROCESSING_AVAILABLE:
            self.logger.warning(
                "PDF processing libraries not available. Install pdf2image and Pillow."
            )
        else:
            self.logger.info(
                "PDF processor initialized",
                dpi=dpi,
                max_pages=max_pages
            )
    
    def is_available(self) -> bool:
        """
        Check if PDF processing is available.
        
        Returns:
            True if pdf2image, Pillow, and poppler are available
        """
        if not PDF_PROCESSING_AVAILABLE:
            return False
        
        # Test if poppler is available by trying a minimal conversion
        try:
            # Create a minimal PDF content for testing
            test_pdf = b'%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj 3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]>>endobj xref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \ntrailer<</Size 4/Root 1 0 R>>\nstartxref\n178\n%%EOF'
            convert_from_bytes(test_pdf, dpi=72, first_page=1, last_page=1)
            return True
        except Exception as e:
            error_msg = str(e).lower()
            if 'poppler' in error_msg or 'page count' in error_msg:
                self.logger.error(
                    "Poppler not installed or not in PATH",
                    error=str(e),
                    install_instructions={
                        "macOS": "brew install poppler",
                        "Ubuntu/Debian": "sudo apt-get install poppler-utils",
                        "CentOS/RHEL": "sudo yum install poppler-utils"
                    }
                )
            return False
    
    def convert_pdf_to_images(self, pdf_content: bytes, file_name: str) -> List[Tuple[bytes, str]]:
        """
        Convert PDF content to a list of images.
        
        Args:
            pdf_content: Raw PDF file content
            file_name: Original PDF filename for logging
            
        Returns:
            List of tuples containing (image_bytes, mime_type)
            
        Raises:
            RuntimeError: If PDF processing libraries are not available
            Exception: If PDF conversion fails
        """
        if not self.is_available():
            raise RuntimeError(
                "PDF processing not available. Install required libraries: "
                "pip install pdf2image Pillow"
            )
        
        try:
            self.logger.debug("Converting PDF to images", file=file_name)
            
            # Convert PDF bytes to images
            images = convert_from_bytes(
                pdf_content,
                dpi=self.dpi,
                first_page=1,
                last_page=self.max_pages,
                fmt='PNG'
            )
            
            if not images:
                raise ValueError("No pages found in PDF")
            
            # Convert PIL images to bytes
            image_data = []
            for i, image in enumerate(images):
                # Convert to RGB if necessary (for JPEG compatibility)
                if image.mode != 'RGB':
                    image = image.convert('RGB')
                
                # Save image to bytes buffer
                img_buffer = io.BytesIO()
                image.save(img_buffer, format='PNG', optimize=True)
                img_bytes = img_buffer.getvalue()
                
                image_data.append((img_bytes, 'image/png'))
                
                self.logger.debug(
                    "Converted PDF page to image",
                    file=file_name,
                    page=i + 1,
                    size_bytes=len(img_bytes)
                )
            
            self.logger.info(
                "PDF conversion completed",
                file=file_name,
                pages_converted=len(image_data),
                total_size_mb=sum(len(data[0]) for data in image_data) / (1024 * 1024)
            )
            
            return image_data
            
        except Exception as e:
            self.logger.error(
                "PDF conversion failed",
                file=file_name,
                error=str(e)
            )
            raise
    
    def convert_pdf_to_base64_images(self, pdf_content: bytes, file_name: str) -> List[str]:
        """
        Convert PDF to base64-encoded images for API transmission.
        
        Args:
            pdf_content: Raw PDF file content
            file_name: Original PDF filename for logging
            
        Returns:
            List of base64-encoded image strings
            
        Raises:
            RuntimeError: If PDF processing libraries are not available
            Exception: If PDF conversion fails
        """
        image_data = self.convert_pdf_to_images(pdf_content, file_name)
        
        base64_images = []
        for img_bytes, mime_type in image_data:
            base64_content = base64.b64encode(img_bytes).decode('utf-8')
            base64_images.append(base64_content)
        
        return base64_images
    
    def get_pdf_info(self, pdf_content: bytes, file_name: str) -> dict:
        """
        Get basic information about a PDF.
        
        Args:
            pdf_content: Raw PDF file content
            file_name: Original PDF filename for logging
            
        Returns:
            Dictionary with PDF information
        """
        if not self.is_available():
            return {
                "pages": 0,
                "processable": False,
                "error": "PDF processing libraries not available"
            }
        
        try:
            # Quick conversion to count pages
            images = convert_from_bytes(
                pdf_content,
                dpi=72,  # Low DPI for quick processing
                first_page=1,
                last_page=1
            )
            
            # Get total page count (this is a simplified approach)
            # For more accurate page counting, we'd need a different library
            return {
                "pages": min(len(images), self.max_pages),
                "processable": True,
                "max_pages_limit": self.max_pages,
                "dpi": self.dpi
            }
            
        except Exception as e:
            self.logger.warning(
                "Could not get PDF info",
                file=file_name,
                error=str(e)
            )
            return {
                "pages": 0,
                "processable": False,
                "error": str(e)
            }
    
    def validate_pdf(self, pdf_content: bytes, file_name: str) -> bool:
        """
        Validate if PDF content is processable.
        
        Args:
            pdf_content: Raw PDF file content
            file_name: Original PDF filename for logging
            
        Returns:
            True if PDF can be processed
        """
        if not self.is_available():
            return False
        
        try:
            # Check PDF header
            if not pdf_content.startswith(b'%PDF-'):
                self.logger.debug("Invalid PDF header", file=file_name)
                return False
            
            # Try to get basic info
            info = self.get_pdf_info(pdf_content, file_name)
            return info.get("processable", False)
            
        except Exception as e:
            self.logger.debug(
                "PDF validation failed",
                file=file_name,
                error=str(e)
            )
            return False
