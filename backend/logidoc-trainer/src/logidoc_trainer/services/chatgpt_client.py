"""
ChatGPT API client for LogiDoc Trainer.
"""

import base64
import json
import asyncio
import re
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass

import openai
from openai import AsyncOpenAI

from ..config.settings import ChatGPTConfig
from ..config.logging import LoggerMixin
from .pdf_processor import PDFProcessor
from .document_parser import DocumentParser


@dataclass
class DocumentAnalysisRequest:
    """Request for document analysis."""
    
    file_content: bytes
    file_name: str
    analysis_type: str  # 'document_type', 'canonical_fields', 'custom_fields'
    document_type: Optional[str] = None


@dataclass
class DocumentAnalysisResponse:
    """Response from document analysis."""
    
    success: bool
    data: Optional[Dict[str, Any]]
    error: Optional[str]
    tokens_used: int
    processing_time: float


class ChatGPTClient(LoggerMixin):
    """
    ChatGPT API client for document analysis.
    
    Handles API authentication, rate limiting, retry logic,
    and document analysis requests.
    """
    
    def __init__(self, config: ChatGPTConfig):
        """
        Initialize ChatGPT client.
        
        Args:
            config: ChatGPT configuration
        """
        self.config = config
        self.client = AsyncOpenAI(api_key=config.api_key)
        self.pdf_processor = PDFProcessor(dpi=200, max_pages=5)
        self.document_parser = DocumentParser()
        self.logger.info("ChatGPT client initialized", model=config.model)
    
    async def classify_document_type(
        self, 
        file_content: bytes, 
        file_name: str,
        existing_types: List[str] = None
    ) -> DocumentAnalysisResponse:
        """
        Classify document type using ChatGPT.
        
        Args:
            file_content: Raw file content
            file_name: Original filename
            existing_types: List of existing document types from database
            
        Returns:
            Analysis response with document type and is_new_type flag
        """
        prompt = self._create_document_type_prompt(file_name, existing_types)
        
        request = DocumentAnalysisRequest(
            file_content=file_content,
            file_name=file_name,
            analysis_type='document_type'
        )
        
        return await self._make_api_request(request, prompt)
    
    # DEPRECATED: Use classify_document_type + extract_all_fields instead
    # async def classify_and_extract(
    #     self,
    #     file_content: bytes,
    #     file_name: str,
    #     existing_templates: List[Dict[str, Any]]
    # ) -> DocumentAnalysisResponse:
    #     """
    #     Single AI call to classify document type AND extract all fields.
    #     
    #     Args:
    #         file_content: Raw file content
    #         file_name: Original filename
    #         existing_templates: List of existing templates with document_type and document_schema
    #         
    #     Returns:
    #         Analysis response with document_type, is_new_type, and extracted fields
    #     """
    #     prompt = self._create_classify_and_extract_prompt(file_name, existing_templates)
    #     
    #     request = DocumentAnalysisRequest(
    #         file_content=file_content,
    #         file_name=file_name,
    #         analysis_type='classify_and_extract'
    #     )
    #     
    #     return await self._make_api_request(request, prompt)
    
    # =========================================================================
    # DEPRECATED: These methods are commented out.
    # Field classification (canonical vs custom) is now done via code logic
    # by checking the canonical_field and field_synonym tables.
    # Use extract_all_fields() instead.
    # =========================================================================
    
    # async def extract_canonical_fields(
    #     self, 
    #     file_content: bytes, 
    #     file_name: str, 
    #     document_type: str
    # ) -> DocumentAnalysisResponse:
    #     """
    #     Extract canonical fields from document.
    #     DEPRECATED: Use extract_all_fields() instead.
    #     """
    #     prompt = self._create_canonical_fields_prompt(document_type)
    #     request = DocumentAnalysisRequest(
    #         file_content=file_content,
    #         file_name=file_name,
    #         analysis_type='canonical_fields',
    #         document_type=document_type
    #     )
    #     return await self._make_api_request(request, prompt)
    
    # async def extract_custom_fields(
    #     self, 
    #     file_content: bytes, 
    #     file_name: str, 
    #     document_type: str
    # ) -> DocumentAnalysisResponse:
    #     """
    #     Extract custom fields from document.
    #     DEPRECATED: Use extract_all_fields() instead.
    #     """
    #     prompt = self._create_custom_fields_prompt(document_type)
    #     request = DocumentAnalysisRequest(
    #         file_content=file_content,
    #         file_name=file_name,
    #         analysis_type='custom_fields',
    #         document_type=document_type
    #     )
    #     return await self._make_api_request(request, prompt)
    
    async def extract_all_fields(
        self, 
        file_content: bytes, 
        file_name: str, 
        document_type: str,
        known_fields: List[Dict[str, str]] = None
    ) -> DocumentAnalysisResponse:
        """
        Extract ALL fields from document.
        
        Args:
            file_content: Raw file content
            file_name: Original filename
            document_type: Document type (e.g., 'invoice')
            known_fields: List of known fields with name, data_type, description
            
        Returns:
            Analysis response with all extracted fields
        """
        prompt = self._create_all_fields_prompt(document_type, known_fields)
        
        request = DocumentAnalysisRequest(
            file_content=file_content,
            file_name=file_name,
            analysis_type='all_fields',
            document_type=document_type
        )
        
        return await self._make_api_request(request, prompt)
    
    async def find_field_synonyms(
        self,
        field_name: str,
        description: str = None,
        document_type: str = None
    ) -> DocumentAnalysisResponse:
        """
        Find synonyms for a field being promoted to canonical.
        
        Called by the field promotion service when a custom field
        is being promoted to a canonical field.
        
        Args:
            field_name: The field name to find synonyms for
            description: Optional description of the field
            document_type: The document type to find synonyms for (type-specific)
            
        Returns:
            Analysis response with list of synonyms
        """
        prompt = self._create_synonym_discovery_prompt(field_name, description, document_type)
        
        # For synonym discovery, we don't need file content
        # Just make a text-only request
        import time
        start_time = time.time()
        
        try:
            response = await self.client.chat.completions.create(
                model=self.config.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a document field naming expert. Always return valid JSON responses."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=self.config.temperature,
                max_tokens=500,  # Synonyms don't need many tokens
                timeout=self.config.timeout
            )
            
            response_text = response.choices[0].message.content
            tokens_used = response.usage.total_tokens if response.usage else 0
            processing_time = time.time() - start_time
            
            cleaned_json = self._extract_json_from_response(response_text)
            data = json.loads(cleaned_json)
            
            return DocumentAnalysisResponse(
                success=True,
                data=data,
                error=None,
                tokens_used=tokens_used,
                processing_time=processing_time
            )
            
        except Exception as e:
            self.logger.error("Failed to find synonyms", field=field_name, error=str(e))
            return DocumentAnalysisResponse(
                success=False,
                data=None,
                error=str(e),
                tokens_used=0,
                processing_time=time.time() - start_time
            )
    
    def _extract_json_from_response(self, response_text: str) -> str:
        """
        Extract JSON from ChatGPT response, handling markdown code blocks.
        
        Args:
            response_text: Raw response from ChatGPT
            
        Returns:
            Cleaned JSON string
        """
        # Remove leading/trailing whitespace
        response_text = response_text.strip()
        
        # Check if response is wrapped in markdown code blocks
        json_pattern = r'```(?:json)?\s*\n?(.*?)\n?```'
        match = re.search(json_pattern, response_text, re.DOTALL | re.IGNORECASE)
        
        if match:
            # Extract JSON from code block
            json_content = match.group(1).strip()
            self.logger.debug("Extracted JSON from markdown code block")
            return json_content
        
        # If no code block found, return original (might be plain JSON)
        return response_text
    
    def _create_document_type_prompt(self, file_name: str, existing_types: List[str] = None) -> str:
        """Create prompt for document type classification."""
        
        # Build existing types section
        types_section = ""
        if existing_types:
            types_list = "\n".join([f"- {t}" for t in existing_types])
            types_section = f"""
EXISTING DOCUMENT TYPES IN DATABASE:
{types_list}

IMPORTANT: If this document matches any existing type above, use that EXACT type name.
Only suggest a new type if this document is truly different from all existing types.
"""
        
        return f"""
Analyze this document and classify its type based on its content and structure.

Document filename: {file_name}
{types_section}

Instructions:
1. Examine the document content carefully
2. Check if it matches any existing type listed above
3. If YES: Use that exact type name
4. If NO: Suggest a new SPECIFIC and DESCRIPTIVE type name (lowercase, underscore-separated)

IMPORTANT GUIDELINES FOR NEW TYPES:
- Be SPECIFIC, not generic. Use the most precise type name that describes the document.
- Examples of GOOD specific types:
  * "change_control_note" instead of "contract"
  * "project_status_report" instead of "report"
  * "service_level_agreement" instead of "agreement"
  * "requirements_catalogue" instead of "document"
  * "financial_summary_report" instead of "report"
- Avoid overly generic types like: "contract", "report", "document", "form", "letter"
- If the document has a specific name or purpose, use that in the type name

Return ONLY a JSON object with this exact structure:
{{
    "document_type": "type_name",
    "is_new_type": true or false,
    "confidence": 0.95,
    "reasoning": "Brief explanation of classification and why this specific type name was chosen"
}}

Use lowercase, underscore-separated names for document types.
"""
    
    def _create_classify_and_extract_prompt(
        self,
        file_name: str,
        existing_templates: List[Dict[str, Any]]
    ) -> str:
        """Create prompt for combined classification and extraction."""
        
        # Build existing templates section
        templates_section = ""
        if existing_templates:
            templates_list = []
            for i, template in enumerate(existing_templates, 1):
                doc_type = template.get('document_type', 'unknown')
                schema = template.get('document_schema', {})
                # Pretty print schema (limit to core_fields for brevity)
                core_fields = schema.get('sections', {}).get('core_fields', {})
                schema_preview = json.dumps({"core_fields": core_fields}, indent=2)
                templates_list.append(f"{i}. **{doc_type}**\n```json\n{schema_preview}\n```")
            
            templates_section = f"""
EXISTING DOCUMENT TYPES AND THEIR SCHEMAS:

{chr(10).join(templates_list)}
"""
        
        return f"""
You are analyzing a document. Perform BOTH classification AND field extraction in a single response.

Document filename: {file_name}
{templates_section}

TASK 1: CLASSIFY DOCUMENT TYPE
- Does this document match any of the existing types listed above?
- If YES: Use that exact document_type name
- If NO: Suggest a new descriptive type name (lowercase, underscore-separated)

TASK 2: EXTRACT ALL FIELDS
- If matching an existing type: Follow its schema structure and fill in values
- If new type: Create a new schema structure with core_fields and custom_fields
- Extract every identifiable field from the document
- Group fields into logical sections

Return ONLY a JSON object with this exact structure:
{{
    "document_type": "type_name",
    "is_new_type": true or false,
    "confidence": 0.95,
    "reasoning": "Brief explanation of classification",
    "sections": {{
        "section_name": {{
            "field_key": {{
                "value": "extracted_value",
                "data_type": "string|number|date|boolean|array",
                "confidence": 0.90,
                "description": "What this field represents"
            }}
        }}
    }}
}}

IMPORTANT RULES:
1. Use exact document_type name if matching existing type
2. Follow existing schema structure for known types
3. Add any additional fields to appropriate sections
4. Use clear, consistent field names in snake_case format
5. Only extract fields that actually exist in the document
"""
    
    def _create_canonical_fields_prompt(self, document_type: str) -> str:
        """Create prompt for canonical fields extraction."""
        return f"""
Extract canonical fields from this {document_type} document. Canonical fields are the standard, 
essential fields that should appear in ALL documents of this type.

Instructions:
1. Identify fields that are fundamental to this document type
2. Group fields into logical sections
3. Focus on fields that would be expected in ANY document of this type
4. Provide clear, consistent field names

Return ONLY a JSON object with this exact structure:
{{
    "sections": {{
        "section_name": {{
            "field_key": {{
                "value": "extracted_value",
                "data_type": "string|number|date|boolean",
                "confidence": 0.95,
                "description": "What this field represents",
                "required": true
            }}
        }}
    }}
}}

Example sections for different document types:
- Personal Information: name, address, contact details
- Financial Details: amounts, dates, account numbers
- Business Information: company names, addresses, tax IDs
- Document Metadata: document number, date, reference

Use clear, consistent field names in snake_case format.
Only extract fields that actually exist in the document.
"""
    
    def _create_custom_fields_prompt(self, document_type: str) -> str:
        """Create prompt for custom fields extraction."""
        return f"""
Extract custom fields from this {document_type} document. Custom fields are additional, 
document-specific fields that may not appear in all documents of this type but could be useful.

Instructions:
1. Identify fields that are specific to this particular document
2. Look for unique or specialized information
3. Include fields that might be valuable for similar documents
4. Group fields into logical sections

Return ONLY a JSON object with this exact structure:
{{
    "sections": {{
        "section_name": {{
            "field_key": {{
                "value": "extracted_value",
                "data_type": "string|number|date|boolean",
                "confidence": 0.85,
                "description": "What this field represents",
                "frequency_hint": "common|uncommon|rare"
            }}
        }}
    }}
}}

Focus on:
- Specialized fields unique to this document
- Additional details that might be valuable
- Fields that could appear in some but not all documents of this type
- Metadata or reference information

Use clear, consistent field names in snake_case format.
Only extract fields that actually exist in the document.
"""
    
    def _create_all_fields_prompt(
        self, 
        document_type: str,
        known_fields: List[Dict[str, str]] = None
    ) -> str:
        """Create prompt for extracting ALL fields from document."""
        
        # Build known fields section if provided
        fields_section = ""
        if known_fields:
            fields_list = []
            for field in known_fields:
                name = field.get('name', '')
                dtype = field.get('data_type', 'string')
                desc = field.get('description', '')
                
                if desc:
                    fields_list.append(f"  - {name} ({dtype}): {desc}")
                else:
                    fields_list.append(f"  - {name} ({dtype})")
            
            fields_section = f"""
KNOWN FIELDS FOR THIS DOCUMENT TYPE:
{chr(10).join(fields_list)}

IMPORTANT: 
- If you find data matching any known field above (by meaning, not just name), use that EXACT field name
- The descriptions help you understand what each field means
- Extract ALL known fields that exist in the document
- Also extract any additional fields you find (not in the list above)
"""
        
        return f"""
Extract ALL fields from this {document_type} document.
{fields_section}
Instructions:
1. Look for all known fields listed above (if provided) - match by MEANING using descriptions
2. Use the exact field names from the known fields list
3. Extract any additional fields you find in the document
4. Group fields into logical sections
5. Provide clear, consistent field names in snake_case format

Return ONLY a JSON object with this exact structure:
{{
    "sections": {{
        "section_name": {{
            "field_key": {{
                "value": "extracted_value",
                "data_type": "string|number|date|boolean|array",
                "confidence": 0.90,
                "description": "What this field represents"
            }}
        }}
    }}
}}

Example sections:
- document_info: title, date, version, status
- parties: names, roles, addresses, contacts
- financial: amounts, currencies, terms
- dates: effective dates, expiration dates, deadlines
- metadata: reference numbers, identifiers

Only extract fields that actually exist in the document.
Extract as many fields as possible - the classification into canonical vs custom
will be done separately by checking against the field registry.
"""
    
    def _create_synonym_discovery_prompt(
        self, 
        field_name: str, 
        description: str = None,
        document_type: str = None
    ) -> str:
        """Create prompt for discovering field synonyms for a specific document type."""
        desc_text = f"\nField description: {description}" if description else ""
        doc_type_text = f"\nDocument type: {document_type}" if document_type else ""
        
        return f"""
You are a document field naming expert. Given a canonical field name and a specific 
document type, suggest ONLY direct synonyms - alternative names for the EXACT SAME concept.

Canonical field name: {field_name}{desc_text}{doc_type_text}

CRITICAL RULES:
1. ONLY suggest names that mean EXACTLY the same thing as "{field_name}"
2. DO NOT suggest related but different concepts (e.g., for "date" do NOT suggest "due_date", "start_date", "approval_date" - these are DIFFERENT fields)
3. DO NOT map specific terms to generic terms (e.g., "project_name" should NOT map to "name")
4. Synonyms must be interchangeable - if you swap the field name with the synonym, the meaning must be identical
5. Consider only spelling variations, abbreviations, or exact alternative phrasings

EXAMPLES of CORRECT synonyms:
- "date" -> "document_date", "doc_date" (same concept, just more specific naming)
- "title" -> "document_title", "doc_title", "name" (if referring to document name)
- "version" -> "ver", "revision", "rev"

EXAMPLES of INCORRECT synonyms (these are DIFFERENT fields, not synonyms):
- "date" -> "due_date", "start_date", "end_date", "approval_date" (these are specific date types)
- "name" -> "project_name", "client_name" (these are specific name types)

Return ONLY a JSON object with this exact structure:
{{
    "canonical_key": "{field_name}",
    "document_type": "{document_type or '*'}",
    "synonyms": [
        "synonym1",
        "synonym2",
        "synonym3"
    ],
    "reasoning": "Brief explanation of why these are true synonyms"
}}

Provide MAXIMUM 3 synonyms. Use snake_case format. Only include TRUE synonyms.
If no true synonyms exist, return an empty synonyms array.
"""
    
    async def _make_api_request(
        self, 
        request: DocumentAnalysisRequest, 
        prompt: str
    ) -> DocumentAnalysisResponse:
        """
        Make API request to ChatGPT with retry logic.
        
        Args:
            request: Analysis request
            prompt: Prompt for the API
            
        Returns:
            Analysis response
        """
        import time
        start_time = time.time()
        
        for attempt in range(self.config.max_retries + 1):
            try:
                self.logger.debug(
                    "Making ChatGPT API request",
                    attempt=attempt + 1,
                    analysis_type=request.analysis_type,
                    file=request.file_name
                )
                
                # Prepare content for API
                content = await self._prepare_content(request.file_content, request.file_name)
                
                # Make API call
                response = await self.client.chat.completions.create(
                    model=self.config.model,
                    messages=[
                        {
                            "role": "system",
                            "content": "You are a document analysis expert. Always return valid JSON responses."
                        },
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt},
                                content
                            ]
                        }
                    ],
                    temperature=self.config.temperature,
                    max_tokens=self.config.max_tokens,
                    timeout=self.config.timeout
                )
                
                # Parse response
                response_text = response.choices[0].message.content
                tokens_used = response.usage.total_tokens if response.usage else 0
                processing_time = time.time() - start_time
                
                # Parse JSON response
                try:
                    # Extract JSON from markdown code blocks if present
                    cleaned_json = self._extract_json_from_response(response_text)
                    data = json.loads(cleaned_json)
                    
                    self.logger.info(
                        "ChatGPT API request successful",
                        analysis_type=request.analysis_type,
                        file=request.file_name,
                        tokens_used=tokens_used,
                        processing_time=processing_time
                    )
                    
                    return DocumentAnalysisResponse(
                        success=True,
                        data=data,
                        error=None,
                        tokens_used=tokens_used,
                        processing_time=processing_time
                    )
                    
                except json.JSONDecodeError as e:
                    self.logger.warning(
                        "Invalid JSON response from ChatGPT",
                        response=response_text[:200],
                        error=str(e)
                    )
                    
                    if attempt == self.config.max_retries:
                        return DocumentAnalysisResponse(
                            success=False,
                            data=None,
                            error=f"Invalid JSON response: {e}",
                            tokens_used=tokens_used,
                            processing_time=processing_time
                        )
                
            except openai.RateLimitError as e:
                wait_time = min(2 ** attempt, 60)  # Exponential backoff, max 60 seconds
                self.logger.warning(
                    "Rate limit exceeded, waiting",
                    attempt=attempt + 1,
                    wait_time=wait_time,
                    error=str(e)
                )
                
                if attempt < self.config.max_retries:
                    await asyncio.sleep(wait_time)
                    continue
                
                return DocumentAnalysisResponse(
                    success=False,
                    data=None,
                    error=f"Rate limit exceeded after {self.config.max_retries} retries",
                    tokens_used=0,
                    processing_time=time.time() - start_time
                )
                
            except openai.APIError as e:
                self.logger.error(
                    "ChatGPT API error",
                    attempt=attempt + 1,
                    error=str(e),
                    file=request.file_name
                )
                
                if attempt < self.config.max_retries:
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff
                    continue
                
                return DocumentAnalysisResponse(
                    success=False,
                    data=None,
                    error=f"API error: {e}",
                    tokens_used=0,
                    processing_time=time.time() - start_time
                )
                
            except Exception as e:
                self.logger.error(
                    "Unexpected error in ChatGPT request",
                    attempt=attempt + 1,
                    error=str(e),
                    file=request.file_name
                )
                
                if attempt < self.config.max_retries:
                    await asyncio.sleep(2 ** attempt)
                    continue
                
                return DocumentAnalysisResponse(
                    success=False,
                    data=None,
                    error=f"Unexpected error: {e}",
                    tokens_used=0,
                    processing_time=time.time() - start_time
                )
        
        # Should not reach here
        return DocumentAnalysisResponse(
            success=False,
            data=None,
            error="Max retries exceeded",
            tokens_used=0,
            processing_time=time.time() - start_time
        )
    
    async def _prepare_content(self, file_content: bytes, file_name: str) -> Dict[str, Any]:
        """
        Prepare file content for API request.
        
        Uses DocumentParser for text extraction from PDF, DOCX, DOC, XLSX, TXT.
        Falls back to Vision API for images.
        
        Args:
            file_content: Raw file content
            file_name: Original filename
            
        Returns:
            Content object for API request
        """
        file_extension = Path(file_name).suffix.lower()
        
        # For images, use vision API directly
        if file_extension in ['.jpg', '.jpeg', '.png', '.tiff', '.gif', '.bmp', '.webp']:
            base64_content = base64.b64encode(file_content).decode('utf-8')
            mime_type = f"image/{file_extension[1:]}"
            if file_extension == '.jpg':
                mime_type = "image/jpeg"
            elif file_extension == '.tiff':
                mime_type = "image/tiff"
            
            return {
                "type": "image_url",
                "image_url": {
                    "url": f"data:{mime_type};base64,{base64_content}"
                }
            }
        
        # For documents, try text extraction first (more efficient)
        if file_extension in ['.pdf', '.docx', '.doc', '.txt', '.xlsx', '.xls']:
            parsed = self.document_parser.parse(file_content, file_name)
            
            if parsed.success and parsed.has_content:
                self.logger.info(
                    "Document parsed successfully",
                    file=file_name,
                    format=file_extension,
                    words=parsed.word_count,
                    pages=parsed.page_count
                )
                
                # Truncate if too long (ChatGPT has token limits)
                text_content = parsed.text
                max_chars = 15000  # Roughly 4000 tokens
                if len(text_content) > max_chars:
                    text_content = text_content[:max_chars] + "\n\n[... content truncated ...]"
                    self.logger.debug(
                        "Document content truncated",
                        file=file_name,
                        original_length=len(parsed.text),
                        truncated_length=max_chars
                    )
                
                return {
                    "type": "text",
                    "text": f"Document: {file_name}\nFormat: {file_extension}\n\n{text_content}"
                }
            else:
                self.logger.warning(
                    "Text extraction failed, trying fallback",
                    file=file_name,
                    error=parsed.error
                )
        
        # Fallback for PDF: try image-based processing
        if file_extension == '.pdf':
            try:
                if self.pdf_processor.is_available():
                    base64_images = self.pdf_processor.convert_pdf_to_base64_images(
                        file_content, file_name
                    )
                    
                    if base64_images:
                        self.logger.info(
                            "PDF converted to images for vision API",
                            file=file_name,
                            pages=len(base64_images)
                        )
                        return {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{base64_images[0]}"
                            }
                        }
            except Exception as e:
                self.logger.warning(
                    "PDF image conversion also failed",
                    file=file_name,
                    error=str(e)
                )
        
        # Final fallback: return error message
        return {
            "type": "text",
            "text": f"[Document: {file_name}]\nCould not extract content from this document format ({file_extension})."
        }
