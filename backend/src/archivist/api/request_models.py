"""Describe and check the information the browser may send to Archivist.

Plain language:
    Define the fields accepted for a question, conversation history, index entry,
    or budget update. Public visitors have a narrower set of choices and limits
    than local developers; the two question definitions keep that difference visible.

Technical role:
    Own the Pydantic request models, field constraints, default resolution, and
    cross-field validators. Routes use these models before dispatching work;
    server exposure selection, spend checks, and answering remain outside this file.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from archivist.answering.rag_pipeline import (
    COMPACT_RAG_POLICY_VERSION,
    RAG_POLICY_VERSION,
    AnswerStrategy,
)
from archivist.modes.archivist_modes import (
    ArchivistMode,
    application_compiled_modes,
    settings_for_archivist_mode,
)
from archivist.modes.perspectives import (
    AnswerPerspective,
    AnswerVoice,
    HistoriographicalLens,
    Worldview,
    settings_for_legacy_perspective,
)


SAFE_USAGE_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$"


class ConversationTurn(BaseModel):
    question: str = Field(min_length=1, max_length=4_000)
    answer: str = Field(min_length=1, max_length=12_000)
    archivist_mode: ArchivistMode | None = None
    archivist_mode_version: str | None = Field(default=None, max_length=32)
    influence_profile_id: str | None = Field(default=None, max_length=128)
    influence_profile_version: str | None = Field(default=None, max_length=32)


class DevelopmentRagPolicyVersion(StrEnum):
    """Development-only choices; the public request contract omits this field."""

    V26 = RAG_POLICY_VERSION
    V27_COMPACT = COMPACT_RAG_POLICY_VERSION


_APPLICATION_COMPILED_MODES = application_compiled_modes()


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4_000)
    n_results: int = Field(default=5, ge=1, le=12)
    archivist_mode: ArchivistMode = ArchivistMode.ESSENTIAL
    historiographical_lens: HistoriographicalLens = HistoriographicalLens.EVIDENCE_FIRST
    voice: AnswerVoice = AnswerVoice.SCHOLARLY
    worldview: Worldview = Worldview.NONE
    perspective: AnswerPerspective | None = None
    history: list[ConversationTurn] = Field(default_factory=list, max_length=12)
    conversation_id: str | None = Field(
        default=None,
        pattern=SAFE_USAGE_ID_PATTERN,
        max_length=128,
    )
    turn_id: str | None = Field(
        default=None,
        pattern=SAFE_USAGE_ID_PATTERN,
        max_length=128,
    )
    allow_over_budget: bool = False
    # Omitting this stays byte-identical to the retrieval behavior that predates
    # evidence scopes. n_results keeps its meaning for "rag" and has no effect
    # for "full_context", which has no retrieval depth to tune.
    answer_strategy: AnswerStrategy = AnswerStrategy.RAG
    # Omitted selects the current application-compiled product. Supplying V26
    # or V27 is an explicit local experiment that retains the frozen/development
    # evidence-planned pipelines without conflating their identity.
    rag_policy_version: DevelopmentRagPolicyVersion | None = None

    @field_validator("question")
    @classmethod
    def question_is_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("question cannot be blank")
        return stripped

    @field_validator("archivist_mode")
    @classmethod
    def archivist_mode_is_selectable(cls, value: ArchivistMode) -> ArchivistMode:
        if value not in _APPLICATION_COMPILED_MODES:
            raise ValueError("this Archivist mode is temporarily unavailable")
        return value

    @model_validator(mode="before")
    @classmethod
    def resolve_interpretive_defaults(cls, data: object) -> object:
        if not isinstance(data, Mapping):
            return data

        values = dict(data)
        if values.get("perspective") is not None:
            lens, voice, worldview = settings_for_legacy_perspective(values["perspective"])
            values.setdefault("historiographical_lens", lens)
            values.setdefault("voice", voice)
            values.setdefault("worldview", worldview)
        if "archivist_mode" in values:
            lens, voice, worldview = settings_for_archivist_mode(values["archivist_mode"])
            values.setdefault("historiographical_lens", lens)
            values.setdefault("voice", voice)
            values.setdefault("worldview", worldview)
        return values

    @model_validator(mode="after")
    def essential_has_no_prose_overrides(self) -> QuestionRequest:
        if (
            self.archivist_mode is ArchivistMode.ESSENTIAL
            and self.answer_strategy is AnswerStrategy.FULL_CONTEXT
        ):
            raise ValueError(
                "Essential is a direct-evidence RAG mode and requires Retrieved passages"
            )
        if (
            self.archivist_mode is ArchivistMode.ESSENTIAL
            and self.answer_strategy is AnswerStrategy.RAG
            and self.rag_policy_version is None
            and self.perspective is None
            and (
                self.historiographical_lens is not HistoriographicalLens.EVIDENCE_FIRST
                or self.voice is not AnswerVoice.SCHOLARLY
                or self.worldview is not Worldview.NONE
            )
        ):
            raise ValueError("Essential direct evidence does not use prose settings")
        return self


class IndexEntryRequest(BaseModel):
    term: str = Field(min_length=1)
    consult_existing_index: bool = False


class CostSettingsRequest(BaseModel):
    monthly_budget_usd: Decimal | None = Field(ge=Decimal("0.01"), le=Decimal("100000"))
    warning_threshold_percent: int = Field(ge=1, le=100)
    hard_limit_enabled: bool


class PublicConversationTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=1_500)
    answer: str = Field(min_length=1, max_length=6_000)
    archivist_mode: ArchivistMode | None = None
    archivist_mode_version: str | None = Field(default=None, max_length=32)
    influence_profile_id: str | None = Field(default=None, max_length=128)
    influence_profile_version: str | None = Field(default=None, max_length=32)


class PublicQuestionRequest(BaseModel):
    """The fixed public contract intentionally has no tuning or budget bypass."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=1_500)
    archivist_mode: ArchivistMode = ArchivistMode.ESSENTIAL
    historiographical_lens: HistoriographicalLens = HistoriographicalLens.EVIDENCE_FIRST
    voice: AnswerVoice = AnswerVoice.SCHOLARLY
    worldview: Worldview = Worldview.NONE
    history: list[PublicConversationTurn] = Field(default_factory=list, max_length=6)
    conversation_id: str | None = Field(
        default=None,
        pattern=SAFE_USAGE_ID_PATTERN,
        max_length=128,
    )
    turn_id: str | None = Field(
        default=None,
        pattern=SAFE_USAGE_ID_PATTERN,
        max_length=128,
    )
    answer_strategy: AnswerStrategy = AnswerStrategy.RAG

    @field_validator("question")
    @classmethod
    def question_is_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("question cannot be blank")
        return stripped

    @field_validator("archivist_mode")
    @classmethod
    def archivist_mode_is_selectable(cls, value: ArchivistMode) -> ArchivistMode:
        if value not in _APPLICATION_COMPILED_MODES:
            raise ValueError("this Archivist mode is temporarily unavailable")
        return value

    @model_validator(mode="before")
    @classmethod
    def resolve_mode_defaults(cls, data: object) -> object:
        if not isinstance(data, Mapping) or "archivist_mode" not in data:
            return data
        values = dict(data)
        lens, voice, worldview = settings_for_archivist_mode(values["archivist_mode"])
        values.setdefault("historiographical_lens", lens)
        values.setdefault("voice", voice)
        values.setdefault("worldview", worldview)
        return values

    @model_validator(mode="after")
    def essential_has_no_prose_overrides(self) -> PublicQuestionRequest:
        if (
            self.archivist_mode is ArchivistMode.ESSENTIAL
            and self.answer_strategy is AnswerStrategy.FULL_CONTEXT
        ):
            raise ValueError(
                "Essential is a direct-evidence RAG mode and requires Retrieved passages"
            )
        if self.archivist_mode is ArchivistMode.ESSENTIAL and (
            self.historiographical_lens is not HistoriographicalLens.EVIDENCE_FIRST
            or self.voice is not AnswerVoice.SCHOLARLY
            or self.worldview is not Worldview.NONE
        ):
            raise ValueError("Essential direct evidence does not use prose settings")
        return self
