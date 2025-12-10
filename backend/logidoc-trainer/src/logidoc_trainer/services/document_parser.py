"""
Document Parser service for LogiDoc Trainer.

Extracts text content from various document formats:
- PDF (using pdfplumber)
- DOCX (using python-docx)
- DOC (using antiword or textract fallback)
- TXT (direct read)
- XLSX (using openpyxl)
"""

import io
import subprocess
import tempfile
from pathlib import Path
from typing import Optional, Dict, Any
from dataclasses import dataclass

from ..config.logging import LoggerMixin


# Optional imports with availability flags
try:
    import pdfplumber
    PDF_TEXT_AVAILABLE = True
except ImportError:
    PDF_TEXT_AVAILABLE = False

try:
    from docx import Document as DocxDocument
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

try:
    from openpyxl import load_workbook
    XLSX_AVAILABLE = True
except ImportError:
    XLSX_AVAILABLE = False


@dataclass
class ParsedDocument:
    """Result of document parsing."""
    
    success: bool
    text: str
    metadata: Dict[str, Any]
    error: Optional[str] = None
    page_count: int = 0
    word_count: int = 0
    
    @property
    def has_content(self) -> bool:
        """Check if document has meaningful content."""
        return bool(self.text and len(self.text.strip()) > 10)


class DocumentParser(LoggerMixin):
    """
    Document parsing service for text extraction.
    
    Supports multiple document formats and provides a unified
    interface for text extraction.
    """
    
    SUPPORTED_EXTENSIONS = {'.pdf', '.docx', '.doc', '.txt', '.xlsx', '.xls'}
    
    def __init__(self):
        """Initialize document parser."""
        self._check_dependencies()
        self.logger.info(
            "DocumentParser initialized",
            pdf_available=PDF_TEXT_AVAILABLE,
            docx_available=DOCX_AVAILABLE,
            xlsx_available=XLSX_AVAILABLE
        )
    
    def _check_dependencies(self) -> None:
        """Check and log available dependencies."""
        missing = []
        if not PDF_TEXT_AVAILABLE:
            missing.append("pdfplumber (pip install pdfplumber)")
        if not DOCX_AVAILABLE:
            missing.append("python-docx (pip install python-docx)")
        if not XLSX_AVAILABLE:
            missing.append("openpyxl (pip install openpyxl)")
        
        if missing:
            self.logger.warning(
                "Some document parsing libraries are missing",
                missing=missing
            )
    
    def parse(self, file_content: bytes, file_name: str) -> ParsedDocument:
        """
        Parse document and extract text.
        
        Args:
            file_content: Raw file content
            file_name: Original filename (used to determine format)
            
        Returns:
            ParsedDocument with extracted text
        """
        extension = Path(file_name).suffix.lower()
        
        self.logger.debug("Parsing document", file=file_name, extension=extension)
        
        try:
            if extension == '.pdf':
                return self._parse_pdf(file_content, file_name)
            elif extension == '.docx':
                return self._parse_docx(file_content, file_name)
            elif extension == '.doc':
                return self._parse_doc(file_content, file_name)
            elif extension == '.txt':
                return self._parse_txt(file_content, file_name)
            elif extension in ['.xlsx', '.xls']:
                return self._parse_xlsx(file_content, file_name)
            else:
                return ParsedDocument(
                    success=False,
                    text="",
                    metadata={"extension": extension},
                    error=f"Unsupported format: {extension}"
                )
        except Exception as e:
            self.logger.error("Document parsing failed", file=file_name, error=str(e))
            return ParsedDocument(
                success=False,
                text="",
                metadata={"extension": extension},
                error=str(e)
            )
    
    def _parse_pdf(self, file_content: bytes, file_name: str) -> ParsedDocument:
        """Extract text from PDF using pdfplumber."""
        if not PDF_TEXT_AVAILABLE:
            return ParsedDocument(
                success=False,
                text="",
                metadata={},
                error="pdfplumber not installed. Run: pip install pdfplumber"
            )
        
        try:
            text_parts = []
            page_count = 0
            
            with pdfplumber.open(io.BytesIO(file_content)) as pdf:
                page_count = len(pdf.pages)
                
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)
                    
                    # Also extract tables if present
                    tables = page.extract_tables()
                    for table in tables:
                        if table:
                            table_text = self._table_to_text(table)
                            if table_text:
                                text_parts.append(table_text)
            
            full_text = "\n\n".join(text_parts)
            word_count = len(full_text.split())
            
            self.logger.info(
                "PDF parsed successfully",
                file=file_name,
                pages=page_count,
                words=word_count
            )
            
            return ParsedDocument(
                success=True,
                text=full_text,
                metadata={
                    "format": "pdf",
                    "pages": page_count
                },
                page_count=page_count,
                word_count=word_count
            )
            
        except Exception as e:
            self.logger.error("PDF parsing failed", file=file_name, error=str(e))
            return ParsedDocument(
                success=False,
                text="",
                metadata={"format": "pdf"},
                error=str(e)
            )
    
    def _parse_docx(self, file_content: bytes, file_name: str) -> ParsedDocument:
        """Extract text from DOCX using python-docx."""
        if not DOCX_AVAILABLE:
            return ParsedDocument(
                success=False,
                text="",
                metadata={},
                error="python-docx not installed. Run: pip install python-docx"
            )
        
        try:
            doc = DocxDocument(io.BytesIO(file_content))
            
            text_parts = []
            
            # Extract paragraphs
            for para in doc.paragraphs:
                if para.text.strip():
                    text_parts.append(para.text)
            
            # Extract tables
            for table in doc.tables:
                table_data = []
                for row in table.rows:
                    row_data = [cell.text.strip() for cell in row.cells]
                    table_data.append(row_data)
                if table_data:
                    table_text = self._table_to_text(table_data)
                    if table_text:
                        text_parts.append(table_text)
            
            full_text = "\n\n".join(text_parts)
            word_count = len(full_text.split())
            
            # Get document properties
            core_props = doc.core_properties
            metadata = {
                "format": "docx",
                "title": core_props.title or "",
                "author": core_props.author or "",
                "created": str(core_props.created) if core_props.created else ""
            }
            
            self.logger.info(
                "DOCX parsed successfully",
                file=file_name,
                paragraphs=len(doc.paragraphs),
                tables=len(doc.tables),
                words=word_count
            )
            
            return ParsedDocument(
                success=True,
                text=full_text,
                metadata=metadata,
                page_count=1,  # DOCX doesn't have page concept
                word_count=word_count
            )
            
        except Exception as e:
            self.logger.error("DOCX parsing failed", file=file_name, error=str(e))
            return ParsedDocument(
                success=False,
                text="",
                metadata={"format": "docx"},
                error=str(e)
            )
    
    def _parse_doc(self, file_content: bytes, file_name: str) -> ParsedDocument:
        """
        Extract text from DOC using antiword (command-line tool).
        
        Requires antiword to be installed:
        - macOS: brew install antiword
        - Ubuntu: sudo apt-get install antiword
        """
        try:
            # Write content to temp file
            with tempfile.NamedTemporaryFile(suffix='.doc', delete=False) as tmp:
                tmp.write(file_content)
                tmp_path = tmp.name
            
            try:
                # Try antiword first
                result = subprocess.run(
                    ['antiword', tmp_path],
                    capture_output=True,
                    text=True,
                    timeout=30
                )
                
                if result.returncode == 0:
                    text = result.stdout
                    word_count = len(text.split())
                    
                    self.logger.info(
                        "DOC parsed with antiword",
                        file=file_name,
                        words=word_count
                    )
                    
                    return ParsedDocument(
                        success=True,
                        text=text,
                        metadata={"format": "doc", "parser": "antiword"},
                        word_count=word_count
                    )
                else:
                    raise Exception(f"antiword failed: {result.stderr}")
                    
            except FileNotFoundError:
                # antiword not installed, try catdoc
                try:
                    result = subprocess.run(
                        ['catdoc', tmp_path],
                        capture_output=True,
                        text=True,
                        timeout=30
                    )
                    
                    if result.returncode == 0:
                        text = result.stdout
                        word_count = len(text.split())
                        
                        self.logger.info(
                            "DOC parsed with catdoc",
                            file=file_name,
                            words=word_count
                        )
                        
                        return ParsedDocument(
                            success=True,
                            text=text,
                            metadata={"format": "doc", "parser": "catdoc"},
                            word_count=word_count
                        )
                except FileNotFoundError:
                    pass
                
                return ParsedDocument(
                    success=False,
                    text="",
                    metadata={"format": "doc"},
                    error="DOC parsing requires antiword or catdoc. Install with: brew install antiword (macOS) or apt-get install antiword (Linux)"
                )
            finally:
                # Clean up temp file
                Path(tmp_path).unlink(missing_ok=True)
                
        except Exception as e:
            self.logger.error("DOC parsing failed", file=file_name, error=str(e))
            return ParsedDocument(
                success=False,
                text="",
                metadata={"format": "doc"},
                error=str(e)
            )
    
    def _parse_txt(self, file_content: bytes, file_name: str) -> ParsedDocument:
        """Extract text from TXT file."""
        try:
            # Try different encodings
            encodings = ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1']
            text = None
            used_encoding = None
            
            for encoding in encodings:
                try:
                    text = file_content.decode(encoding)
                    used_encoding = encoding
                    break
                except UnicodeDecodeError:
                    continue
            
            if text is None:
                return ParsedDocument(
                    success=False,
                    text="",
                    metadata={"format": "txt"},
                    error="Could not decode text file with any known encoding"
                )
            
            word_count = len(text.split())
            
            self.logger.info(
                "TXT parsed successfully",
                file=file_name,
                encoding=used_encoding,
                words=word_count
            )
            
            return ParsedDocument(
                success=True,
                text=text,
                metadata={"format": "txt", "encoding": used_encoding},
                word_count=word_count
            )
            
        except Exception as e:
            self.logger.error("TXT parsing failed", file=file_name, error=str(e))
            return ParsedDocument(
                success=False,
                text="",
                metadata={"format": "txt"},
                error=str(e)
            )
    
    def _parse_xlsx(self, file_content: bytes, file_name: str) -> ParsedDocument:
        """Extract text from XLSX using openpyxl."""
        if not XLSX_AVAILABLE:
            return ParsedDocument(
                success=False,
                text="",
                metadata={},
                error="openpyxl not installed. Run: pip install openpyxl"
            )
        
        try:
            wb = load_workbook(io.BytesIO(file_content), read_only=True, data_only=True)
            
            text_parts = []
            sheet_count = 0
            
            for sheet_name in wb.sheetnames:
                sheet = wb[sheet_name]
                sheet_count += 1
                
                text_parts.append(f"=== Sheet: {sheet_name} ===")
                
                rows_data = []
                for row in sheet.iter_rows(values_only=True):
                    row_values = [str(cell) if cell is not None else "" for cell in row]
                    if any(v.strip() for v in row_values):
                        rows_data.append(row_values)
                
                if rows_data:
                    table_text = self._table_to_text(rows_data)
                    text_parts.append(table_text)
            
            wb.close()
            
            full_text = "\n\n".join(text_parts)
            word_count = len(full_text.split())
            
            self.logger.info(
                "XLSX parsed successfully",
                file=file_name,
                sheets=sheet_count,
                words=word_count
            )
            
            return ParsedDocument(
                success=True,
                text=full_text,
                metadata={"format": "xlsx", "sheets": sheet_count},
                word_count=word_count
            )
            
        except Exception as e:
            self.logger.error("XLSX parsing failed", file=file_name, error=str(e))
            return ParsedDocument(
                success=False,
                text="",
                metadata={"format": "xlsx"},
                error=str(e)
            )
    
    def _table_to_text(self, table_data: list) -> str:
        """Convert table data to readable text format."""
        if not table_data:
            return ""
        
        lines = []
        for row in table_data:
            if row:
                # Filter out None and empty values
                row_text = " | ".join(str(cell).strip() for cell in row if cell)
                if row_text.strip():
                    lines.append(row_text)
        
        return "\n".join(lines)
    
    def get_supported_formats(self) -> Dict[str, bool]:
        """Get dictionary of supported formats and their availability."""
        return {
            ".pdf": PDF_TEXT_AVAILABLE,
            ".docx": DOCX_AVAILABLE,
            ".doc": True,  # Uses external tools
            ".txt": True,
            ".xlsx": XLSX_AVAILABLE,
            ".xls": XLSX_AVAILABLE
        }
