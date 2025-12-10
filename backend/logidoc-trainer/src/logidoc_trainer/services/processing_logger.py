"""
Processing Logger for LogiDoc Trainer.

Provides structured, step-by-step logging for file processing.

Output format:
------------------------------------------------------------
[1/10] File [invoice.pdf] processing started
------------------------------------------------------------
  1. File type: .pdf
  2. File content loaded
     size_mb: 2.5
  3. Document type detected
     document_type: invoice
     confidence: 95%
  4. Created new template / Using existing template
     template_id: abc123...
     document_type: invoice
  5. Fields extracted and mapped
     total_extracted: 15
     canonical_fields: 10
     custom_fields: 5
  6. Insert into [document]
     table: document
     record_id: doc-123...
     registry_version: v1.0
  7. Update [document_template]
     table: document_template
     custom_fields_added: 5
  8. Custom fields tracked for promotion
     fields: vendor_code, po_reference, delivery_date
     document_type: invoice
  9. File [invoice.pdf] processed successfully
     Duration: 8.5s
     Tokens used: 1500
------------------------------------------------------------
"""

import sys
from typing import Dict, Any, List, Optional, TextIO
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class ProcessingStep:
    """A single step in the processing workflow."""
    step_number: int
    description: str
    details: Dict[str, Any] = field(default_factory=dict)
    success: bool = True
    error: Optional[str] = None


