from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict

# Notebook Schemas
class NotebookBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None

class NotebookCreate(NotebookBase):
    pass

class NotebookUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None

class NotebookResponse(NotebookBase):
    id: str
    created_at: datetime
    updated_at: datetime
    document_count: int = 0
    model_config = ConfigDict(from_attributes=True)

# Document Schemas
class DocumentResponse(BaseModel):
    id: str
    notebook_id: Optional[str] = None
    filename: str
    file_type: str
    file_size: int
    sha256: str
    page_count: int
    ocr_engine: str
    processing_status: str
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)

class DocumentPageResponse(BaseModel):
    id: str
    document_id: str
    page_number: int
    extracted_text: str
    is_scanned: bool
    ocr_applied: bool
    ocr_engine: Optional[str] = None
    ocr_metadata_json: Optional[str] = None
    thumbnail_path: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)

class DocumentChunkResponse(BaseModel):
    id: str
    document_id: str
    page_number: int
    chunk_index: int
    extracted_text: str
    char_start: int
    char_end: int
    source_filename: str
    model_config = ConfigDict(from_attributes=True)

class DocumentDetailResponse(DocumentResponse):
    pages: List[DocumentPageResponse] = []

# OCR Schemas
class OCREngineInfo(BaseModel):
    id: str
    name: str
    description: str
    is_available: bool
    requires_cloud: bool
    notes: Optional[str] = None

class OCRSettingsResponse(BaseModel):
    current_engine: str  # "local" or "baidu"
    has_baidu_credentials: bool
    baidu_monthly_limit: int
    baidu_current_month_used: int
    baidu_remaining_pages: int
    baidu_free_quota: int
    cloud_consent_given: bool

class OCRSettingsUpdate(BaseModel):
    engine: Optional[str] = None
    baidu_monthly_limit: Optional[int] = None
    cloud_consent_given: Optional[bool] = None

class BaiduCredentialInput(BaseModel):
    api_key: str
    secret_key: str

class BaiduValidateResponse(BaseModel):
    is_valid: bool
    message: str
    access_token_obtained: bool
    sample_ocr_tested: bool

class OCRUsageResponse(BaseModel):
    current_month: str
    baidu_used: int
    baidu_limit: int
    local_used: int
    disclaimer: str

# Local AI / LLM Schemas
class ModelInfo(BaseModel):
    name: str
    size: Optional[str] = None
    modified_at: Optional[str] = None
    is_installed: bool = False
    is_recommended: bool = False
    description: Optional[str] = None

class ModelsOverviewResponse(BaseModel):
    runtime_installed: bool
    runtime_version: Optional[str] = None
    current_model: str
    available_models: List[ModelInfo] = []
    error: Optional[str] = None

class ModelSelectRequest(BaseModel):
    model_name: str

# Chat & RAG Schemas
class CitationItem(BaseModel):
    citation_index: int
    document_id: str
    filename: str
    page_number: int
    snippet: str

class ChatMessage(BaseModel):
    role: str
    content: str
    citations: Optional[List[CitationItem]] = None
    created_at: Optional[datetime] = None

class ChatRequest(BaseModel):
    notebook_id: Optional[str] = None
    conversation_id: Optional[str] = None
    question: Optional[str] = None
    message: Optional[str] = None
    rag_enabled: bool = True
    model_name: Optional[str] = None
    stream: bool = False

class ChatResponse(BaseModel):
    conversation_id: str
    message_id: str
    answer: str
    citations: List[CitationItem]
    grounded: bool
    rag_enabled: bool = True

class ConversationModeUpdate(BaseModel):
    rag_enabled: bool

class ConversationResponse(BaseModel):
    id: str
    notebook_id: Optional[str] = None
    title: str
    rag_enabled: bool = True
    created_at: datetime
    updated_at: datetime
    messages: List[ChatMessage] = []
    model_config = ConfigDict(from_attributes=True)
