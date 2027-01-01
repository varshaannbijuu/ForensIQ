"""Versioned JSON contracts shared by evidence, retrieval and intelligence."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

CONTRACT_VERSION = "1.0"


class CaseRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: str
    case_name: str
    case_description: str = ""
    created_at: str
    updated_at: str
    case_status: Literal["open", "closed", "archived"]


class EvidenceRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    contract_version: str = CONTRACT_VERSION
    evidence_id: str
    case_id: str | None
    original_filename: str = Field(min_length=1)
    source_reference: str = Field(min_length=1)
    stored_path: str
    detected_file_type: str | None
    declared_file_extension: str | None
    file_size: int = Field(ge=0)
    sha256: str
    acquisition_timestamp: str | None = None
    ingestion_timestamp: str
    processing_status: str

    @field_validator("sha256")
    @classmethod
    def valid_sha256(cls, value: str) -> str:
        if len(value) != 64 or any(char not in "0123456789abcdefABCDEF" for char in value):
            raise ValueError("sha256 must be a 64-character hexadecimal digest")
        return value.lower()


class ExtractionRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    extraction_id: str
    evidence_id: str
    extracted_text: str
    parser_name: str = Field(min_length=1)
    parser_version: str = Field(min_length=1)
    extraction_timestamp: str
    extraction_status: str
    extraction_metadata: dict[str, Any] = Field(default_factory=dict)


class ChunkRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    chunk_id: str
    evidence_id: str
    extraction_id: str
    chunk_text: str = Field(min_length=1)
    chunk_number: int = Field(ge=0)
    page_number: int | None = Field(default=None, gt=0)
    message_number: int | None = Field(default=None, gt=0)
    char_offset_start: int = Field(ge=0)
    char_offset_end: int = Field(ge=0)
    chunking_method: str
    chunking_version: str
    offset_unit: Literal["unicode_codepoint"] = "unicode_codepoint"

    @model_validator(mode="after")
    def valid_offsets(self):
        if self.char_offset_end < self.char_offset_start:
            raise ValueError("char_offset_end must be >= char_offset_start")
        return self


class EvidenceChunkContract(BaseModel):
    """Inter-module envelope; chunk offsets address extraction.extracted_text."""
    model_config = ConfigDict(extra="forbid")
    contract_version: str = CONTRACT_VERSION
    evidence: EvidenceRecord
    extraction: ExtractionRecord
    chunk: ChunkRecord

    @model_validator(mode="after")
    def consistent_references(self):
        if self.extraction.evidence_id != self.evidence.evidence_id:
            raise ValueError("extraction evidence_id does not match evidence")
        if self.chunk.evidence_id != self.evidence.evidence_id:
            raise ValueError("chunk evidence_id does not match evidence")
        if self.chunk.extraction_id != self.extraction.extraction_id:
            raise ValueError("chunk extraction_id does not match extraction")
        end = self.chunk.char_offset_end
        start = self.chunk.char_offset_start
        if end > len(self.extraction.extracted_text):
            raise ValueError("chunk offsets exceed extracted_text")
        if self.extraction.extracted_text[start:end] != self.chunk.chunk_text:
            raise ValueError("chunk text does not match extracted_text at offsets")
        return self
