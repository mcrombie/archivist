"""Assemble Archivist's server and select its development or public interface.

Plain language:
    This is the server startup entry point. Choose the interface allowed by
    server configuration: local project tools or the restricted public reader.
    Incoming browser options cannot switch that choice.

Technical role:
    Preserve archivist.api.web_api:app and create_app. Build the development app
    once and create public apps through public_routes. Retain explicit imports
    used by repository callers; route dependencies and state live in their owners.
"""

from __future__ import annotations

# These reexports have repository callers; new code should import the owner directly.
from fastapi import FastAPI, HTTPException as HTTPException
from archivist.answering.answer_progress import AnswerProgressStage as AnswerProgressStage
from archivist.answering.rag_pipeline import (
    COMPACT_RAG_POLICY_VERSION as COMPACT_RAG_POLICY_VERSION,
    RAG_POLICY_VERSION as RAG_POLICY_VERSION,
    V27_COMPACT_CANDIDATE_POLICY as V27_COMPACT_CANDIDATE_POLICY,
    AnswerStrategy as AnswerStrategy,
)
from archivist.api import development_routes
from archivist.api.answer_options import (
    _answer_mode_metadata as _answer_mode_metadata,
    _feature_flags as _feature_flags,
    _uses_application_compiled_answer as _uses_application_compiled_answer,
)
from archivist.api.development_routes import (
    EXPOSURE_SETTINGS as EXPOSURE_SETTINGS,
    FRONTEND_DIST as FRONTEND_DIST,
    cost_settings as cost_settings,
    cost_summary as cost_summary,
    question as question,
    update_cost_settings as update_cost_settings,
)
from archivist.api.progressive_delivery import (
    _STREAM_HEARTBEAT_SECONDS as _STREAM_HEARTBEAT_SECONDS,
    _GateLease as _GateLease,
    _ProgressiveDeliveryTiming as _ProgressiveDeliveryTiming,
    _safe_stream_error as _safe_stream_error,
    _StreamGateLifecycle as _StreamGateLifecycle,
)
from archivist.api.public_routes import (
    _PUBLIC_REQUEST_ID as _PUBLIC_REQUEST_ID,
    _create_public_app as _create_public_app,
    _preflight_public_progressive_question as _preflight_public_progressive_question,
    _run_public_question as _run_public_question,
)
from archivist.api.public_telemetry import PROCESS_EPOCH as PROCESS_EPOCH
from archivist.api.request_models import (
    CostSettingsRequest as CostSettingsRequest,
    DevelopmentRagPolicyVersion as DevelopmentRagPolicyVersion,
    PublicQuestionRequest as PublicQuestionRequest,
    QuestionRequest as QuestionRequest,
)
from archivist.config.exposure_profile import ExposureProfile, ExposureSettings
from archivist.modes.archivist_modes import ArchivistMode as ArchivistMode
from archivist.services.web_project import BASE_DIR as BASE_DIR


_development_app = development_routes.create_development_app()


# Question trail, server setup: Choose the public or development routes at startup.
# When the browser later sends a question, FastAPI uses the routes already registered
# on this app. The server's configuration determines which interface handles requests.
def create_app(settings: ExposureSettings | None = None) -> FastAPI:
    selected = settings or ExposureSettings.from_env()
    if selected.profile is ExposureProfile.PUBLIC_DEMO:
        return _create_public_app(selected)
    return _development_app


app = create_app(EXPOSURE_SETTINGS)
