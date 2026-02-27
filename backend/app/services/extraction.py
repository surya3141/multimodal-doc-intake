"""
Multimodal Extraction Service
Uses OpenAI GPT-4o (or compatible multimodal model) to extract structured
fields and tables from document text and images.
"""

import base64
import io
import json
import time
from dataclasses import dataclass, field
from typing import Any, Optional

import structlog

from app.config import get_settings

logger = structlog.get_logger()
settings = get_settings()


@dataclass
class FieldExtraction:
    """A single extracted field."""
    field_name: str
    field_value: Optional[str]
    field_type: str = "string"
    confidence: float = 0.0
    page_number: Optional[int] = None
    bounding_box: Optional[dict] = None


@dataclass
class TableExtraction:
    """A single extracted table."""
    table_name: Optional[str] = None
    headers: list[str] = field(default_factory=list)
    rows: list[list[Any]] = field(default_factory=list)
    confidence: float = 0.0
    page_number: Optional[int] = None


@dataclass
class ExtractionOutput:
    """Complete extraction output."""
    fields: list[FieldExtraction]
    tables: list[TableExtraction]
    overall_confidence: float
    structured_data: dict[str, Any]
    raw_output: dict[str, Any]
    duration_ms: int = 0
    token_usage: dict[str, int] = field(default_factory=dict)


# ── Default extraction schema definition ─────────────────────
DEFAULT_EXTRACTION_SCHEMA = {
    "fields": [
        {"name": "document_title", "type": "string", "description": "Title of the document"},
        {"name": "document_date", "type": "date", "description": "Date on the document"},
        {"name": "document_number", "type": "string", "description": "Document/reference number"},
        {"name": "issuer_name", "type": "string", "description": "Name of the issuing entity"},
        {"name": "issuer_address", "type": "string", "description": "Address of the issuing entity"},
        {"name": "recipient_name", "type": "string", "description": "Name of the recipient"},
        {"name": "recipient_address", "type": "string", "description": "Address of the recipient"},
        {"name": "total_amount", "type": "currency", "description": "Total monetary amount"},
        {"name": "tax_amount", "type": "currency", "description": "Tax amount if applicable"},
        {"name": "due_date", "type": "date", "description": "Due date if applicable"},
        {"name": "currency", "type": "string", "description": "Currency code (USD, EUR, etc.)"},
    ],
    "tables": [
        {
            "name": "line_items",
            "description": "Table of line items or itemized entries",
            "columns": ["description", "quantity", "unit_price", "amount"],
        }
    ],
}


