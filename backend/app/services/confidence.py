"""
Confidence Scoring Service
Evaluates extraction confidence and determines if human review is needed.
"""

from dataclasses import dataclass
from typing import Any

import structlog

from app.config import get_settings
from app.services.extraction import ExtractionOutput, FieldExtraction

logger = structlog.get_logger()
settings = get_settings()


@dataclass
class ConfidenceReport:
    """Report on confidence analysis of an extraction."""
    overall_confidence: float
    requires_review: bool
    low_confidence_fields: list[str]
    field_confidences: dict[str, float]
    review_reason: str | None = None


class ConfidenceService:
    """
    Evaluates confidence scores and generates review recommendations.
    """

    def __init__(self, threshold: float = None):
        self.threshold = threshold or settings.confidence_threshold

    def evaluate(self, extraction: ExtractionOutput) -> ConfidenceReport:
        """
        Evaluate the confidence of an extraction result.

        Returns a ConfidenceReport indicating whether human review is needed.
        """
        field_confidences = {
            f.field_name: f.confidence for f in extraction.fields
        }

        low_conf_fields = [
            f.field_name
            for f in extraction.fields
            if f.confidence < self.threshold
        ]

        # Also check tables
        low_conf_tables = [
            t.table_name or f"table_{i}"
            for i, t in enumerate(extraction.tables)
            if t.confidence < self.threshold
        ]

        requires_review = (
            extraction.overall_confidence < self.threshold
            or len(low_conf_fields) > 0
            or len(low_conf_tables) > 0
        )

        # Build review reason
        reasons = []
        if extraction.overall_confidence < self.threshold:
            reasons.append(
                f"Overall confidence {extraction.overall_confidence:.2f} "
                f"is below threshold {self.threshold}"
            )
        if low_conf_fields:
            reasons.append(
                f"Low-confidence fields: {', '.join(low_conf_fields)}"
            )
        if low_conf_tables:
            reasons.append(
                f"Low-confidence tables: {', '.join(low_conf_tables)}"
            )

        return ConfidenceReport(
            overall_confidence=extraction.overall_confidence,
            requires_review=requires_review,
            low_confidence_fields=low_conf_fields + low_conf_tables,
            field_confidences=field_confidences,
            review_reason=" | ".join(reasons) if reasons else None,
        )

    def compute_weighted_confidence(
        self,
        fields: list[FieldExtraction],
        weights: dict[str, float] | None = None,
    ) -> float:
        """
        Compute weighted average confidence across fields.
        Higher-weight fields contribute more to the overall score.
        """
        if not fields:
            return 0.0

        if weights is None:
            # Equal weights
            return sum(f.confidence for f in fields) / len(fields)

        total_weight = 0.0
        weighted_sum = 0.0
        for f in fields:
            w = weights.get(f.field_name, 1.0)
            weighted_sum += f.confidence * w
            total_weight += w

        return weighted_sum / total_weight if total_weight > 0 else 0.0