class FileProcessingLogger:
    """
    Structured logger for file processing.
    
    Provides clear, numbered step-by-step output for each file.
    Supports writing to both console and file.
    """
    
    SEPARATOR = "-" * 60
    
    # Class-level file handle for log file
    _log_file: Optional[TextIO] = None
    
    @classmethod
    def set_log_file(cls, file_path: str) -> None:
        """Set the log file path for all loggers."""
        if cls._log_file:
            cls._log_file.close()
        cls._log_file = open(file_path, 'w', encoding='utf-8')
    
    @classmethod
    def close_log_file(cls) -> None:
        """Close the log file."""
        if cls._log_file:
            cls._log_file.close()
            cls._log_file = None
    
    def __init__(self, file_name: str, file_number: int = 0, total_files: int = 0):
        """
        Initialize logger for a specific file.
        
        Args:
            file_name: Name of the file being processed
            file_number: Current file number in batch
            total_files: Total files in batch
        """
        self.file_name = file_name
        self.file_number = file_number
        self.total_files = total_files
        self.steps: List[ProcessingStep] = []
        self.current_step = 0
        self.start_time = datetime.now()
    
    def _output(self, text: str) -> None:
        """Output text to both console and log file."""
        print(text)
        if self._log_file:
            self._log_file.write(text + '\n')
            self._log_file.flush()
    
    def _format_details(self, details: Dict[str, Any], indent: str = "     ") -> str:
        """Format details dictionary for output."""
        output = ""
        for key, value in details.items():
            if isinstance(value, dict):
                output += f"\n{indent}{key}:"
                for k, v in value.items():
                    output += f"\n{indent}  - {k}: {v}"
            elif isinstance(value, list):
                display_items = ', '.join(str(v) for v in value[:5])
                output += f"\n{indent}{key}: {display_items}"
                if len(value) > 5:
                    output += f" ... (+{len(value) - 5} more)"
            else:
                output += f"\n{indent}{key}: {value}"
        return output
    
    def start(self, file_type: str = None) -> str:
        """Log the start of file processing (Step 1: File type)."""
        self.current_step = 0
        
        # Header
        header = f"\n{self.SEPARATOR}"
        if self.total_files > 0:
            header += f"\n[{self.file_number}/{self.total_files}] File [{self.file_name}] processing started"
        else:
            header += f"\nFile [{self.file_name}] processing started"
        header += f"\n{self.SEPARATOR}"
        
        self._output(header)
        
        # Step 1: File type
        if file_type:
            self.current_step = 1
            self._output(f"  1. File type: {file_type}")
        
        return header
    
    def log_step(self, description: str, **details) -> str:
        """Log a processing step with details."""
        self.current_step += 1
        
        step = ProcessingStep(
            step_number=self.current_step,
            description=description,
            details=details
        )
        self.steps.append(step)
        
        # Format output
        output = f"  {self.current_step}. {description}"
        if details:
            output += self._format_details(details)
        
        self._output(output)
        return output
    
    def log_document_type(self, doc_type: str, confidence: float = None) -> str:
        """Log detected document type (Step 3)."""
        self.current_step += 1
        details = {"document_type": doc_type}
        if confidence:
            details["confidence"] = f"{int(confidence * 100)}%"
        
        output = f"  {self.current_step}. Document type detected"
        output += self._format_details(details)
        
        self._output(output)
        return output
    
    def log_template(self, template_id: str, doc_type: str, created: bool = False) -> str:
        """Log template creation/retrieval (Step 4)."""
        self.current_step += 1
        action = "Created new template" if created else "Using existing template"
        
        output = f"  {self.current_step}. {action}"
        output += f"\n     template_id: {template_id[:8]}..."
        output += f"\n     document_type: {doc_type}"
        
        self._output(output)
        return output
    
    def log_field_extraction(self, total_fields: int, canonical: int, custom: int) -> str:
        """Log field extraction results (Step 5)."""
        self.current_step += 1
        
        output = f"  {self.current_step}. Fields extracted and mapped"
        output += f"\n     total_extracted: {total_fields}"
        output += f"\n     canonical_fields: {canonical}"
        output += f"\n     custom_fields: {custom}"
        
        self._output(output)
        return output
    
    def log_db_insert(self, table: str, record_id: str = None, **values) -> str:
        """Log database insert operation (Step 6)."""
        self.current_step += 1
        
        output = f"  {self.current_step}. DB INSERT [{table}]"
        output += f"\n     action: INSERT"
        output += f"\n     table: {table}"
        if record_id:
            output += f"\n     record_id: {record_id}"
        for key, value in values.items():
            # Format value based on type
            if isinstance(value, dict):
                output += f"\n     {key}: {len(value)} fields"
            elif isinstance(value, list):
                output += f"\n     {key}: {len(value)} items"
            else:
                output += f"\n     {key}: {value}"
        
        self._output(output)
        return output
    
    def log_db_update(self, table: str, record_id: str = None, **values) -> str:
        """Log database update operation (Step 7)."""
        self.current_step += 1
        
        output = f"  {self.current_step}. DB UPDATE [{table}]"
        output += f"\n     action: UPDATE"
        output += f"\n     table: {table}"
        if record_id:
            output += f"\n     record_id: {record_id}"
        for key, value in values.items():
            if isinstance(value, dict):
                output += f"\n     {key}: {len(value)} fields"
            elif isinstance(value, list):
                output += f"\n     {key}: [{', '.join(str(v)[:20] for v in value[:3])}{'...' if len(value) > 3 else ''}]"
            else:
                output += f"\n     {key}: {value}"
        
        self._output(output)
        return output
    
    def log_custom_field_tracking(self, fields: List[str], doc_type: str) -> str:
        """Log custom field frequency tracking (Step 8)."""
        if not fields:
            return ""
        
        self.current_step += 1
        
        # Show first 5 fields
        display_fields = ', '.join(fields[:5])
        if len(fields) > 5:
            display_fields += f" ... (+{len(fields) - 5} more)"
        
        output = f"  {self.current_step}. Custom fields tracked for promotion"
        output += f"\n     fields: {display_fields}"
        output += f"\n     document_type: {doc_type}"
        
        self._output(output)
        return output
    
    def log_error(self, error: str) -> str:
        """Log an error."""
        self.current_step += 1
        step = ProcessingStep(
            step_number=self.current_step,
            description="ERROR",
            error=error,
            success=False
        )
        self.steps.append(step)
        
        output = f"  {self.current_step}. ERROR: {error}"
        self._output(output)
        return output
    
    def finish(self, success: bool = True, tokens_used: int = 0) -> str:
        """Log the end of file processing (Step 9)."""
        duration = (datetime.now() - self.start_time).total_seconds()
        self.current_step += 1
        
        if success:
            output = f"  {self.current_step}. File [{self.file_name}] processed successfully"
        else:
            output = f"  {self.current_step}. File [{self.file_name}] processing failed"
        
        output += f"\n     Duration: {duration:.2f}s"
        if tokens_used > 0:
            output += f"\n     Tokens used: {tokens_used}"
        
        output += f"\n{self.SEPARATOR}"
        
        self._output(output)
        return output
    
    def get_summary(self) -> Dict[str, Any]:
        """Get processing summary."""
        return {
            "file_name": self.file_name,
            "total_steps": len(self.steps),
            "successful_steps": sum(1 for s in self.steps if s.success),
            "failed_steps": sum(1 for s in self.steps if not s.success),
            "duration": (datetime.now() - self.start_time).total_seconds()
        }