class ExtractionService:
    """
    Service that orchestrates multimodal extraction from document content.
    Sends text + images to GPT-4o for structured field extraction.
    """

    def __init__(
        self,
        model: str = None,
        api_key: str = None,
        schema: dict = None,
    ):
        self.model = model or settings.extraction_model
        self.api_key = api_key or settings.openai_api_key
        self.schema = schema or DEFAULT_EXTRACTION_SCHEMA

    async def extract(
        self,
        text_content: str,
        page_images: Optional[list[bytes]] = None,
        custom_schema: Optional[dict] = None,
    ) -> ExtractionOutput:
        """
        Extract structured fields and tables from document content.

        Args:
            text_content: Full text extracted from document.
            page_images: Optional list of page images (PNG bytes) for multimodal.
            custom_schema: Optional override for extraction schema.
        """
        schema = custom_schema or self.schema
        start_time = time.time()

        try:
            result = await self._call_extraction_model(
                text_content, page_images, schema
            )
            duration_ms = int((time.time() - start_time) * 1000)
            result.duration_ms = duration_ms
            return result

        except Exception as e:
            logger.error("Extraction failed", error=str(e))
            duration_ms = int((time.time() - start_time) * 1000)
            return ExtractionOutput(
                fields=[],
                tables=[],
                overall_confidence=0.0,
                structured_data={},
                raw_output={"error": str(e)},
                duration_ms=duration_ms,
            )

    async def _call_extraction_model(
        self,
        text_content: str,
        page_images: Optional[list[bytes]],
        schema: dict,
    ) -> ExtractionOutput:
        """Call the multimodal model API for extraction."""
        try:
            import openai

            client = openai.AsyncOpenAI(api_key=self.api_key)
        except ImportError:
            logger.warning("openai package not installed, using mock extraction")
            return self._mock_extraction(text_content, schema)

        if not self.api_key:
            logger.warning("No OpenAI API key configured, using mock extraction")
            return self._mock_extraction(text_content, schema)

        # Build the prompt
        system_prompt = self._build_system_prompt(schema)
        messages = [{"role": "system", "content": system_prompt}]

        # Build user message with text and optional images
        user_content = []
        user_content.append({
            "type": "text",
            "text": f"Extract structured data from this document:\n\n{text_content[:8000]}",
        })

        # Attach page images for multimodal extraction
        if page_images:
            for i, img_bytes in enumerate(page_images[:5]):  # Limit to 5 pages
                b64 = base64.b64encode(img_bytes).decode("utf-8")
                user_content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{b64}",
                        "detail": "high",
                    },
                })

        messages.append({"role": "user", "content": user_content})

        # Call the model
        response = await client.chat.completions.create(
            model=self.model,
            messages=messages,
            response_format={"type": "json_object"},
            max_tokens=4096,
            temperature=0.1,
        )

        # Parse response
        raw_text = response.choices[0].message.content
        raw_output = json.loads(raw_text)
        token_usage = {
            "prompt_tokens": response.usage.prompt_tokens,
            "completion_tokens": response.usage.completion_tokens,
            "total_tokens": response.usage.total_tokens,
        }

        return self._parse_model_output(raw_output, schema, token_usage)

    def _build_system_prompt(self, schema: dict) -> str:
        """Build extraction system prompt from schema definition."""
        fields_desc = "\n".join(
            f"  - {f['name']} ({f['type']}): {f['description']}"
            for f in schema.get("fields", [])
        )
        tables_desc = "\n".join(
            f"  - {t['name']}: columns={t['columns']} — {t.get('description', '')}"
            for t in schema.get("tables", [])
        )

        return f"""You are a document extraction specialist. Extract structured information
from the provided document text and images. Return a JSON object with the following structure:

{{
  "fields": [
    {{"field_name": "...", "field_value": "...", "field_type": "...", "confidence": 0.0-1.0, "page_number": 1}}
  ],
  "tables": [
    {{"table_name": "...", "headers": [...], "rows": [[...]], "confidence": 0.0-1.0, "page_number": 1}}
  ],
  "overall_confidence": 0.0-1.0
}}

Fields to extract:
{fields_desc}

Tables to extract:
{tables_desc}

Rules:
- Set confidence between 0.0 and 1.0 for each field based on extraction certainty.
- If a field is not found, set field_value to null and confidence to 0.0.
- Preserve table structure accurately with proper headers and rows.
- Overall confidence should be the weighted average of field confidences.
- Be precise with dates (ISO 8601), numbers, and currency values.
"""

    def _parse_model_output(
        self, raw: dict, schema: dict, token_usage: dict
    ) -> ExtractionOutput:
        """Parse the model JSON output into structured ExtractionOutput."""
        fields = []
        for f_data in raw.get("fields", []):
            fields.append(FieldExtraction(
                field_name=f_data.get("field_name", ""),
                field_value=f_data.get("field_value"),
                field_type=f_data.get("field_type", "string"),
                confidence=float(f_data.get("confidence", 0.0)),
                page_number=f_data.get("page_number"),
                bounding_box=f_data.get("bounding_box"),
            ))

        tables = []
        for t_data in raw.get("tables", []):
            tables.append(TableExtraction(
                table_name=t_data.get("table_name"),
                headers=t_data.get("headers", []),
                rows=t_data.get("rows", []),
                confidence=float(t_data.get("confidence", 0.0)),
                page_number=t_data.get("page_number"),
            ))

        overall = float(raw.get("overall_confidence", 0.0))

        # Build structured data dict
        structured_data = {}
        for f in fields:
            structured_data[f.field_name] = f.field_value

        return ExtractionOutput(
            fields=fields,
            tables=tables,
            overall_confidence=overall,
            structured_data=structured_data,
            raw_output=raw,
            token_usage=token_usage,
        )

    def _mock_extraction(self, text_content: str, schema: dict) -> ExtractionOutput:
        """Generate mock extraction output for development/testing."""
        fields = []
        for f_def in schema.get("fields", []):
            fields.append(FieldExtraction(
                field_name=f_def["name"],
                field_value=f"[mock_{f_def['name']}]",
                field_type=f_def["type"],
                confidence=0.75,
                page_number=1,
            ))

        tables = []
        for t_def in schema.get("tables", []):
            tables.append(TableExtraction(
                table_name=t_def["name"],
                headers=t_def.get("columns", []),
                rows=[["Sample item", "1", "100.00", "100.00"]],
                confidence=0.70,
                page_number=1,
            ))

        structured_data = {f.field_name: f.field_value for f in fields}

        return ExtractionOutput(
            fields=fields,
            tables=tables,
            overall_confidence=0.72,
            structured_data=structured_data,
            raw_output={"mock": True},
            token_usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        )
