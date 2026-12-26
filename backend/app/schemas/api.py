"""Pydantic API schemas for ContextFlow."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, EmailStr, Field


# ---------------------------------------------------------------------------
# Authentication & User Profiles
# ---------------------------------------------------------------------------

class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=100)
    password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class UserProfile(BaseModel):
    id: str
    email: str
    full_name: str
    role: Literal["user", "admin"]
    is_active: bool
    created_at: str


class AuthResponse(BaseModel):
    user: UserProfile
    message: str


# ---------------------------------------------------------------------------
# Health / Providers / Dashboard
# ---------------------------------------------------------------------------

class ProviderStatus(BaseModel):
    id: str
    name: str
    kind: Literal["local_llm", "heuristic", "external_api"]
    model: str
    configured: bool
    available: bool
    loaded: bool = False
    requires_api_key: bool = False
    notes: str = ""


class SystemHealthResponse(BaseModel):
    status: str
    app_name: str
    max_upload_mb: int = 20
    ocr_engine: Dict[str, Any]
    token_estimator: Dict[str, Any]
    default_provider: str
    fallback_enabled: bool
    providers: List[ProviderStatus]


class DashboardStatsResponse(BaseModel):
    total_sessions: int
    total_files_processed: int
    total_original_tokens_est: int
    total_optimized_tokens_est: int
    total_tokens_saved_est: int
    average_savings_percent: float
    recent_sessions: List[Dict[str, Any]]


# ---------------------------------------------------------------------------
# Files & OCR
# ---------------------------------------------------------------------------

class UploadedFileInfo(BaseModel):
    file_id: str
    filename: str
    stored_name: str
    content_type: str
    size_bytes: int
    extension: str
    uploaded_at: str
    page_count: Optional[int] = None
    status: str = "uploaded"


class UploadResponse(BaseModel):
    files: List[UploadedFileInfo]


class OCRBlock(BaseModel):
    text: str
    confidence: Optional[float] = None
    bbox: Optional[List[List[float]]] = None
    page: int = 1
    is_code_like: bool = False
    is_heading_like: bool = False


class OCRFileResult(BaseModel):
    file_id: str
    filename: str
    engine_used: str
    status: Literal["completed", "partial", "warning", "failed"]
    extracted_text: str
    page_count: int = 1
    block_count: int = 0
    avg_confidence: Optional[float] = None
    blocks: List[OCRBlock] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    duration_ms: int = 0


class OCRRequest(BaseModel):
    file_ids: List[str] = Field(..., min_length=1)
    prefer_pdf_text_layer: bool = True
    preserve_layout: bool = True


class OCRResponse(BaseModel):
    combined_text: str
    results: List[OCRFileResult]
    warnings: List[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Token Analysis
# ---------------------------------------------------------------------------

class TextMetrics(BaseModel):
    tokens_estimated: int
    characters: int
    words: int
    lines: int


class TokenComparison(BaseModel):
    encoding: str
    original: TextMetrics
    optimized: TextMetrics
    tokens_saved_estimated: int
    savings_percent_estimated: float
    characters_saved: int
    words_saved: int
    formula: str = "((Original Tokens - Optimized Tokens) / Original Tokens) × 100"
    disclaimer: str = (
        "Token counts are approximate estimates computed with tiktoken and will differ "
        "from actual token counts in ChatGPT, Google Gemini, and Qwen tokenizers."
    )


class TokenAnalyzeRequest(BaseModel):
    original_text: str
    optimized_text: str = ""
    encoding: Optional[str] = None


# ---------------------------------------------------------------------------
# Optimization
# ---------------------------------------------------------------------------

class OptimizationOptions(BaseModel):
    remove_extra_whitespace: bool = True
    remove_duplicates: bool = True
    organize_structure: bool = True
    preserve_code_and_numbers: bool = True
    summarize: bool = False
    redact_secrets: bool = False
    output_style: Literal["structured", "compact", "technical"] = "structured"
    target_model: Literal["chatgpt", "gemini", "qwen", "generic"] = "generic"


class OptimizeRequest(BaseModel):
    original_text: str = Field(..., min_length=1)
    edited_text: Optional[str] = None
    provider: Optional[str] = None
    options: OptimizationOptions = Field(default_factory=OptimizationOptions)
    allow_fallback: Optional[bool] = None
    # Optional metadata for saving directly to history
    save_to_history: bool = True
    title: Optional[str] = None
    source_files: List[str] = Field(default_factory=list)
    user_question: str = ""
    constraints: str = ""
    expected_output_format: str = ""
    context_summary: str = ""


class OptimizeResponse(BaseModel):
    session_id: Optional[str] = None
    original_text: str
    optimized_text: str
    provider_requested: str
    provider_used: str
    model_used: str
    used_fallback: bool = False
    warnings: List[str] = Field(default_factory=list)
    changes_applied: List[str] = Field(default_factory=list)
    token_analysis: TokenComparison
    duration_ms: int = 0


# ---------------------------------------------------------------------------
# Prompt Generation
# ---------------------------------------------------------------------------

class PromptGenerateRequest(BaseModel):
    context: str = ""
    extracted_info: str = Field(..., min_length=1)
    user_question: str = ""
    constraints: str = ""
    expected_output_format: str = ""
    target_model: Literal["chatgpt", "gemini", "qwen", "generic"] = "generic"
    session_id: Optional[str] = None


class PromptGenerateResponse(BaseModel):
    prompt: str
    sections: Dict[str, str]
    token_metrics: TextMetrics
    encoding: str
    disclaimer: str


# ---------------------------------------------------------------------------
# Processing History
# ---------------------------------------------------------------------------

class HistoryRecord(BaseModel):
    id: str
    title: str
    created_at: str
    source_files: List[str]
    provider_used: str
    model_used: str
    used_fallback: bool
    original_text: str
    optimized_text: str
    generated_prompt: str
    user_question: str
    original_tokens_est: int
    optimized_tokens_est: int
    tokens_saved_est: int
    savings_percent_est: float
    encoding: str
    notes: List[str] = Field(default_factory=list)


class HistoryListResponse(BaseModel):
    items: List[HistoryRecord]
    total: int


class HistoryUpdatePromptRequest(BaseModel):
    generated_prompt: str
    title: Optional[str] = None
    user_question: Optional[str] = None
