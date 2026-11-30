"""Isolated evaluation adapter for the retrieval-authored-v3 Professional cohort.

Plain language:
    Preserve the evaluation machinery behind the historical v3 answer experiment, whose recorded
    cohort was closed as a timeout diagnostic.

Technical role:
    Combine cached query embeddings, local retrieval, one-call authoring, measurement phases,
    usage records, and explicit ambiguity reconciliation. Closure and reporting preserve
    terminal artifacts. Map current source locations separately from historical Git identities;
    this module is not the current application request path.

Implementation notes:
The frozen V26 runner remains the historical record.  This module defines the
separate v3 cohort that reuses the already validated held-out query vectors, executes
the current deterministic retrieval/dossier path locally, and makes at most
one no-retry authoring operation per item.  All artifacts live below an
ignored private runtime root.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import math
import os
import sqlite3
import subprocess
from collections import Counter
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from archivist.config.paths import REPOSITORY_ROOT
from statistics import median
from time import perf_counter_ns
from typing import Any
from uuid import uuid4

from archivist.modes.archivist_modes import ArchivistMode, settings_for_archivist_mode
from archivist.answering.authored_response import (
    AUTHORED_RESPONSE_INPUT_SCHEMA,
    AUTHORED_RESPONSE_OUTPUT_SCHEMA,
    AUTHORED_RESPONSE_POLICY_VERSION,
    AUTHORED_RESPONSE_RENDERER_VERSION,
    AUTHORED_RESPONSE_SETTINGS,
    MAX_AUTHORED_RESPONSE_OUTPUT_TOKENS,
    AuthoredFailureCode,
    AuthoredResponse,
    AuthoredResponseResult,
    AuthoredResponseStatus,
    authored_response_prompt_metadata,
    build_authored_response_input,
    build_authored_response_instructions,
    generate_authored_response,
    validate_and_render_authored_response,
)
from archivist.answering.character_conversation import is_character_conversation_question
from archivist.data_access.corpus import get_all_chunks
from archivist.data_access.costs import (
    PROVIDER_REQUEST_TOKEN_OVERHEAD_UPPER_BOUND,
    UsageLedger,
    _request_json_value,
    projected_provider_operation_cost_nano_usd,
    usage_scope,
)
from archivist.evaluation.evaluation_artifacts import build_corpus_identity, build_git_worktree_identity
from archivist.evaluation.evaluation_judge import (
    ITEM_RUBRIC_PROMPT_SHA256,
    ITEM_RUBRIC_PROMPT_VERSION,
    JUDGE_MODEL,
    JUDGE_SETTINGS,
    build_item_rubric_input,
)
from archivist.evaluation.evaluation_scoring import audit_citations
from archivist.answering.evidence_compiler import compile_evidence_packet, render_direct_evidence_answer
from archivist.answering.evidence_dossier import (
    DEFAULT_HARD_EVIDENCE_TOKEN_LIMIT,
    DEFAULT_MAX_DOSSIER_UNITS,
    DEFAULT_MIN_DOSSIER_UNITS,
    DEFAULT_TARGET_EVIDENCE_TOKENS,
    RetrievalDossier,
    build_retrieval_dossier,
)
from archivist.evaluation.gold_provenance import normalized_question_sha256
from archivist.retrieval.query_planning import ResolvedTurn
from archivist.answering.rag_pipeline import preflight_answer_corpus
from archivist.retrieval.retrieval import (
    BM25_B,
    BM25_K1,
    HYBRID_RETRIEVAL_VERSION,
    LEXICAL_CANDIDATE_LIMIT,
    LEXICAL_WEIGHT,
    MAX_FINAL_SOURCES,
    MAX_PRIMARY_DISTANCE,
    RRF_K,
    SEMANTIC_CANDIDATE_LIMIT,
    SEMANTIC_WEIGHT,
    build_hybrid_results,
    plan_context_chunks,
)
from archivist.evaluation.retrieval_benchmark import (
    K_VALUES,
    LockedGold,
    load_locked_gold,
    sha256_file,
    validate_embedding_cache,
)


V3_EVALUATION_SCHEMA = "archivist.retrieval_authored_v3_evaluation/1"
V3_COHORT_MANIFEST_SCHEMA = "archivist.retrieval_authored_v3_cohort_manifest/1"
V3_GENERATION_INTENT_SCHEMA = "archivist.retrieval_authored_v3_generation_intent/1"
V3_GENERATION_OUTCOME_SCHEMA = "archivist.retrieval_authored_v3_generation_outcome/1"
V3_DECOMPOSITION_INTENT_SCHEMA = "archivist.retrieval_authored_v3_decomposition_intent/1"
V3_DECOMPOSITION_OUTCOME_SCHEMA = "archivist.retrieval_authored_v3_decomposition_outcome/1"
V3_RUBRIC_INTENT_SCHEMA = "archivist.retrieval_authored_v3_rubric_intent/1"
V3_RUBRIC_OUTCOME_SCHEMA = "archivist.retrieval_authored_v3_rubric_outcome/1"
V3_INSTRUMENT_FREEZE_SCHEMA = "archivist.retrieval_authored_v3_instrument_freeze/1"
V3_PUBLIC_SUMMARY_SCHEMA = "archivist.retrieval_authored_v3_public_summary/1"
V3_DIAGNOSTIC_PARTIAL_SUMMARY_SCHEMA = (
    "archivist.retrieval_authored_v3_diagnostic_partial_summary/1"
)
V3_DIAGNOSTIC_CLOSURE_SCHEMA = "archivist.retrieval_authored_v3_diagnostic_closure/1"
V3_AMBIGUITY_CONTINUATION_SCHEMA = (
    "archivist.retrieval_authored_v3_ambiguity_continuation/1"
)
V3_AMBIGUITY_CONTINUATION_CHAIN_SCHEMA = (
    "archivist.retrieval_authored_v3_ambiguity_continuation_chain/1"
)
V3_AMBIGUITY_CONTINUATION_ENTRY_SCHEMA = (
    "archivist.retrieval_authored_v3_ambiguity_continuation_entry/1"
)

EVALUATION_ID = "retrieval-authored-v3-professional-2026-08-13"
COHORT_CLASSIFICATION = "reused_locked_benchmark_not_pristine_held_out"
PRODUCT_COMMIT = "4e9d6ed01a7ed1d92f2124aefc07c3259675f1ad"
MASTER_REQUEST_ID = f"{EVALUATION_ID}-master"
MASTER_PROJECT_ID = "archivist-v3-evaluation"
MASTER_CONVERSATION_ID = EVALUATION_ID
MASTER_COST_CAP_NANO_USD = 7_000_000_000
MASTER_COST_CAP_USD = Decimal("7.00")
ORIGINAL_HARNESS_COMMIT = "fe229c891e741c73c67b47076a1af10c3ff4948a"
AMBIGUOUS_H002_RESERVED_NANO_USD = 399_575_000
RECOVERY_EFFECTIVE_TRACKED_CAP_NANO_USD = 6_600_425_000
H002_RECOVERY_HARNESS_COMMIT = "9edbaba921047a83ab57df23b68b4c7e967a21c6"
EXPECTED_H002_CONTINUATION_FILE_SHA256 = (
    "429a719e249ab7705988b65a1126587737ab12fbb9814202e706931f89738269"
)
EXPECTED_H002_CONTINUATION_CANONICAL_SHA256 = (
    "7e4046098141a15234da7b158f9594eb5cf8324ab0a4b2627f0a31c61a7a7d07"
)
AMBIGUITY_RECOVERY_DECLARATIONS: Mapping[str, Mapping[str, object]] = {
    "H003": {
        "sequence": 1,
        "turn_id": "H003:generation",
        "previous_recovery_harness_commit": H002_RECOVERY_HARNESS_COMMIT,
        "previous_continuation_file": "ambiguity-continuation.json",
        "generation_intent_file_sha256": (
            "2fbc96dfc731396a14fb1ae8991e02200fd9cf4fb2196605f8545a85a8229b16"
        ),
        "generation_intent_canonical_sha256": (
            "d33567d8cce8d8314deed5eb6e30da917c2fdf0c714f67df8265d7b3bc0698f1"
        ),
        "generation_outcome_file_sha256": (
            "f3cc6338c161c838f12b9ec7afea9261c3fcdb9ed344472f16da8ebe02281fa5"
        ),
        "generation_outcome_canonical_sha256": (
            "7ea69222e92ea421bc86fc3cbb9fd27e5185bdd410fbc91acf3c9879c4e014b4"
        ),
        "previous_continuation_file_sha256": EXPECTED_H002_CONTINUATION_FILE_SHA256,
        "provider_request_shape_sha256": (
            "da5e71fe6fdef52d162e24a80275bd386ffe71ad892a4178ee02ce45afc467a3"
        ),
        "provider_request_serialized_bytes": 22_297,
        "provider_request_token_overhead_upper_bound": 32_768,
        "provider_input_token_upper_bound": 55_065,
        "max_output_tokens": 1_800,
        "projected_worst_case_reserved_nano_usd": 398_156_250,
        "request_binding_sha256": (
            "bec1d6f3f4ab30f116d326206a9575d461eb6b8df77e5267a9166363557f3173"
        ),
        "next_item_id": "H004",
        "later_generation_item_ids_sha256": (
            "75e332da0125cf75d81758aacd3645e006f0bb3067404230763d180be7471a96"
        ),
    },
    "H021": {
        "sequence": 2,
        "turn_id": "H021:generation",
        "previous_recovery_harness_commit": (
            "d4143c779e75fdf850d302583ec6fde2f1ce0979"
        ),
        "previous_continuation_file": "ambiguity-continuations/0001-H003.json",
        "generation_intent_file_sha256": (
            "8ccac460a72f35657796c5f71bca0e4ae09e9ce0ad668dd1302f1831d03947e4"
        ),
        "generation_intent_canonical_sha256": (
            "1cb8df6d517bb5f0eafb90d00eae31ada2b7d734622166bb1ca14fae2bacb5dc"
        ),
        "generation_outcome_file_sha256": (
            "16c6e6d2cdcebc032abb23ecda51b15a5cfc1cb8f3a840b5561662cce4fd4cd9"
        ),
        "generation_outcome_canonical_sha256": (
            "c3eb3ebb130f2abf8941354a052a8582bbd67f1a5216fa0882d33632be181f98"
        ),
        "previous_continuation_file_sha256": (
            "860dfc056e3b0889b2eb489e0e6fcdfd801a2bc4a7755e568afb3f82e4823330"
        ),
        "provider_request_shape_sha256": (
            "67b8150d9b69754d8650be9a548411ed53497276268cd65bf74bd13043cdf43b"
        ),
        "provider_request_serialized_bytes": 21_410,
        "provider_request_token_overhead_upper_bound": 32_768,
        "provider_input_token_upper_bound": 54_178,
        "max_output_tokens": 1_800,
        "projected_worst_case_reserved_nano_usd": 392_612_500,
        "request_binding_sha256": (
            "5ec831a3895f1c47be49a0a00accdb50cd7c51be0d0ad72dcb78b9e84c1165c7"
        ),
        "next_item_id": "H022",
        "later_generation_item_ids_sha256": (
            "9999fcadbf9b834f2b3f8c33dd3846bac0e255ec6788c1dca8137c2065c293aa"
        ),
    },
    "H025": {
        "sequence": 3,
        "turn_id": "H025:generation",
        "previous_recovery_harness_commit": (
            "ae6b579b34e23005302d274d9f2ff3d2be2d52e9"
        ),
        "previous_continuation_file": "ambiguity-continuations/0002-H021.json",
        "generation_intent_file_sha256": (
            "7ed3889d3e73dd9b9057c2a0fc99a0570a998767f0f6dbc28a0b1b05b8a40e42"
        ),
        "generation_intent_canonical_sha256": (
            "599db1a0f562280d28aa8561aba3be4bc3aee3cb052561c51f8cd3337cfe83f2"
        ),
        "generation_outcome_file_sha256": (
            "eea018822db00a3378a64dbd2fac79153ece7b876cbe60a2dfe2b2a406abb21b"
        ),
        "generation_outcome_canonical_sha256": (
            "cf94a54fdca163811b5913e6bdb01a5dc526addf9f5512384a5d5d9b64ec5e2f"
        ),
        "previous_continuation_file_sha256": (
            "85ca14894d438da4e544d934a2b765ba4b615d934991210efd37525448260c7c"
        ),
        "provider_request_shape_sha256": (
            "f57dedaba8fc55930d60b5b0718ed5a86d2fdd20f7f3c82031b60f517dd02336"
        ),
        "provider_request_serialized_bytes": 23_481,
        "provider_request_token_overhead_upper_bound": 32_768,
        "provider_input_token_upper_bound": 56_249,
        "max_output_tokens": 1_800,
        "projected_worst_case_reserved_nano_usd": 405_556_250,
        "request_binding_sha256": (
            "de0060d3299973783267fd02d959b721ea12373eadf5e2497194852c7e5f9044"
        ),
        "next_item_id": "H026",
        "later_generation_item_ids_sha256": (
            "7850d82fd6ad7fefb0d2dd21cf8acf489a00a4ce8e4ff04c4520fa1de3cc5124"
        ),
    },
    "H026": {
        "sequence": 4,
        "turn_id": "H026:generation",
        "previous_recovery_harness_commit": (
            "7d8b50904d05e8bcd7b33f11ef1d2cf6943d79df"
        ),
        "previous_continuation_file": "ambiguity-continuations/0003-H025.json",
        "generation_intent_file_sha256": (
            "d96c7c10b4b54d90732a73d9d4907a3a93e28450c41a0d29c84f6159bb05f7c4"
        ),
        "generation_intent_canonical_sha256": (
            "23920cde225d2304d8398b004e0587b0f9f6160cdb0a5a3008cd0d2857a98add"
        ),
        "generation_outcome_file_sha256": (
            "f14d8e0c6ca0844faf9a58271a48a5f479ed6ed9ad55601771b9cfb206189f47"
        ),
        "generation_outcome_canonical_sha256": (
            "04d4e26b02b68c5795ef11de5da33b0391ce313cd92fca01e37c44977df54f11"
        ),
        "previous_continuation_file_sha256": (
            "65a4d3b1dca437af280a4033826487a26882a36f96a3ff2da4130f77bd0eafda"
        ),
        "provider_request_shape_sha256": (
            "10a9d760d090a93d10b32ea906f2ed09f04e55d2fae30b46a1d6480858875aed"
        ),
        "provider_request_serialized_bytes": 23_533,
        "provider_request_token_overhead_upper_bound": 32_768,
        "provider_input_token_upper_bound": 56_301,
        "max_output_tokens": 1_800,
        "projected_worst_case_reserved_nano_usd": 405_881_250,
        "request_binding_sha256": (
            "d86b1a5cd99c0f34b5962109b306aa110417ea7060460f5f9b913b890bf7159f"
        ),
        "next_item_id": "H027",
        "later_generation_item_ids_sha256": (
            "9723623b6ec36353d5837705057a0cdf8e189dbacb724968adf2e9d90cdb5cf7"
        ),
    },
    "H027": {
        "sequence": 5,
        "turn_id": "H027:generation",
        "previous_recovery_harness_commit": (
            "b1a79f79b64b341be140a5d15fbbfe510099417b"
        ),
        "previous_continuation_file": "ambiguity-continuations/0004-H026.json",
        "generation_intent_file_sha256": (
            "be28db6792991a1991802b77b77e3c10ea67562e5757d4db28c875395129f4db"
        ),
        "generation_intent_canonical_sha256": (
            "6b23bc34d6a8d63586d81c89674967f676544ca2b05b143fc4b2e942ab7a3d03"
        ),
        "generation_outcome_file_sha256": (
            "c2118e787f48e6ab69bbdf7154bb272a8cddf56ff7f8b054f6390f68c3547cbf"
        ),
        "generation_outcome_canonical_sha256": (
            "2e438610328e314967f3f66e34addd756b707490b563bbcdbf39a54445041f26"
        ),
        "previous_continuation_file_sha256": (
            "f38ce09650f6f80efb62970f474887d422324c727e58bd9238cd15233752bfe1"
        ),
        "provider_request_shape_sha256": (
            "73c163241c8fbea48666bdad4176dcd054bdf69341db484ea7c18be3a12d57ad"
        ),
        "provider_request_serialized_bytes": 21_064,
        "provider_request_token_overhead_upper_bound": 32_768,
        "provider_input_token_upper_bound": 53_832,
        "max_output_tokens": 1_800,
        "projected_worst_case_reserved_nano_usd": 390_450_000,
        "request_binding_sha256": (
            "154a73ccfff401c201b84fb5bfc169fd8b1ef571f1652ca0806fb818bc55d9b7"
        ),
        "next_item_id": "H028",
        "later_generation_item_ids_sha256": (
            "a545f0497f4f79cc365cd1ba8c5ab3f4cc0ba176172e7cf2834a5c5d5c30c513"
        ),
    },
    "H031": {
        "sequence": 6,
        "turn_id": "H031:generation",
        "previous_recovery_harness_commit": (
            "71ba7984757b243c569df5a34b0ab1f549cab464"
        ),
        "previous_continuation_file": "ambiguity-continuations/0005-H027.json",
        "generation_intent_file_sha256": (
            "7f1c039de5f989778680f0d8af4b2c76fabf490a0eaeaaeafbbe5cc915637ddb"
        ),
        "generation_intent_canonical_sha256": (
            "8db62e33153d0dcd12d38c7ab7cb7aa7ca4045afcf1aa531a09ceb592cc637bf"
        ),
        "generation_outcome_file_sha256": (
            "9246559e008624984eacacbd607fc4c904e6046f3d2224cb4190e1a80f702366"
        ),
        "generation_outcome_canonical_sha256": (
            "c20edfb9d9d663f7d7086809a490efc2365cbea88715ae9abf46b1d0fe1d98b1"
        ),
        "previous_continuation_file_sha256": (
            "ec044853da4f1d1cc9f61af860b74fde17e65ca9ac00008239199499477faa7f"
        ),
        "provider_request_shape_sha256": (
            "e98380bdca0e025b294cbd07b251701a041293b6e815e8d8742eeabcb17b05d6"
        ),
        "provider_request_serialized_bytes": 23_616,
        "provider_request_token_overhead_upper_bound": 32_768,
        "provider_input_token_upper_bound": 56_384,
        "max_output_tokens": 1_800,
        "projected_worst_case_reserved_nano_usd": 406_400_000,
        "request_binding_sha256": (
            "48a22a71fe118b18aa0aae28b2255ef769865ea00180debf7d309addb79b9add"
        ),
        "next_item_id": "H032",
        "later_generation_item_ids_sha256": (
            "9dc593fb9cd4be53e4309f9edcabc463b564e8af1003df1b9c70da6a8ddf9cd5"
        ),
    },
    "H001:decomposition": {
        "sequence": 7,
        "turn_id": "H001:decomposition",
        "phase": "decomposition",
        "operation": "eval_claim_decomposition_v2",
        "previous_recovery_harness_commit": (
            "3f4cac4bb3a95e0aefcdbde9d6842ec45c96e1f1"
        ),
        "previous_continuation_file": "ambiguity-continuations/0006-H031.json",
        "intent_file_sha256": (
            "6b42361ffbf2cc548873d517ef8ba0363a8efef4cece0897cba575a18a1f33be"
        ),
        "intent_canonical_sha256": (
            "8ce5e8986d88713910cc179f9e07d261d589a9df76539f3308fb85e021b3ad13"
        ),
        "outcome_file_sha256": (
            "7d1fdc89e7c0b7b6c24f1dc14b89b8db9f8e09b67624ad2405487c03cf56b2a9"
        ),
        "outcome_canonical_sha256": (
            "7172afc5a8b30501473d0f529e8ac6faa38f8509e12b79085d121f9f0512764f"
        ),
        "previous_continuation_file_sha256": (
            "cc33f875abe1f1fbcbacd21e3bd39921875693467ea045d6bf454df27edcf863"
        ),
        "provider_request_shape_sha256": (
            "cf42cd51897a3e9602d94505bb423dbe3f883c00e7449506141e83b064c63e64"
        ),
        "provider_request_serialized_bytes": 4_347,
        "provider_request_token_overhead_upper_bound": 32_768,
        "provider_input_token_upper_bound": 37_115,
        "max_output_tokens": 4_000,
        "projected_worst_case_reserved_nano_usd": 175_984_375,
        "request_binding_sha256": (
            "b958c251e09725081c5e590b58eeadbbfd9788d94a7d44a6f2046ffbdb579a97"
        ),
        "next_item_id": "H002",
        "next_turn_id": "H002:decomposition",
        "later_phase_turn_ids_sha256": (
            "b3f133f9d42296f387c30d0d3e9c3513492780491c25f99c7da6c0d03750c6f7"
        ),
    },
    "H012:decomposition": {
        "sequence": 8,
        "turn_id": "H012:decomposition",
        "phase": "decomposition",
        "operation": "eval_claim_decomposition_v2",
        "previous_recovery_harness_commit": (
            "bc2111b0b336764457b9539c402389142741e70b"
        ),
        "previous_continuation_file": (
            "ambiguity-continuations/0007-H001-decomposition.json"
        ),
        "intent_file_sha256": (
            "d69d2739c9a24bd64cec53092e0e1b6351c86273d27e50314dcc0eae2dc46081"
        ),
        "intent_canonical_sha256": (
            "6cefcaa673641ebe2e3e32cde7a67b18d58a931617c425b423b10ad37b31fe8a"
        ),
        "outcome_file_sha256": (
            "40ae8b368da730e692334edf9a258832138e329a51256d1871113cd2b89d157b"
        ),
        "outcome_canonical_sha256": (
            "09aa91a24f9e7446dea321a6bb1ae0ffb24c124fa04b06f8cff5514976847165"
        ),
        "previous_continuation_file_sha256": (
            "0a63acd50508d4baef512fa2a4ac7db6e80952ece01e004333b40407026a7be5"
        ),
        "provider_request_shape_sha256": (
            "566fced7a1438b2d2e85ab2171f695e8571950d9e3ee37062db130250234f8aa"
        ),
        "provider_request_serialized_bytes": 5_689,
        "provider_request_token_overhead_upper_bound": 32_768,
        "provider_input_token_upper_bound": 38_457,
        "max_output_tokens": 4_000,
        "projected_worst_case_reserved_nano_usd": 180_178_125,
        "request_binding_sha256": (
            "da423c679c205a10046a640d97399754e1a541e93aca1d95977c8d220e369d7a"
        ),
        "next_item_id": "H013",
        "next_turn_id": "H013:decomposition",
        "later_phase_turn_ids_sha256": (
            "0380ca790638ca3f036c4542f1a541ad6b673e2614ee86b341ed7b229bcca11c"
        ),
    },
    "H013:decomposition": {
        "sequence": 9,
        "turn_id": "H013:decomposition",
        "phase": "decomposition",
        "operation": "eval_claim_decomposition_v2",
        "previous_recovery_harness_commit": (
            "a9d53e7e83586b6b6bc79e5702662ec4163dc98e"
        ),
        "previous_continuation_file": (
            "ambiguity-continuations/0008-H012-decomposition.json"
        ),
        "intent_file_sha256": (
            "2b3307ce477ac994e5910621d541a56a837c007a0b0107fb01eab63714b10c2a"
        ),
        "intent_canonical_sha256": (
            "3fc301319d7913de3f2a2f4496d015cf9a5b03ce944aa2d7a59c396ecb60858f"
        ),
        "outcome_file_sha256": (
            "8ef5f44565f37468ca63146b415926405da5b823b211d7ec757391ad96ba8920"
        ),
        "outcome_canonical_sha256": (
            "5faeddedea82df560fc726f16961b9f5a17bd984b1e8e535348a768c9620ab85"
        ),
        "previous_continuation_file_sha256": (
            "53e98db329dbe5eb2bcadbdcc52ccb0b5290768e6be04a99b0f94ed3ec56d210"
        ),
        "provider_request_shape_sha256": (
            "3080f88bd82f4598eca77b66b645cbeaa0be9ae424fd157922bd2fa7ba02fa38"
        ),
        "provider_request_serialized_bytes": 5_437,
        "provider_request_token_overhead_upper_bound": 32_768,
        "provider_input_token_upper_bound": 38_205,
        "max_output_tokens": 4_000,
        "projected_worst_case_reserved_nano_usd": 179_390_625,
        "request_binding_sha256": (
            "4a859757dfdc9d8d8343427be9ab5ce70f2d1a77dd1d6acaa12f1fa4f00610a1"
        ),
        "next_item_id": "H014",
        "next_turn_id": "H014:decomposition",
        "later_phase_turn_ids_sha256": (
            "934860546994dfe27e96983456aa019f019e6f132ba8de42f14c419667cd5f9a"
        ),
    },
    "H014:decomposition": {
        "sequence": 10,
        "turn_id": "H014:decomposition",
        "phase": "decomposition",
        "operation": "eval_claim_decomposition_v2",
        "previous_recovery_harness_commit": (
            "e5f40d296fb58925d586bc54e8bd19d1e42725db"
        ),
        "previous_continuation_file": (
            "ambiguity-continuations/0009-H013-decomposition.json"
        ),
        "intent_file_sha256": (
            "35e053871fa024940b023a95ac348915aeff6579816f8bb6d4b1beb8a1b075eb"
        ),
        "intent_canonical_sha256": (
            "d14eeb34def00c2950625121ca4056ff7b3bbd46c3066566bc6d14f818de0bc2"
        ),
        "outcome_file_sha256": (
            "008c18e4248298a3b1156331aabcc3e1330f4b10e0f6b8572fed71e6ff7c71b0"
        ),
        "outcome_canonical_sha256": (
            "868eb65848ff800498ded2ebab71047e2195f8e00d305e18142e1c914ad36727"
        ),
        "previous_continuation_file_sha256": (
            "3b102a33b6de74e13a614ae782e88a41a5054ca80230bc34971bab13355f4656"
        ),
        "provider_request_shape_sha256": (
            "8696b68731d37e45c7cf3fe70fe847a7958ec73d814224508e7d6e76aa7749cd"
        ),
        "provider_request_serialized_bytes": 4_419,
        "provider_request_token_overhead_upper_bound": 32_768,
        "provider_input_token_upper_bound": 37_187,
        "max_output_tokens": 4_000,
        "projected_worst_case_reserved_nano_usd": 176_209_375,
        "request_binding_sha256": (
            "8957a11a89e812221c9413cb36a1a3f2d64c9393072fdffcffdeb9c0d34f69d0"
        ),
        "next_item_id": "H015",
        "next_turn_id": "H015:decomposition",
        "later_phase_turn_ids_sha256": (
            "6c4b255d593cec211df15021ccb6e5c1a188a440ceafa3bd7b59276936a98080"
        ),
    },
}

EXPECTED_GOLD_SHA256 = "72c4e8450a40dcf608757abd1244fe45cb57d3c1c1daccee10bedf4283e8f2f2"
EXPECTED_PROVENANCE_SHA256 = "b4a023cce4639558ce5c26dc1ec473e072bef72ba2fb77dfab8b7d61ddc4ae6a"
EXPECTED_COMMITMENT_SHA256 = "7e5dcb7f92fbb03f5943b0913d37486355de6b658d734d3bc262cafeda0f1f0c"
EXPECTED_MANIFEST_SHA256 = "b7ff94315a3f1f28c831e2c3ca62c385567d2b1447c19ff45139d175c3ff3c17"
EXPECTED_CHUNKS_SHA256 = "02e87cd42dc366a04f4b1ec43936599475cf18d120e26ce729da482a5949d6cc"
EXPECTED_CACHE_SHA256 = "80524b064086d4b677b0f7f5b2cf5f0579256ba7c262c63c06c3807bece7ce09"
EXPECTED_QUESTION_SET_SHA256 = "4bd59fb7cb56a77402dac5f59a1bd092eb6ae2353553ab1c9e85743289e8c6d8"
EXPECTED_INDEX_IDENTITY_SHA256 = (
    "2c0a15e6fb728528942cc1cdf664b532aab63dda2956981a607242bce361448c"
)
EXPECTED_ORIGINAL_COHORT_MANIFEST_FILE_SHA256 = (
    "8ca62c90d4d8ae4bce80d577f67f72d9a744c620df5981005aa361b956270c59"
)
EXPECTED_ORIGINAL_COHORT_MANIFEST_CANONICAL_SHA256 = (
    "4f383c051d91d75f68054bcc3ce953e77207ea1e6973c2a65441c4c6ac343898"
)
EXPECTED_H002_GENERATION_INTENT_FILE_SHA256 = (
    "b27abeeac65a1bffe7843bce682e80d8e3ddf5b02960daef2799e1bc1ccb39e9"
)
EXPECTED_H002_GENERATION_INTENT_CANONICAL_SHA256 = (
    "41fbcc218a8e60d9c45f94e37bbcdddb70399885dc3f82a4b2ac03b3030260a9"
)
EXPECTED_H002_GENERATION_OUTCOME_FILE_SHA256 = (
    "01b4e4a32a38c6814383b3eb0aa49ab490e0d0a29dd9212fa2232245cc33636e"
)
EXPECTED_H002_GENERATION_OUTCOME_CANONICAL_SHA256 = (
    "38fed537ed2221596fa390b93bd3b931de711803e5add061e575e16146718d87"
)
EXPECTED_ITEM_COUNT = 37
EXPECTED_COLLECTION_COUNT = 481
N_RESULTS = 5
DIAGNOSTIC_DECOMPOSITION_ITEM_IDS = tuple(
    f"H{ordinal:03d}" for ordinal in range(1, 15)
)


class V3EvaluationError(RuntimeError):
    """Raised before a cohort invariant can be weakened or made ambiguous."""


@dataclass(frozen=True, slots=True)
class V3Paths:
    root: Path
    gold: Path
    provenance: Path
    question_commitment: Path
    corpus_manifest: Path
    chunks: Path
    cache: Path
    catalog: Path
    uv_lock: Path
    chroma: Path

    @property
    def ledger(self) -> Path:
        return self.root / "usage.sqlite3"

    @property
    def cohort_manifest(self) -> Path:
        return self.root / "cohort-manifest.json"

    @property
    def instrument_freeze(self) -> Path:
        return self.root / "instrument-freeze.json"

    @property
    def ambiguity_continuation(self) -> Path:
        return self.root / "ambiguity-continuation.json"

    @property
    def ambiguity_chain(self) -> Path:
        return self.root / "ambiguity-continuation-chain.json"

    @property
    def ambiguity_entries(self) -> Path:
        return self.root / "ambiguity-continuations"

    @property
    def diagnostic_partial_summary(self) -> Path:
        return self.root / "diagnostic-partial-summary.json"

    @property
    def diagnostic_closure(self) -> Path:
        return self.root / "diagnostic-closure.json"


@dataclass(frozen=True, slots=True)
class ProviderObservation:
    response_id: str | None
    model: str | None
    status: str | None
    created_at: int | float | str | None
    system_fingerprint: str | None


@dataclass(frozen=True, slots=True)
class PreparedV3Cohort:
    paths: V3Paths
    gold: LockedGold
    items: tuple[Mapping[str, object], ...]
    embeddings: Mapping[str, list[float]]
    collection: object
    chunks: list[dict[str, Any]]
    corpus_trace: Mapping[str, object]
    manifest: Mapping[str, object]


def default_paths(base_dir: Path, *, root: Path | None = None) -> V3Paths:
    runtime_root = _private_evaluation_root(
        base_dir,
        root or base_dir / "runtime" / "evaluations" / EVALUATION_ID,
    )
    return V3Paths(
        root=runtime_root.resolve(),
        gold=base_dir / "fixtures" / "gold_set.json",
        provenance=base_dir / "fixtures" / "gold_set.provenance.json",
        question_commitment=base_dir / "fixtures" / "gold_questions.commitment.json",
        corpus_manifest=base_dir / "fixtures" / "corpus_manifest.json",
        chunks=base_dir / "output" / "chunks.json",
        cache=base_dir / "runtime" / "evaluations" / "retrieval-query-embeddings.json",
        catalog=base_dir / "fixtures" / "evaluation_model_catalog.json",
        uv_lock=base_dir / "backend" / "uv.lock",
        chroma=base_dir / "chroma_db",
    )


def _private_evaluation_root(base_dir: Path, root: Path) -> Path:
    """Resolve one gitignored run root strictly below ``runtime/evaluations``."""

    allowed_parent = (base_dir / "runtime" / "evaluations").resolve()
    resolved = root.resolve()
    try:
        relative = resolved.relative_to(allowed_parent)
    except ValueError as exc:
        raise V3EvaluationError(
            "v3 artifacts must stay under the private runtime/evaluations directory"
        ) from exc
    if not relative.parts:
        raise V3EvaluationError(
            "v3 artifacts require a dedicated child root under runtime/evaluations"
        )
    return resolved


def canonical_json_bytes(value: object) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=_json_default,
    ).encode("utf-8")


def canonical_json_sha256(value: object) -> str:
    return hashlib.sha256(canonical_json_bytes(value)).hexdigest()


def _json_default(value: object) -> object:
    model_dump = getattr(value, "model_dump", None)
    if callable(model_dump):
        return model_dump(mode="json")
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, (set, frozenset, tuple)):
        return list(value)
    if hasattr(value, "value"):
        return getattr(value, "value")
    raise TypeError(f"cannot serialize {type(value).__name__}")


def read_json_object(path: Path) -> dict[str, object]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise V3EvaluationError(f"invalid JSON artifact: {path}") from exc
    if not isinstance(value, dict):
        raise V3EvaluationError(f"JSON artifact must be an object: {path}")
    return value


def write_json_no_overwrite(path: Path, value: Mapping[str, object]) -> None:
    if path.exists():
        raise V3EvaluationError(f"sealed artifact already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, default=_json_default)
        + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def write_or_validate_json(path: Path, value: Mapping[str, object]) -> None:
    if path.exists():
        if read_json_object(path) != dict(value):
            raise V3EvaluationError(f"existing artifact changed: {path}")
        return
    write_json_no_overwrite(path, value)


def require_diagnostic_cohort_open(paths: V3Paths) -> None:
    """Reject every later evaluation mutation after terminal diagnostic closure."""

    if paths.diagnostic_closure.exists():
        raise V3EvaluationError(
            "v3 cohort is closed as an incomplete diagnostic; later evaluation phases "
            "and ambiguity reconciliations are permanently disabled"
        )


def _git_commit(base_dir: Path) -> str:
    completed = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=base_dir,
        check=False,
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        raise V3EvaluationError("could not resolve harness commit")
    return completed.stdout.strip()


def _git_is_ancestor(base_dir: Path, *, ancestor: str, descendant: str) -> bool:
    completed = subprocess.run(
        ["git", "merge-base", "--is-ancestor", ancestor, descendant],
        cwd=base_dir,
        check=False,
        capture_output=True,
        text=True,
    )
    return completed.returncode == 0


def _require_hash(path: Path, expected: str, label: str) -> None:
    actual = sha256_file(path)
    if actual != expected:
        raise V3EvaluationError(f"{label} SHA-256 changed: {actual}")


def _required_string(value: Mapping[str, object], field: str) -> str:
    item = value.get(field)
    if not isinstance(item, str) or not item.strip():
        raise V3EvaluationError(f"missing non-blank {field}")
    return item


def _index_identity(collection: object, manifest: Mapping[str, object]) -> dict[str, object]:
    store = manifest.get("store")
    if not isinstance(store, Mapping):
        raise V3EvaluationError("corpus manifest has no store identity")
    count_method = getattr(collection, "count", None)
    if not callable(count_method):
        raise V3EvaluationError("collection has no count method")
    metadata = getattr(collection, "metadata", None)
    configuration = getattr(collection, "configuration", None)
    hnsw = configuration.get("hnsw") if isinstance(configuration, Mapping) else None
    actual_space = (
        hnsw.get("space") if isinstance(hnsw, Mapping) else None
    ) or (metadata.get("hnsw:space") if isinstance(metadata, Mapping) else None)
    actual_chunks_hash = metadata.get("chunks_sha256") if isinstance(metadata, Mapping) else None
    actual_model = metadata.get("embedding_model") if isinstance(metadata, Mapping) else None
    identity = {
        "collection_name": str(store.get("collection_name") or ""),
        "collection_count": int(count_method()),
        "hnsw_space": str(actual_space or ""),
        "embedding_model": str(actual_model or ""),
        "chunks_sha256": str(actual_chunks_hash or ""),
    }
    if identity != {
        "collection_name": "manuscript",
        "collection_count": EXPECTED_COLLECTION_COUNT,
        "hnsw_space": "l2",
        "embedding_model": "text-embedding-3-small",
        "chunks_sha256": EXPECTED_CHUNKS_SHA256,
    }:
        raise V3EvaluationError("active vector index identity changed")
    if canonical_json_sha256(identity) != EXPECTED_INDEX_IDENTITY_SHA256:
        raise V3EvaluationError("active vector index identity hash changed")
    return identity


def _authored_schema_sha256() -> str:
    return canonical_json_sha256(AuthoredResponse.model_json_schema())


# The keys belong to the recorded cohort; the values locate today's source files.
# A relocated file still has to match the frozen blob bytes to pass the product guard.
_SOURCE_PATHS = {
    "src/archivist_modes.py": "backend/src/archivist/modes/archivist_modes.py",
    "src/authored_response.py": "backend/src/archivist/answering/authored_response.py",
    "src/character_conversation.py": "backend/src/archivist/answering/character_conversation.py",
    "src/corpus.py": "backend/src/archivist/data_access/corpus.py",
    "src/costs.py": "backend/src/archivist/data_access/costs.py",
    "src/evidence_dossier.py": "backend/src/archivist/answering/evidence_dossier.py",
    "src/evidence_compiler.py": "backend/src/archivist/answering/evidence_compiler.py",
    "src/model_config.py": "backend/src/archivist/config/model_config.py",
    "src/public_sources.py": "backend/src/archivist/api/public_sources.py",
    "src/query_planning.py": "backend/src/archivist/retrieval/query_planning.py",
    "src/rag_pipeline.py": "backend/src/archivist/answering/rag_pipeline.py",
    "src/retrieval.py": "backend/src/archivist/retrieval/retrieval.py",
    "src/retrieval_trace_contract.py": "backend/src/archivist/retrieval/retrieval_trace_contract.py",
}


def _source_file_hashes(base_dir: Path) -> dict[str, str]:
    return {
        historical_path: sha256_file(base_dir / current_path)
        for historical_path, current_path in _SOURCE_PATHS.items()
    }


def _require_product_source_unchanged(base_dir: Path) -> None:
    """Prove the later harness commit did not silently alter the frozen product."""

    for name, current_path in _SOURCE_PATHS.items():
        current = subprocess.run(
            ["git", "hash-object", current_path],
            cwd=base_dir,
            check=False,
            capture_output=True,
            text=True,
        )
        product = subprocess.run(
            ["git", "rev-parse", f"{PRODUCT_COMMIT}:{name}"],
            cwd=base_dir,
            check=False,
            capture_output=True,
            text=True,
        )
        if current.returncode != 0 or product.returncode != 0:
            raise V3EvaluationError(f"product commit omitted source binding {name}")
        if current.stdout.strip() != product.stdout.strip():
            raise V3EvaluationError(
                f"current {name} differs from declared product commit {PRODUCT_COMMIT}"
            )


def _decomposition_identity() -> Mapping[str, object]:
    try:
        from archivist.evaluation.evaluation_decomposition_v2 import decomposition_instrument_identity
    except ImportError as exc:
        raise V3EvaluationError("decomposition-v2 instrument is unavailable") from exc
    return decomposition_instrument_identity()


def build_v3_manifest(
    *,
    base_dir: Path,
    paths: V3Paths,
    gold: LockedGold,
    cache: Mapping[str, object],
    corpus_identity: Mapping[str, object],
    index_identity: Mapping[str, object],
    require_clean: bool,
) -> dict[str, object]:
    worktree = build_git_worktree_identity(base_dir)
    if require_clean and worktree.get("working_tree") != "clean":
        raise V3EvaluationError("v3 run-of-record phases require a clean working tree")
    harness_commit = _git_commit(base_dir)
    _require_product_source_unchanged(base_dir)
    prompt = authored_response_prompt_metadata(ArchivistMode.PROFESSIONAL)
    lens, voice, worldview = settings_for_archivist_mode(ArchivistMode.PROFESSIONAL)
    items = [
        {
            "id": _required_string(item, "id"),
            "question_sha256": normalized_question_sha256(_required_string(item, "question")),
            "stratum": _required_string(item, "stratum"),
            "expected_behavior": _required_string(item, "expected_behavior"),
        }
        for item in gold.items
    ]
    return {
        "schema": V3_COHORT_MANIFEST_SCHEMA,
        "evaluation_id": EVALUATION_ID,
        "classification": COHORT_CLASSIFICATION,
        "classification_limitation": (
            "The unchanged locked benchmark is reused after prior V26 exposure; this is a "
            "descriptive current-system cohort, not a pristine blind first-look test."
        ),
        "system_under_test": {
            "product_commit": PRODUCT_COMMIT,
            "harness_commit": harness_commit,
            "rag_policy": AUTHORED_RESPONSE_POLICY_VERSION,
            "mode": ArchivistMode.PROFESSIONAL.value,
            "source_file_sha256": _source_file_hashes(base_dir),
        },
        "working_tree": worktree,
        "locked_inputs": {
            "gold_set_sha256": gold.gold_set_sha256,
            "gold_provenance_sha256": sha256_file(paths.provenance),
            "question_commitment_sha256": sha256_file(paths.question_commitment),
            "question_set_sha256": gold.question_set_sha256,
            "corpus_manifest_sha256": corpus_identity["corpus_manifest_sha256"],
            "chunks_sha256": corpus_identity["chunks_sha256"],
            "embedding_cache_sha256": sha256_file(paths.cache),
            "provider_catalog_sha256": sha256_file(paths.catalog),
            "dependency_lock_sha256": sha256_file(paths.uv_lock),
        },
        "query_embeddings": {
            "source": "validated_cached_vectors",
            "cache_schema": cache.get("schema"),
            "model": cache.get("model"),
            "item_count": cache.get("question_count"),
            "provider_operations_in_this_cohort": 0,
        },
        "corpus": dict(corpus_identity),
        "index": {
            **dict(index_identity),
            "identity_sha256": canonical_json_sha256(index_identity),
        },
        "retrieval": {
            "version": HYBRID_RETRIEVAL_VERSION,
            "n_results": N_RESULTS,
            "semantic_candidate_limit": SEMANTIC_CANDIDATE_LIMIT,
            "lexical_candidate_limit": LEXICAL_CANDIDATE_LIMIT,
            "max_primary_distance": MAX_PRIMARY_DISTANCE,
            "max_final_sources": MAX_FINAL_SOURCES,
            "rrf_k": RRF_K,
            "semantic_weight": SEMANTIC_WEIGHT,
            "lexical_weight": LEXICAL_WEIGHT,
            "bm25_k1": BM25_K1,
            "bm25_b": BM25_B,
        },
        "dossier": {
            "target_evidence_tokens": DEFAULT_TARGET_EVIDENCE_TOKENS,
            "hard_evidence_token_limit": DEFAULT_HARD_EVIDENCE_TOKEN_LIMIT,
            "minimum_units": DEFAULT_MIN_DOSSIER_UNITS,
            "maximum_units": DEFAULT_MAX_DOSSIER_UNITS,
        },
        "authoring": {
            "input_schema": AUTHORED_RESPONSE_INPUT_SCHEMA,
            "output_schema": AUTHORED_RESPONSE_OUTPUT_SCHEMA,
            "output_schema_sha256": _authored_schema_sha256(),
            "renderer_version": AUTHORED_RESPONSE_RENDERER_VERSION,
            "renderer_sha256": hashlib.sha256(
                (
                    AUTHORED_RESPONSE_RENDERER_VERSION
                    + "\n"
                    + inspect.getsource(validate_and_render_authored_response)
                ).encode("utf-8")
            ).hexdigest(),
            **prompt,
            "requested_model": AUTHORED_RESPONSE_SETTINGS.model,
            "reasoning_effort": AUTHORED_RESPONSE_SETTINGS.reasoning_effort,
            "verbosity": AUTHORED_RESPONSE_SETTINGS.verbosity,
            "max_output_tokens": MAX_AUTHORED_RESPONSE_OUTPUT_TOKENS,
            "historiographical_lens": lens.value,
            "voice": voice.value,
            "worldview": worldview.value,
            "automatic_retries": 0,
            "attempts_per_item": 1,
            "replacements": 0,
            "provider_timeout_seconds": 20.0,
        },
        "decomposition": dict(_decomposition_identity()),
        "semantic_rubric": {
            "status": "exploratory_uncalibrated",
            "phase_order": "after_all_37_generation_and_decomposition_outcomes_are_sealed",
            "prompt_version": ITEM_RUBRIC_PROMPT_VERSION,
            "prompt_sha256": ITEM_RUBRIC_PROMPT_SHA256,
            "requested_model": JUDGE_MODEL,
            "reasoning_effort": JUDGE_SETTINGS.reasoning_effort,
            "verbosity": JUDGE_SETTINGS.verbosity,
            "formal_or_owner_adjudicated": False,
        },
        "paid_scope": {
            "provider": "OpenAI",
            "master_request_id": MASTER_REQUEST_ID,
            "shared_private_ledger": "usage.sqlite3",
            "maximum_total_cost_nano_usd": MASTER_COST_CAP_NANO_USD,
            "maximum_total_cost_usd": float(MASTER_COST_CAP_USD),
            "automatic_retries": 0,
        },
        "items": items,
        "item_count": len(items),
        "privacy": {
            "artifact_root": "gitignored_private_runtime",
            "committed_manuscript_text": False,
            "gold_visible_to_generation": False,
            "gold_visible_to_decomposition": False,
        },
    }


def _validate_original_manifest_identity(
    original: Mapping[str, object],
    current: Mapping[str, object],
) -> None:
    """Prove an existing manifest is the exact clean fe229c8 run identity."""

    if canonical_json_sha256(original) != EXPECTED_ORIGINAL_COHORT_MANIFEST_CANONICAL_SHA256:
        raise V3EvaluationError("existing cohort manifest is not the declared original manifest")
    system = original.get("system_under_test")
    worktree = original.get("working_tree")
    if not isinstance(system, Mapping) or system.get("harness_commit") != ORIGINAL_HARNESS_COMMIT:
        raise V3EvaluationError("original cohort harness commit changed")
    if (
        not isinstance(worktree, Mapping)
        or worktree.get("working_tree") != "clean"
        or worktree.get("git_commit") != ORIGINAL_HARNESS_COMMIT
        or worktree.get("dirty_fingerprint") is not None
    ):
        raise V3EvaluationError("original cohort worktree identity changed")
    normalized = deepcopy(dict(current))
    normalized_system = normalized.get("system_under_test")
    normalized_worktree = normalized.get("working_tree")
    if not isinstance(normalized_system, dict) or not isinstance(normalized_worktree, dict):
        raise V3EvaluationError("current cohort identity is malformed")
    normalized_system["harness_commit"] = ORIGINAL_HARNESS_COMMIT
    normalized_worktree["git_commit"] = ORIGINAL_HARNESS_COMMIT
    if normalized != dict(original):
        raise V3EvaluationError("current harness changed more than the sealed recovery adapter")


def _continuation_payload(*, recovery_commit: str) -> dict[str, object]:
    return {
        "schema": V3_AMBIGUITY_CONTINUATION_SCHEMA,
        "evaluation_id": EVALUATION_ID,
        "original_harness_commit": ORIGINAL_HARNESS_COMMIT,
        "recovery_harness_commit": recovery_commit,
        "original_cohort_manifest_file_sha256": (
            EXPECTED_ORIGINAL_COHORT_MANIFEST_FILE_SHA256
        ),
        "original_cohort_manifest_canonical_sha256": (
            EXPECTED_ORIGINAL_COHORT_MANIFEST_CANONICAL_SHA256
        ),
        "preservation": {
            "original_manifest_and_item_artifacts_mutated": False,
            "h002_retried": False,
            "automatic_retries": 0,
        },
        "h002_ambiguous_attempt": {
            "item_id": "H002",
            "turn_id": "H002:generation",
            "provider_boundary_attempt_count": 1,
            "usage_event_count": 0,
            "provider_response_observed": False,
            "generation_intent_file_sha256": EXPECTED_H002_GENERATION_INTENT_FILE_SHA256,
            "generation_intent_canonical_sha256": (
                EXPECTED_H002_GENERATION_INTENT_CANONICAL_SHA256
            ),
            "generation_outcome_file_sha256": EXPECTED_H002_GENERATION_OUTCOME_FILE_SHA256,
            "generation_outcome_canonical_sha256": (
                EXPECTED_H002_GENERATION_OUTCOME_CANONICAL_SHA256
            ),
        },
        "continuation_boundary": {
            "next_item_id": "H003",
            "h003_generation_intent_existed_at_reconciliation": False,
            "h003_generation_outcome_existed_at_reconciliation": False,
            "h003_usage_event_count_at_reconciliation": 0,
        },
        "cost_reservation": {
            "owner_authorized_cap_nano_usd": MASTER_COST_CAP_NANO_USD,
            "ambiguous_h002_projected_worst_case_reserved_nano_usd": (
                AMBIGUOUS_H002_RESERVED_NANO_USD
            ),
            "effective_tracked_ceiling_nano_usd": (
                RECOVERY_EFFECTIVE_TRACKED_CAP_NANO_USD
            ),
            "reservation_method": (
                "exact offline projected worst-case for the submitted H002 provider request"
            ),
        },
    }


def _validate_h002_reserved_state(paths: V3Paths) -> None:
    intent_path = _item_dir(paths, "H002") / "generation-intent.json"
    outcome_path = _item_dir(paths, "H002") / "generation.json"
    for path, file_hash, canonical_hash, label in (
        (
            paths.cohort_manifest,
            EXPECTED_ORIGINAL_COHORT_MANIFEST_FILE_SHA256,
            EXPECTED_ORIGINAL_COHORT_MANIFEST_CANONICAL_SHA256,
            "original cohort manifest",
        ),
        (
            intent_path,
            EXPECTED_H002_GENERATION_INTENT_FILE_SHA256,
            EXPECTED_H002_GENERATION_INTENT_CANONICAL_SHA256,
            "H002 generation intent",
        ),
        (
            outcome_path,
            EXPECTED_H002_GENERATION_OUTCOME_FILE_SHA256,
            EXPECTED_H002_GENERATION_OUTCOME_CANONICAL_SHA256,
            "H002 generation outcome",
        ),
    ):
        if not path.is_file() or sha256_file(path) != file_hash:
            raise V3EvaluationError(f"{label} file hash changed")
        if canonical_json_sha256(read_json_object(path)) != canonical_hash:
            raise V3EvaluationError(f"{label} canonical hash changed")
    intent = read_json_object(intent_path)
    outcome = read_json_object(outcome_path)
    if (
        intent.get("item_id") != "H002"
        or intent.get("attempt_count") != 1
        or outcome.get("provider_attempt_count") != 1
        or outcome.get("status") != "technical_failure"
        or outcome.get("delivered_answer_status") != "essential_fallback"
    ):
        raise V3EvaluationError("H002 is not the exact reserved zero-event outcome")
    provider = outcome.get("provider")
    if not isinstance(provider, Mapping) or provider.get("response_id") is not None:
        raise V3EvaluationError("H002 unexpectedly has a provider response")
    evidence = _turn_operation_evidence(
        paths,
        turn_id="H002:generation",
        expected_operation="answer_generation",
    )
    if evidence.get("event_count") != 0:
        raise V3EvaluationError("H002 unexpectedly has recorded usage")


def validate_ambiguity_continuation(paths: V3Paths, *, recovery_commit: str) -> None:
    state = _ambiguity_chain_state(paths)
    if not state["reservations"]:
        raise V3EvaluationError("no zero-event ambiguity has been reconciled")
    if state["tail_recovery_harness_commit"] != recovery_commit:
        raise V3EvaluationError("ambiguity continuation is not bound to the current harness")


def validate_terminal_closure_continuation(
    paths: V3Paths,
    *,
    base_dir: Path,
    closure_commit: str,
) -> None:
    """Allow only terminal closure from a clean descendant of the sealed tail."""

    state = _ambiguity_chain_state(paths)
    if not state["reservations"]:
        raise V3EvaluationError("no zero-event ambiguity has been reconciled")
    tail_commit = _required_string(state, "tail_recovery_harness_commit")
    if tail_commit == closure_commit:
        return
    if not _git_is_ancestor(
        base_dir,
        ancestor=tail_commit,
        descendant=closure_commit,
    ):
        raise V3EvaluationError(
            "terminal closure harness is not a descendant of the ambiguity tail"
        )


def _legacy_h002_reservation(paths: V3Paths) -> dict[str, object] | None:
    if not paths.ambiguity_continuation.exists():
        return None
    if sha256_file(paths.ambiguity_continuation) != EXPECTED_H002_CONTINUATION_FILE_SHA256:
        raise V3EvaluationError("legacy H002 continuation file hash changed")
    payload = read_json_object(paths.ambiguity_continuation)
    if canonical_json_sha256(payload) != EXPECTED_H002_CONTINUATION_CANONICAL_SHA256:
        raise V3EvaluationError("legacy H002 continuation canonical hash changed")
    if payload != _continuation_payload(recovery_commit=H002_RECOVERY_HARNESS_COMMIT):
        raise V3EvaluationError("legacy H002 continuation payload changed")
    _validate_h002_reserved_state(paths)
    return {
        "sequence": 0,
        "item_id": "H002",
        "turn_id": "H002:generation",
        "phase": "generation",
        "operation": "answer_generation",
        "projected_worst_case_reserved_nano_usd": AMBIGUOUS_H002_RESERVED_NANO_USD,
        "cumulative_reserved_nano_usd": AMBIGUOUS_H002_RESERVED_NANO_USD,
        "effective_tracked_ceiling_nano_usd": RECOVERY_EFFECTIVE_TRACKED_CAP_NANO_USD,
        "recovery_harness_commit": H002_RECOVERY_HARNESS_COMMIT,
        "continuation_file": paths.ambiguity_continuation.name,
        "continuation_file_sha256": EXPECTED_H002_CONTINUATION_FILE_SHA256,
    }


def _ambiguity_entry_files(paths: V3Paths) -> list[Path]:
    if not paths.ambiguity_entries.exists():
        return []
    return sorted(path for path in paths.ambiguity_entries.glob("*.json") if path.is_file())


def _phase_artifact_paths(paths: V3Paths, *, item_id: str, phase: str) -> tuple[Path, Path]:
    root = _item_dir(paths, item_id)
    if phase == "generation":
        return root / "generation-intent.json", root / "generation.json"
    if phase == "decomposition":
        return root / "decomposition-intent.json", root / "decomposition.json"
    if phase == "rubric":
        return root / "rubric-intent.json", root / "rubric.json"
    raise V3EvaluationError(f"unknown provider phase: {phase}")


def _phase_operation(phase: str) -> str:
    if phase == "generation":
        return "answer_generation"
    if phase == "decomposition":
        return str(_decomposition_identity()["operation"])
    if phase == "rubric":
        return "eval_item_rubric"
    raise V3EvaluationError(f"unknown provider phase: {phase}")


def _ambiguity_declaration(turn_id: str) -> Mapping[str, object] | None:
    declared = AMBIGUITY_RECOVERY_DECLARATIONS.get(turn_id)
    if declared is not None:
        return declared
    item_id, separator, phase = turn_id.partition(":")
    if separator and phase == "generation":
        return AMBIGUITY_RECOVERY_DECLARATIONS.get(item_id)
    return None


def _validate_reserved_zero_event(
    paths: V3Paths,
    *,
    item_id: str,
    phase: str,
    operation: str,
    intent_file_sha256: str,
    intent_canonical_sha256: str,
    outcome_file_sha256: str,
    outcome_canonical_sha256: str,
) -> None:
    turn_id = f"{item_id}:{phase}"
    intent_path, outcome_path = _phase_artifact_paths(
        paths,
        item_id=item_id,
        phase=phase,
    )
    for path, file_hash, canonical_hash, label in (
        (intent_path, intent_file_sha256, intent_canonical_sha256, "intent"),
        (outcome_path, outcome_file_sha256, outcome_canonical_sha256, "outcome"),
    ):
        if not path.is_file() or sha256_file(path) != file_hash:
            raise V3EvaluationError(f"{item_id} reserved {label} file hash changed")
        if canonical_json_sha256(read_json_object(path)) != canonical_hash:
            raise V3EvaluationError(f"{item_id} reserved {label} canonical hash changed")
    intent = read_json_object(intent_path)
    outcome = read_json_object(outcome_path)
    if (
        intent.get("item_id") != item_id
        or intent.get("attempt_count") != 1
        or outcome.get("item_id") != item_id
        or outcome.get("attempt_count") != 1
        or outcome.get("provider_attempt_count") != 1
        or outcome.get("status") != "technical_failure"
        or outcome.get("intent_sha256") != canonical_json_sha256(intent)
        or outcome.get("automatic_retries") != 0
    ):
        raise V3EvaluationError(f"{turn_id} is not an exact zero-event outcome")
    provider = outcome.get("provider")
    evidence = outcome.get("operation_evidence")
    if phase == "generation":
        no_response = bool(
            isinstance(provider, Mapping)
            and provider.get("response_id") is None
            and outcome.get("delivered_answer_status") == "essential_fallback"
        )
    else:
        no_response = provider is None or bool(
            isinstance(provider, Mapping) and provider.get("id") is None
        )
    if (
        not no_response
        or not isinstance(evidence, Mapping)
        or evidence.get("turn_id") != turn_id
        or evidence.get("event_count") != 0
        or evidence.get("scope_valid") is not True
        or evidence.get("operations_valid") is not True
    ):
        raise V3EvaluationError(f"{turn_id} zero-event provider evidence changed")
    if phase == "decomposition" and (
        "claims" in outcome or "claim_count" in outcome
    ):
        raise V3EvaluationError(f"{turn_id} unexpectedly contains scored claims")
    if phase == "rubric" and ("verdict" in outcome or "coverage" in outcome):
        raise V3EvaluationError(f"{turn_id} unexpectedly contains rubric scoring")
    current = _turn_operation_evidence(
        paths,
        turn_id=turn_id,
        expected_operation=operation,
    )
    if current.get("event_count") != 0 or current != evidence:
        raise V3EvaluationError(f"{turn_id} unexpectedly has recorded provider usage")


def _ambiguity_chain_state(paths: V3Paths) -> dict[str, object]:
    reservations: list[dict[str, object]] = []
    legacy = _legacy_h002_reservation(paths)
    if legacy is None:
        if _ambiguity_entry_files(paths):
            raise V3EvaluationError("ambiguity chain has no immutable H002 anchor")
        return {
            "reservations": [],
            "cumulative_reserved_nano_usd": 0,
            "effective_tracked_ceiling_nano_usd": MASTER_COST_CAP_NANO_USD,
            "tail_recovery_harness_commit": ORIGINAL_HARNESS_COMMIT,
            "tail_file_sha256": None,
        }
    reservations.append(legacy)
    cumulative = AMBIGUOUS_H002_RESERVED_NANO_USD
    previous_file = paths.ambiguity_continuation.name
    previous_hash = EXPECTED_H002_CONTINUATION_FILE_SHA256
    previous_recovery_commit = H002_RECOVERY_HARNESS_COMMIT
    seen = {"H002:generation"}
    for expected_sequence, path in enumerate(_ambiguity_entry_files(paths), start=1):
        entry = read_json_object(path)
        expected_name_prefix = f"{expected_sequence:04d}-"
        if not path.name.startswith(expected_name_prefix):
            raise V3EvaluationError("ambiguity continuation sequence is not contiguous")
        item_id = _required_string(entry, "item_id")
        turn_id = _required_string(entry, "turn_id")
        turn_item_id, separator, phase = turn_id.partition(":")
        if not separator or turn_item_id != item_id:
            raise V3EvaluationError(f"ambiguity continuation turn changed: {path.name}")
        legacy_generation_entry = "phase" not in entry
        expected_name = (
            f"{expected_sequence:04d}-{item_id}.json"
            if legacy_generation_entry
            else f"{expected_sequence:04d}-{item_id}-{phase}.json"
        )
        if path.name != expected_name:
            raise V3EvaluationError("ambiguity continuation filename changed")
        operation = _phase_operation(phase)
        projected = entry.get("projected_worst_case_reserved_nano_usd")
        if (
            entry.get("schema") != V3_AMBIGUITY_CONTINUATION_ENTRY_SCHEMA
            or entry.get("evaluation_id") != EVALUATION_ID
            or entry.get("sequence") != expected_sequence
            or turn_id in seen
            or (legacy_generation_entry and phase != "generation")
            or (not legacy_generation_entry and entry.get("phase") != phase)
            or (not legacy_generation_entry and entry.get("operation") != operation)
            or entry.get("previous_continuation_file") != previous_file
            or entry.get("previous_continuation_file_sha256") != previous_hash
            or entry.get("previous_recovery_harness_commit") != previous_recovery_commit
            or not isinstance(projected, int)
            or isinstance(projected, bool)
            or projected <= 0
        ):
            raise V3EvaluationError(f"ambiguity continuation entry changed: {path.name}")
        cumulative += projected
        if cumulative > MASTER_COST_CAP_NANO_USD:
            raise V3EvaluationError("cumulative ambiguity reserve exceeds owner authorization")
        if (
            entry.get("cumulative_reserved_nano_usd") != cumulative
            or entry.get("effective_tracked_ceiling_nano_usd")
            != MASTER_COST_CAP_NANO_USD - cumulative
            or entry.get("provider_boundary_attempt_count") != 1
            or entry.get("provider_response_observed") is not False
            or entry.get("usage_event_count") != 0
            or entry.get("retried") is not False
            or entry.get("automatic_retries") != 0
            or entry.get("projection_method")
            != "costs.projected_provider_operation_cost_nano_usd"
            or entry.get("provider_kind") != "responses"
            or not isinstance(entry.get("request_binding"), Mapping)
            or entry.get("request_binding_sha256")
            != canonical_json_sha256(entry.get("request_binding"))
        ):
            raise V3EvaluationError(f"ambiguity reserve accounting changed: {path.name}")
        if legacy_generation_entry:
            if (
                entry.get("later_generation_attempt_artifact_count") != 0
                or entry.get("later_generation_usage_event_count") != 0
                or not isinstance(entry.get("later_generation_item_ids_sha256"), str)
            ):
                raise V3EvaluationError(f"ambiguity boundary changed: {path.name}")
        elif (
            entry.get("later_phase_attempt_artifact_count") != 0
            or entry.get("later_phase_usage_event_count") != 0
            or not isinstance(entry.get("later_phase_turn_ids_sha256"), str)
        ):
            raise V3EvaluationError(f"ambiguity boundary changed: {path.name}")
        declaration = _ambiguity_declaration(turn_id)
        if declaration is None:
            raise V3EvaluationError(
                f"ambiguity continuation has no committed declaration: {turn_id}"
            )
        declared_entry = {key: entry.get(key) for key in declaration}
        if declared_entry != dict(declaration):
            raise V3EvaluationError(
                f"ambiguity continuation differs from committed declaration: {turn_id}"
            )
        if legacy_generation_entry:
            intent_file_sha256 = _required_string(
                entry,
                "generation_intent_file_sha256",
            )
            intent_canonical_sha256 = _required_string(
                entry,
                "generation_intent_canonical_sha256",
            )
            outcome_file_sha256 = _required_string(
                entry,
                "generation_outcome_file_sha256",
            )
            outcome_canonical_sha256 = _required_string(
                entry,
                "generation_outcome_canonical_sha256",
            )
        else:
            intent_file_sha256 = _required_string(entry, "intent_file_sha256")
            intent_canonical_sha256 = _required_string(entry, "intent_canonical_sha256")
            outcome_file_sha256 = _required_string(entry, "outcome_file_sha256")
            outcome_canonical_sha256 = _required_string(
                entry,
                "outcome_canonical_sha256",
            )
        _validate_reserved_zero_event(
            paths,
            item_id=item_id,
            phase=phase,
            operation=operation,
            intent_file_sha256=intent_file_sha256,
            intent_canonical_sha256=intent_canonical_sha256,
            outcome_file_sha256=outcome_file_sha256,
            outcome_canonical_sha256=outcome_canonical_sha256,
        )
        raw_next_item_id = entry.get("next_item_id")
        if raw_next_item_id is not None and (
            not isinstance(raw_next_item_id, str) or not raw_next_item_id.strip()
        ):
            raise V3EvaluationError(f"ambiguity next-item boundary changed: {path.name}")
        next_item_id = raw_next_item_id
        next_turn_id = entry.get("next_turn_id", None)
        if legacy_generation_entry:
            next_turn_id = (
                f"{next_item_id}:generation" if next_item_id is not None else None
            )
        elif next_turn_id != (
            f"{next_item_id}:{phase}" if next_item_id is not None else None
        ):
            raise V3EvaluationError(f"ambiguity next-turn boundary changed: {path.name}")
        next_intent: Path | None = None
        next_outcome: Path | None = None
        if next_item_id is not None:
            next_intent, next_outcome = _phase_artifact_paths(
                paths,
                item_id=next_item_id,
                phase=phase,
            )
        if (
            not legacy_generation_entry
            and entry.get("next_item_unattempted_at_reconciliation") is not True
        ):
            raise V3EvaluationError(f"ambiguity continuation boundary changed: {path.name}")
        seen.add(turn_id)
        previous_file = f"{paths.ambiguity_entries.name}/{path.name}"
        previous_hash = sha256_file(path)
        previous_recovery_commit = _required_string(entry, "recovery_harness_commit")
        reservations.append(
            {
                "sequence": expected_sequence,
                "item_id": item_id,
                "turn_id": turn_id,
                "phase": phase,
                "operation": operation,
                "projected_worst_case_reserved_nano_usd": projected,
                "cumulative_reserved_nano_usd": cumulative,
                "effective_tracked_ceiling_nano_usd": MASTER_COST_CAP_NANO_USD - cumulative,
                "recovery_harness_commit": previous_recovery_commit,
                "continuation_file": previous_file,
                "continuation_file_sha256": previous_hash,
                "next_item_id": next_item_id,
                "next_turn_id": next_turn_id,
                "next_item_currently_attempted": bool(
                    next_intent is not None
                    and next_outcome is not None
                    and (
                        next_intent.exists()
                        or next_outcome.exists()
                        or _turn_operation_evidence(
                            paths,
                            turn_id=str(next_turn_id),
                            expected_operation=operation,
                        ).get("event_count")
                        != 0
                    )
                ),
            }
        )
    return {
        "reservations": reservations,
        "cumulative_reserved_nano_usd": cumulative,
        "effective_tracked_ceiling_nano_usd": MASTER_COST_CAP_NANO_USD - cumulative,
        "tail_recovery_harness_commit": previous_recovery_commit,
        "tail_file_sha256": previous_hash,
        "tail_file": previous_file,
    }


def _reserved_zero_event_is_valid(
    paths: V3Paths,
    *,
    item_id: str,
    phase: str = "generation",
    terminal_closure_base_dir: Path | None = None,
    terminal_closure_commit: str | None = None,
) -> bool:
    if terminal_closure_base_dir is not None or terminal_closure_commit is not None:
        if terminal_closure_base_dir is None or terminal_closure_commit is None:
            raise V3EvaluationError("terminal closure validation context is incomplete")
        validate_terminal_closure_continuation(
            paths,
            base_dir=terminal_closure_base_dir,
            closure_commit=terminal_closure_commit,
        )
    else:
        recovery_commit = _git_commit(REPOSITORY_ROOT)
        validate_ambiguity_continuation(paths, recovery_commit=recovery_commit)
    state = _ambiguity_chain_state(paths)
    turn_id = f"{item_id}:{phase}"
    return turn_id in {
        str(value["turn_id"])
        for value in state["reservations"]
        if isinstance(value, Mapping)
    }


def _professional_request_projection(
    cohort: PreparedV3Cohort,
    *,
    item: Mapping[str, object],
    sealed_outcome: Mapping[str, object],
) -> dict[str, object]:
    """Rebuild and price the exact deterministic request that reached the boundary."""

    item_id = _required_string(item, "id")
    question = _required_string(item, "question")
    vector = cohort.embeddings.get(item_id)
    if vector is None:
        raise V3EvaluationError(f"cached embedding is missing for {item_id}")
    _, retrieval_outcome, _ = retrieve_with_cached_embedding(
        question=question,
        embedding=vector,
        collection=cohort.collection,
        chunks=cohort.chunks,
        corpus_trace=cohort.corpus_trace,
        profile_k=False,
    )
    dossier = build_retrieval_dossier(
        question,
        list(retrieval_outcome.final_chunks),
        retrieval_query=question,
    )
    sealed_dossier = sealed_outcome.get("dossier")
    if not isinstance(sealed_dossier, Mapping):
        raise V3EvaluationError(f"{item_id} sealed dossier is missing")
    projected_units = [
        {
            "unit_id": unit.unit_id,
            "chunk_id": unit.chunk_id,
            "source_numbers": list(unit.source.source_numbers),
            "text_scope": unit.text_scope,
            "text": unit.text,
            "text_sha256": hashlib.sha256(unit.text.encode("utf-8")).hexdigest(),
        }
        for unit in dossier.units
    ]
    if (
        sealed_dossier.get("dossier_id") != dossier.dossier_id
        or sealed_dossier.get("model_visible_units") != projected_units
        or sealed_dossier.get("diagnostics") != dossier.diagnostics
    ):
        raise V3EvaluationError(f"{item_id} exact provider request cannot be reproduced")
    resolved_turn = ResolvedTurn(
        standalone_question=question,
        trusted_user_texts=(question,),
    )
    lens, voice, worldview = settings_for_archivist_mode(ArchivistMode.PROFESSIONAL)
    instructions = build_authored_response_instructions(
        ArchivistMode.PROFESSIONAL,
        historiographical_lens=lens,
        voice=voice,
        worldview=worldview,
    )
    request_input = build_authored_response_input(
        question=question,
        resolved_turn=resolved_turn,
        dossier=dossier,
        mode=ArchivistMode.PROFESSIONAL,
    )
    request = {
        "instructions": instructions,
        "input": request_input,
        "text_format": AuthoredResponse,
        "max_output_tokens": MAX_AUTHORED_RESPONSE_OUTPUT_TOKENS,
        **AUTHORED_RESPONSE_SETTINGS.responses_create_kwargs(),
    }
    projected = projected_provider_operation_cost_nano_usd(
        provider_kind="responses",
        request=request,
    )
    serialized_request = json.dumps(
        _request_json_value(request),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    input_token_upper_bound = (
        len(serialized_request) + PROVIDER_REQUEST_TOKEN_OVERHEAD_UPPER_BOUND
    )
    request_binding = {
        "model": AUTHORED_RESPONSE_SETTINGS.model,
        "reasoning_effort": AUTHORED_RESPONSE_SETTINGS.reasoning_effort,
        "verbosity": AUTHORED_RESPONSE_SETTINGS.verbosity,
        "max_output_tokens": MAX_AUTHORED_RESPONSE_OUTPUT_TOKENS,
        "instructions_sha256": hashlib.sha256(instructions.encode("utf-8")).hexdigest(),
        "input_sha256": hashlib.sha256(request_input.encode("utf-8")).hexdigest(),
        "structured_output_schema_sha256": _authored_schema_sha256(),
        "dossier_id": dossier.dossier_id,
    }
    return {
        "projected_worst_case_reserved_nano_usd": projected,
        "projection_method": "costs.projected_provider_operation_cost_nano_usd",
        "provider_kind": "responses",
        "request_binding": request_binding,
        "request_binding_sha256": canonical_json_sha256(request_binding),
        "provider_request_shape_sha256": hashlib.sha256(serialized_request).hexdigest(),
        "provider_request_serialized_bytes": len(serialized_request),
        "provider_request_token_overhead_upper_bound": (
            PROVIDER_REQUEST_TOKEN_OVERHEAD_UPPER_BOUND
        ),
        "provider_input_token_upper_bound": input_token_upper_bound,
        "max_output_tokens": MAX_AUTHORED_RESPONSE_OUTPUT_TOKENS,
    }


def _project_provider_request(
    *,
    request: Mapping[str, object],
    request_binding: Mapping[str, object],
) -> dict[str, object]:
    projected = projected_provider_operation_cost_nano_usd(
        provider_kind="responses",
        request=request,
    )
    serialized_request = json.dumps(
        _request_json_value(request),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    input_token_upper_bound = (
        len(serialized_request) + PROVIDER_REQUEST_TOKEN_OVERHEAD_UPPER_BOUND
    )
    return {
        "projected_worst_case_reserved_nano_usd": projected,
        "projection_method": "costs.projected_provider_operation_cost_nano_usd",
        "provider_kind": "responses",
        "request_binding": dict(request_binding),
        "request_binding_sha256": canonical_json_sha256(request_binding),
        "provider_request_shape_sha256": hashlib.sha256(serialized_request).hexdigest(),
        "provider_request_serialized_bytes": len(serialized_request),
        "provider_request_token_overhead_upper_bound": (
            PROVIDER_REQUEST_TOKEN_OVERHEAD_UPPER_BOUND
        ),
        "provider_input_token_upper_bound": input_token_upper_bound,
        "max_output_tokens": int(request["max_output_tokens"]),
    }


def _decomposition_request_projection(
    cohort: PreparedV3Cohort,
    *,
    item: Mapping[str, object],
) -> dict[str, object]:
    from archivist.evaluation.evaluation_decomposition_v2 import (
        ClaimTextDecomposition,
        DECOMPOSITION_MAX_OUTPUT_TOKENS,
        DECOMPOSITION_OPERATION,
        DECOMPOSITION_OUTPUT_SCHEMA_SHA256,
        DECOMPOSITION_PROMPT,
        DECOMPOSITION_SETTINGS,
        build_decomposition_input,
        serialize_decomposition_input,
    )

    item_id = _required_string(item, "id")
    generated = read_json_object(_item_dir(cohort.paths, item_id) / "generation.json")
    answer = _required_string(generated, "answer")
    answer_sha256 = hashlib.sha256(answer.encode("utf-8")).hexdigest()
    if generated.get("answer_sha256") != answer_sha256:
        raise V3EvaluationError(f"{item_id} generated answer binding changed")
    request_input = serialize_decomposition_input(
        build_decomposition_input(answer=answer)
    )
    request = {
        "instructions": DECOMPOSITION_PROMPT,
        "input": request_input,
        "text_format": ClaimTextDecomposition,
        "max_output_tokens": DECOMPOSITION_MAX_OUTPUT_TOKENS,
        **DECOMPOSITION_SETTINGS.responses_create_kwargs(),
    }
    binding = {
        "phase": "decomposition",
        "operation": DECOMPOSITION_OPERATION,
        "model": DECOMPOSITION_SETTINGS.model,
        "reasoning_effort": DECOMPOSITION_SETTINGS.reasoning_effort,
        "verbosity": DECOMPOSITION_SETTINGS.verbosity,
        "max_output_tokens": DECOMPOSITION_MAX_OUTPUT_TOKENS,
        "instructions_sha256": hashlib.sha256(
            DECOMPOSITION_PROMPT.encode("utf-8")
        ).hexdigest(),
        "input_sha256": hashlib.sha256(request_input.encode("utf-8")).hexdigest(),
        "structured_output_schema_sha256": DECOMPOSITION_OUTPUT_SCHEMA_SHA256,
        "answer_sha256": answer_sha256,
    }
    return _project_provider_request(request=request, request_binding=binding)


def _rubric_request_projection(
    cohort: PreparedV3Cohort,
    *,
    item: Mapping[str, object],
) -> dict[str, object]:
    from archivist.evaluation.evaluation_decomposition_v2 import RUBRIC_MAX_OUTPUT_TOKENS
    from archivist.evaluation.evaluation_judge import (
        ITEM_RUBRIC_PROMPT,
        AtomicClaim,
        ClaimDecomposition,
        ItemRubricVerdict,
    )

    item_id = _required_string(item, "id")
    generated = read_json_object(_item_dir(cohort.paths, item_id) / "generation.json")
    decomposition = read_json_object(
        _item_dir(cohort.paths, item_id) / "decomposition.json"
    )
    if decomposition.get("status") != "valid":
        raise V3EvaluationError(f"{item_id} rubric had no provider-boundary request")
    claims = ClaimDecomposition(
        claims=[AtomicClaim.model_validate(value) for value in decomposition["claims"]]
    )
    rubric = build_item_rubric_input(
        question=_required_string(item, "question"),
        gold_item=item,
    )
    payload = {
        "answer": _required_string(generated, "answer"),
        "answer_claims": [
            {"claim_id": claim.claim_id, "text": claim.text}
            for claim in claims.claims
        ],
        "rubric": rubric.model_dump(mode="json"),
    }
    request_input = json.dumps(
        payload,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    request = {
        "instructions": ITEM_RUBRIC_PROMPT,
        "input": request_input,
        "text_format": ItemRubricVerdict,
        "max_output_tokens": RUBRIC_MAX_OUTPUT_TOKENS,
        **JUDGE_SETTINGS.responses_create_kwargs(),
    }
    binding = {
        "phase": "rubric",
        "operation": "eval_item_rubric",
        "model": JUDGE_SETTINGS.model,
        "reasoning_effort": JUDGE_SETTINGS.reasoning_effort,
        "verbosity": JUDGE_SETTINGS.verbosity,
        "max_output_tokens": RUBRIC_MAX_OUTPUT_TOKENS,
        "instructions_sha256": hashlib.sha256(
            ITEM_RUBRIC_PROMPT.encode("utf-8")
        ).hexdigest(),
        "input_sha256": hashlib.sha256(request_input.encode("utf-8")).hexdigest(),
        "structured_output_schema_sha256": canonical_json_sha256(
            ItemRubricVerdict.model_json_schema()
        ),
        "answer_sha256": generated["answer_sha256"],
        "decomposition_sha256": canonical_json_sha256(decomposition),
    }
    return _project_provider_request(request=request, request_binding=binding)


def _provider_phase_request_projection(
    cohort: PreparedV3Cohort,
    *,
    item: Mapping[str, object],
    phase: str,
    sealed_outcome: Mapping[str, object],
) -> dict[str, object]:
    if phase == "generation":
        return _professional_request_projection(
            cohort,
            item=item,
            sealed_outcome=sealed_outcome,
        )
    if phase == "decomposition":
        return _decomposition_request_projection(cohort, item=item)
    if phase == "rubric":
        return _rubric_request_projection(cohort, item=item)
    raise V3EvaluationError(f"unknown provider phase: {phase}")


def _is_exact_unreserved_zero_event(
    paths: V3Paths,
    *,
    item_id: str,
    phase: str,
    operation: str,
    outcome: Mapping[str, object],
) -> bool:
    provider = outcome.get("provider")
    evidence = outcome.get("operation_evidence")
    if phase == "generation":
        no_response = bool(
            isinstance(provider, Mapping)
            and provider.get("response_id") is None
            and outcome.get("delivered_answer_status") == "essential_fallback"
        )
    else:
        no_response = provider is None or bool(
            isinstance(provider, Mapping) and provider.get("id") is None
        )
    return bool(
        outcome.get("item_id") == item_id
        and outcome.get("provider_attempt_count") == 1
        and outcome.get("status") == "technical_failure"
        and outcome.get("automatic_retries") == 0
        and no_response
        and isinstance(evidence, Mapping)
        and evidence.get("event_count") == 0
        and evidence
        == _turn_operation_evidence(
            paths,
            turn_id=f"{item_id}:{phase}",
            expected_operation=operation,
        )
    )


def _phase_expected_intent(
    cohort: PreparedV3Cohort,
    *,
    item: Mapping[str, object],
    phase: str,
) -> dict[str, object]:
    item_id = _required_string(item, "id")
    if phase == "generation":
        return {
            **_generation_intent(item, cohort.manifest),
            "instrument_freeze_sha256": sha256_file(cohort.paths.instrument_freeze),
        }
    generated = read_json_object(_item_dir(cohort.paths, item_id) / "generation.json")
    if phase == "decomposition":
        return {
            "schema": V3_DECOMPOSITION_INTENT_SCHEMA,
            "evaluation_id": EVALUATION_ID,
            "item_id": item_id,
            "answer_sha256": generated["answer_sha256"],
            "instrument": dict(_decomposition_identity()),
            "instrument_freeze_sha256": sha256_file(cohort.paths.instrument_freeze),
            "input_boundary": "answer_only_no_gold_no_source_text",
            "attempt_count": 1,
            "automatic_retries": 0,
            "master_request_id": MASTER_REQUEST_ID,
        }
    if phase == "rubric":
        decomposition = read_json_object(
            _item_dir(cohort.paths, item_id) / "decomposition.json"
        )
        return {
            "schema": V3_RUBRIC_INTENT_SCHEMA,
            "evaluation_id": EVALUATION_ID,
            "item_id": item_id,
            "answer_sha256": generated["answer_sha256"],
            "decomposition_sha256": canonical_json_sha256(decomposition),
            "measurement_status": "exploratory_uncalibrated",
            "phase_precondition": (
                "all_37_generation_and_decomposition_outcomes_sealed"
            ),
            "attempt_count": 1 if decomposition.get("status") == "valid" else 0,
            "automatic_retries": 0,
            "master_request_id": MASTER_REQUEST_ID,
        }
    raise V3EvaluationError(f"unknown provider phase: {phase}")


def _validate_phase_pair(
    cohort: PreparedV3Cohort,
    *,
    item: Mapping[str, object],
    phase: str,
    intent: Mapping[str, object],
) -> None:
    item_id = _required_string(item, "id")
    if phase == "generation":
        _validate_generation_pair(cohort, item=item, intent=intent)
        return
    if phase == "decomposition":
        _validate_decomposition_pair(
            cohort.paths,
            item_id=item_id,
            intent=intent,
            development=False,
        )
        return
    if phase == "rubric":
        _validate_rubric_pair(cohort, item=item, intent=intent)
        return
    raise V3EvaluationError(f"unknown provider phase: {phase}")


def reconcile_provider_ambiguity(
    cohort: PreparedV3Cohort,
    *,
    base_dir: Path,
) -> dict[str, object]:
    """Append one phase-aware hash-bound reserve without retrying that turn."""

    require_diagnostic_cohort_open(cohort.paths)

    recovery_commit = _git_commit(base_dir)
    state = _ambiguity_chain_state(cohort.paths)
    previous_recovery_commit = str(state["tail_recovery_harness_commit"])
    if recovery_commit == previous_recovery_commit:
        raise V3EvaluationError("each ambiguity reconciliation requires a new clean commit")
    if not _git_is_ancestor(
        base_dir,
        ancestor=previous_recovery_commit,
        descendant=recovery_commit,
    ):
        raise V3EvaluationError("recovery commit does not descend from the prior continuation")
    reserved_turn_ids = {
        str(value["turn_id"])
        for value in state["reservations"]
        if isinstance(value, Mapping)
    }
    phases = ("generation", "decomposition", "rubric")
    candidate: tuple[
        str,
        int,
        Mapping[str, object],
        Mapping[str, object],
        Mapping[str, object],
    ] | None = None
    for phase in phases:
        phase_incomplete = False
        operation = _phase_operation(phase)
        for index, item in enumerate(cohort.items):
            item_id = _required_string(item, "id")
            turn_id = f"{item_id}:{phase}"
            intent_path, outcome_path = _phase_artifact_paths(
                cohort.paths,
                item_id=item_id,
                phase=phase,
            )
            if turn_id in reserved_turn_ids:
                continue
            if not outcome_path.exists():
                if intent_path.exists():
                    raise V3EvaluationError(
                        f"{turn_id} has an intent without a sealed ambiguity outcome"
                    )
                phase_incomplete = True
                break
            intent = _phase_expected_intent(cohort, item=item, phase=phase)
            outcome = read_json_object(outcome_path)
            if _is_exact_unreserved_zero_event(
                cohort.paths,
                item_id=item_id,
                phase=phase,
                operation=operation,
                outcome=outcome,
            ):
                candidate = (phase, index, item, intent, outcome)
                break
            _validate_phase_pair(
                cohort,
                item=item,
                phase=phase,
                intent=intent,
            )
        if candidate is not None or phase_incomplete:
            break
    if candidate is None:
        raise V3EvaluationError("no unreconciled exact zero-event provider outcome exists")
    phase, index, item, intent, outcome = candidate
    item_id = _required_string(item, "id")
    turn_id = f"{item_id}:{phase}"
    operation = _phase_operation(phase)
    later_ids = [
        _required_string(value, "id") for value in cohort.items[index + 1 :]
    ]
    later_turn_ids = [f"{later_id}:{phase}" for later_id in later_ids]
    for later_id, later_turn_id in zip(later_ids, later_turn_ids, strict=True):
        later_intent, later_outcome = _phase_artifact_paths(
            cohort.paths,
            item_id=later_id,
            phase=phase,
        )
        later_evidence = _turn_operation_evidence(
            cohort.paths,
            turn_id=later_turn_id,
            expected_operation=operation,
        )
        if (
            later_intent.exists()
            or later_outcome.exists()
            or later_evidence.get("event_count") != 0
        ):
            raise V3EvaluationError(
                f"{later_turn_id} was attempted after unreconciled {turn_id} ambiguity"
            )
    phase_index = phases.index(phase)
    for future_phase in phases[phase_index + 1 :]:
        future_operation = _phase_operation(future_phase)
        for future_item in cohort.items:
            future_item_id = _required_string(future_item, "id")
            future_turn_id = f"{future_item_id}:{future_phase}"
            future_intent, future_outcome = _phase_artifact_paths(
                cohort.paths,
                item_id=future_item_id,
                phase=future_phase,
            )
            if (
                future_intent.exists()
                or future_outcome.exists()
                or _turn_operation_evidence(
                    cohort.paths,
                    turn_id=future_turn_id,
                    expected_operation=future_operation,
                ).get("event_count")
                != 0
            ):
                raise V3EvaluationError(
                    f"{future_turn_id} was attempted after unreconciled {turn_id} ambiguity"
                )
    intent_path, outcome_path = _phase_artifact_paths(
        cohort.paths,
        item_id=item_id,
        phase=phase,
    )
    sealed_intent = read_json_object(intent_path)
    if sealed_intent != dict(intent):
        raise V3EvaluationError(f"{turn_id} ambiguity intent changed")
    if outcome.get("intent_sha256") != canonical_json_sha256(intent):
        raise V3EvaluationError(f"{turn_id} ambiguity intent binding changed")
    projection = _provider_phase_request_projection(
        cohort,
        item=item,
        phase=phase,
        sealed_outcome=outcome,
    )
    declaration = _ambiguity_declaration(turn_id)
    if declaration is None:
        raise V3EvaluationError(
            f"{turn_id} requires a committed ambiguity recovery declaration"
        )
    sequence = len(state["reservations"])
    next_item_id = later_ids[0] if later_ids else None
    next_turn_id = later_turn_ids[0] if later_turn_ids else None
    declared_projection = {
        key: projection.get(key)
        for key in (
            "provider_request_shape_sha256",
            "provider_request_serialized_bytes",
            "provider_request_token_overhead_upper_bound",
            "provider_input_token_upper_bound",
            "max_output_tokens",
            "projected_worst_case_reserved_nano_usd",
            "request_binding_sha256",
        )
    }
    legacy_generation_declaration = "generation_intent_file_sha256" in declaration
    if legacy_generation_declaration:
        declared_artifacts = {
            "sequence": sequence,
            "turn_id": turn_id,
            "previous_recovery_harness_commit": previous_recovery_commit,
            "previous_continuation_file": state["tail_file"],
            "generation_intent_file_sha256": sha256_file(intent_path),
            "generation_intent_canonical_sha256": canonical_json_sha256(intent),
            "generation_outcome_file_sha256": sha256_file(outcome_path),
            "generation_outcome_canonical_sha256": canonical_json_sha256(outcome),
            "previous_continuation_file_sha256": state["tail_file_sha256"],
            "next_item_id": next_item_id,
            "later_generation_item_ids_sha256": canonical_json_sha256(later_ids),
            **declared_projection,
        }
    else:
        declared_artifacts = {
            "sequence": sequence,
            "turn_id": turn_id,
            "phase": phase,
            "operation": operation,
            "previous_recovery_harness_commit": previous_recovery_commit,
            "previous_continuation_file": state["tail_file"],
            "intent_file_sha256": sha256_file(intent_path),
            "intent_canonical_sha256": canonical_json_sha256(intent),
            "outcome_file_sha256": sha256_file(outcome_path),
            "outcome_canonical_sha256": canonical_json_sha256(outcome),
            "previous_continuation_file_sha256": state["tail_file_sha256"],
            "next_item_id": next_item_id,
            "next_turn_id": next_turn_id,
            "later_phase_turn_ids_sha256": canonical_json_sha256(later_turn_ids),
            **declared_projection,
        }
    if dict(declaration) != declared_artifacts:
        raise V3EvaluationError(
            f"{turn_id} artifacts or exact request projection differ from declaration"
        )
    projected = int(projection["projected_worst_case_reserved_nano_usd"])
    cumulative = int(state["cumulative_reserved_nano_usd"]) + projected
    if cumulative > MASTER_COST_CAP_NANO_USD:
        raise V3EvaluationError("cumulative ambiguity reserve exceeds owner authorization")
    tracked = int(master_budget_state(cohort.paths.ledger)["tracked_spend_nano_usd"])
    if tracked + cumulative > MASTER_COST_CAP_NANO_USD:
        raise V3EvaluationError(
            "tracked spend plus cumulative ambiguity reserve exceeds owner authorization"
        )
    payload = {
        "schema": V3_AMBIGUITY_CONTINUATION_ENTRY_SCHEMA,
        "evaluation_id": EVALUATION_ID,
        "sequence": sequence,
        "item_id": item_id,
        "turn_id": turn_id,
        "recovery_harness_commit": recovery_commit,
        "previous_recovery_harness_commit": previous_recovery_commit,
        "previous_continuation_file": state["tail_file"],
        "previous_continuation_file_sha256": state["tail_file_sha256"],
        "provider_boundary_attempt_count": 1,
        "provider_response_observed": False,
        "usage_event_count": 0,
        "retried": False,
        **projection,
        "cumulative_reserved_nano_usd": cumulative,
        "effective_tracked_ceiling_nano_usd": MASTER_COST_CAP_NANO_USD - cumulative,
        "next_item_id": next_item_id,
        "next_item_unattempted_at_reconciliation": True,
        "automatic_retries": 0,
    }
    if legacy_generation_declaration:
        payload.update(
            {
                "generation_intent_file_sha256": sha256_file(intent_path),
                "generation_intent_canonical_sha256": canonical_json_sha256(intent),
                "generation_outcome_file_sha256": sha256_file(outcome_path),
                "generation_outcome_canonical_sha256": canonical_json_sha256(outcome),
                "later_generation_item_ids_sha256": canonical_json_sha256(later_ids),
                "later_generation_attempt_artifact_count": 0,
                "later_generation_usage_event_count": 0,
            }
        )
        entry_name = f"{sequence:04d}-{item_id}.json"
    else:
        payload.update(
            {
                "phase": phase,
                "operation": operation,
                "intent_file_sha256": sha256_file(intent_path),
                "intent_canonical_sha256": canonical_json_sha256(intent),
                "outcome_file_sha256": sha256_file(outcome_path),
                "outcome_canonical_sha256": canonical_json_sha256(outcome),
                "next_turn_id": next_turn_id,
                "later_phase_turn_ids_sha256": canonical_json_sha256(later_turn_ids),
                "later_phase_attempt_artifact_count": 0,
                "later_phase_usage_event_count": 0,
            }
        )
        entry_name = f"{sequence:04d}-{item_id}-{phase}.json"
    entry_path = cohort.paths.ambiguity_entries / entry_name
    write_json_no_overwrite(entry_path, payload)
    validate_ambiguity_continuation(cohort.paths, recovery_commit=recovery_commit)
    master_budget_state(cohort.paths.ledger)
    return payload


def reconcile_generation_ambiguity(
    cohort: PreparedV3Cohort,
    *,
    base_dir: Path,
) -> dict[str, object]:
    """Backward-compatible alias for the phase-aware reconciliation command."""

    return reconcile_provider_ambiguity(cohort, base_dir=base_dir)


def _select_cohort_manifest(
    *,
    paths: V3Paths,
    built_manifest: Mapping[str, object],
    base_dir: Path,
    reconcile_ambiguity: bool,
    terminal_closure: bool = False,
) -> Mapping[str, object]:
    if not paths.cohort_manifest.exists():
        return built_manifest
    original_manifest = read_json_object(paths.cohort_manifest)
    if original_manifest == dict(built_manifest):
        return built_manifest
    _validate_original_manifest_identity(original_manifest, built_manifest)
    if terminal_closure:
        validate_terminal_closure_continuation(
            paths,
            base_dir=base_dir,
            closure_commit=_git_commit(base_dir),
        )
    elif not reconcile_ambiguity:
        validate_ambiguity_continuation(
            paths,
            recovery_commit=_git_commit(base_dir),
        )
    return original_manifest


def prepare_v3_cohort(
    *,
    base_dir: Path,
    paths: V3Paths,
    collection: object | None = None,
    chunks: list[dict[str, Any]] | None = None,
    require_clean: bool = True,
    persist_manifest: bool = False,
    reconcile_ambiguity: bool = False,
    terminal_closure: bool = False,
) -> PreparedV3Cohort:
    if terminal_closure and reconcile_ambiguity:
        raise V3EvaluationError(
            "terminal closure cannot share the ambiguity-reconciliation route"
        )
    if terminal_closure and not require_clean:
        raise V3EvaluationError("terminal closure requires a clean working tree")
    if paths.root.resolve() != _private_evaluation_root(base_dir, paths.root):
        raise V3EvaluationError("v3 evaluation root did not resolve canonically")
    for path, expected, label in (
        (paths.gold, EXPECTED_GOLD_SHA256, "gold set"),
        (paths.provenance, EXPECTED_PROVENANCE_SHA256, "gold provenance"),
        (paths.question_commitment, EXPECTED_COMMITMENT_SHA256, "question commitment"),
        (paths.corpus_manifest, EXPECTED_MANIFEST_SHA256, "corpus manifest"),
        (paths.chunks, EXPECTED_CHUNKS_SHA256, "chunks"),
        (paths.cache, EXPECTED_CACHE_SHA256, "query embedding cache"),
    ):
        _require_hash(path, expected, label)
    gold = load_locked_gold(paths.gold, paths.provenance)
    if gold.gold_set_sha256 != EXPECTED_GOLD_SHA256:
        raise V3EvaluationError("loaded gold set changed")
    if gold.question_set_sha256 != EXPECTED_QUESTION_SET_SHA256:
        raise V3EvaluationError("locked question-set hash changed")
    if len(gold.items) != EXPECTED_ITEM_COUNT:
        raise V3EvaluationError("locked item count changed")
    routed_social = [
        _required_string(item, "id")
        for item in gold.items
        if is_character_conversation_question(
            _required_string(item, "question"),
            ArchivistMode.PROFESSIONAL,
        )
    ]
    if routed_social:
        raise V3EvaluationError(
            "Professional quality cohort contains character-social routes: "
            + ", ".join(routed_social)
        )
    cache = read_json_object(paths.cache)
    embeddings = validate_embedding_cache(cache, gold)

    manifest_payload = read_json_object(paths.corpus_manifest)
    active_chunks = get_all_chunks() if chunks is None else chunks
    if collection is None:
        import chromadb

        collection_name = str(manifest_payload["store"]["collection_name"])
        active_collection = chromadb.PersistentClient(path=str(paths.chroma)).get_collection(
            name=collection_name,
            embedding_function=None,
        )
    else:
        active_collection = collection
    corpus_identity = build_corpus_identity(
        manifest_path=paths.corpus_manifest,
        chunks_path=paths.chunks,
    )
    integrity = preflight_answer_corpus(
        collection_handle=active_collection,
        chunks=active_chunks,
        corpus_manifest=manifest_payload,
        corpus_manifest_sha256=str(corpus_identity["corpus_manifest_sha256"]),
        require_store_identity=True,
    )
    if not integrity.passed:
        raise V3EvaluationError(
            "active corpus/index integrity failed: " + ", ".join(integrity.failure_codes)
        )
    index_identity = _index_identity(active_collection, manifest_payload)
    corpus_trace = {
        "collection_name": corpus_identity["collection_name"],
        "collection_count": int(active_collection.count()),
        "corpus_manifest_sha256": corpus_identity["corpus_manifest_sha256"],
        "chunks_sha256": corpus_identity["chunks_sha256"],
        "hnsw_space": corpus_identity["hnsw_space"],
    }
    cohort_manifest = build_v3_manifest(
        base_dir=base_dir,
        paths=paths,
        gold=gold,
        cache=cache,
        corpus_identity=corpus_identity,
        index_identity=index_identity,
        require_clean=require_clean,
    )
    selected_manifest = _select_cohort_manifest(
        paths=paths,
        built_manifest=cohort_manifest,
        base_dir=base_dir,
        reconcile_ambiguity=reconcile_ambiguity,
        terminal_closure=terminal_closure,
    )
    if persist_manifest and not paths.cohort_manifest.exists():
        paths.root.mkdir(parents=True, exist_ok=True)
        write_or_validate_json(paths.cohort_manifest, cohort_manifest)
    return PreparedV3Cohort(
        paths=paths,
        gold=gold,
        items=gold.items,
        embeddings=embeddings,
        collection=active_collection,
        chunks=active_chunks,
        corpus_trace=corpus_trace,
        manifest=selected_manifest,
    )


@contextmanager
def master_usage_scope(
    paths: V3Paths,
    *,
    maximum_usd: Decimal = MASTER_COST_CAP_USD,
    turn_id: str | None = None,
) -> Iterator[UsageLedger]:
    require_diagnostic_cohort_open(paths)
    if maximum_usd <= 0 or maximum_usd > MASTER_COST_CAP_USD:
        raise V3EvaluationError("maximum cost must be positive and no greater than $7.00")
    ceiling_nano = int(maximum_usd * Decimal(1_000_000_000))
    previous = os.environ.get("ARCHIVIST_USAGE_DB")
    os.environ["ARCHIVIST_USAGE_DB"] = str(paths.ledger)
    try:
        budget = master_budget_state(paths.ledger)
        ledger = UsageLedger(paths.ledger)
        effective_ceiling_nano = min(
            ceiling_nano,
            int(budget["effective_tracked_ceiling_nano_usd"]),
        )
        ledger.update_settings(
            monthly_budget_usd=(
                Decimal(effective_ceiling_nano) / Decimal(1_000_000_000)
            ),
            warning_threshold_percent=80,
            hard_limit_enabled=True,
        )
        master_budget_state(paths.ledger)
        try:
            with usage_scope(
                project_id=MASTER_PROJECT_ID,
                conversation_id=MASTER_CONVERSATION_ID,
                turn_id=turn_id,
                request_id=MASTER_REQUEST_ID,
                enforce_budget=True,
                allow_over_budget=False,
                request_cost_ceiling_nano_usd=effective_ceiling_nano,
            ):
                yield ledger
        finally:
            master_budget_state(paths.ledger)
    finally:
        if previous is None:
            os.environ.pop("ARCHIVIST_USAGE_DB", None)
        else:
            os.environ["ARCHIVIST_USAGE_DB"] = previous


def validate_master_ledger(path: Path) -> None:
    if not path.exists():
        return
    with sqlite3.connect(path) as connection:
        rows = connection.execute(
            "SELECT DISTINCT request_id FROM usage_events ORDER BY request_id"
        ).fetchall()
        unpriced = int(
            connection.execute("SELECT COALESCE(SUM(unpriced), 0) FROM usage_events").fetchone()[0]
        )
    identifiers = {row[0] for row in rows}
    if identifiers - {MASTER_REQUEST_ID}:
        raise V3EvaluationError("shared ledger contains another request scope")
    if None in identifiers:
        raise V3EvaluationError("shared ledger contains an unscoped paid event")
    if unpriced:
        raise V3EvaluationError("shared ledger contains unpriced usage")


def _runtime_paths_for_ledger(path: Path) -> V3Paths:
    placeholder = path.parent / ".ambiguity-runtime-placeholder"
    return V3Paths(
        root=path.parent,
        gold=placeholder,
        provenance=placeholder,
        question_commitment=placeholder,
        corpus_manifest=placeholder,
        chunks=placeholder,
        cache=placeholder,
        catalog=placeholder,
        uv_lock=placeholder,
        chroma=placeholder,
    )


def master_budget_state(path: Path) -> dict[str, object]:
    """Return tracked budget after every immutable zero-event reservation."""

    validate_master_ledger(path)
    chain = _ambiguity_chain_state(_runtime_paths_for_ledger(path))
    reserve = int(chain["cumulative_reserved_nano_usd"])
    effective_ceiling = int(chain["effective_tracked_ceiling_nano_usd"])
    tracked = 0
    if path.exists():
        with sqlite3.connect(path) as connection:
            tracked = int(
                connection.execute(
                    """
                    SELECT COALESCE(SUM(estimated_cost_nano_usd), 0)
                    FROM usage_events
                    WHERE request_id = ?
                    """,
                    (MASTER_REQUEST_ID,),
                ).fetchone()[0]
            )
    if tracked > effective_ceiling:
        raise V3EvaluationError("tracked spend exceeds the recovery effective ceiling")

    def exact_usd(nano_usd: int) -> str:
        return f"{Decimal(nano_usd) / Decimal(1_000_000_000):.9f}"

    remaining = effective_ceiling - tracked
    return {
        "owner_authorized_cap_nano_usd": MASTER_COST_CAP_NANO_USD,
        "ambiguity_reserve_nano_usd": reserve,
        "ambiguity_reservation_count": len(chain["reservations"]),
        "ambiguity_reservations": chain["reservations"],
        "effective_tracked_ceiling_nano_usd": effective_ceiling,
        "tracked_spend_nano_usd": tracked,
        "effective_remaining_nano_usd": remaining,
        "owner_authorized_cap_usd_exact": exact_usd(MASTER_COST_CAP_NANO_USD),
        "ambiguity_reserve_usd_exact": exact_usd(reserve),
        "effective_tracked_ceiling_usd_exact": exact_usd(effective_ceiling),
        "tracked_spend_usd_exact": exact_usd(tracked),
        "effective_remaining_usd_exact": exact_usd(remaining),
    }


def _first_batch(results: Mapping[str, object], key: str) -> list[object]:
    value = results.get(key)
    if not isinstance(value, list) or not value or not isinstance(value[0], list):
        return []
    return list(value[0])


def retrieve_with_cached_embedding(
    *,
    question: str,
    embedding: Sequence[float],
    collection: object,
    chunks: list[dict[str, Any]],
    corpus_trace: Mapping[str, object],
    n_results: int = N_RESULTS,
    profile_k: bool = True,
) -> tuple[Mapping[str, object], object, Mapping[str, list[str]]]:
    """Reproduce the product retrieval/finalizer without an embedding request."""

    if n_results <= 0:
        raise V3EvaluationError("n_results must be positive")
    query_method = getattr(collection, "query", None)
    count_method = getattr(collection, "count", None)
    if not callable(query_method) or not callable(count_method):
        raise V3EvaluationError("collection must expose count() and query()")
    candidate_count = min(int(count_method()), max(SEMANTIC_CANDIDATE_LIMIT, n_results))
    if candidate_count <= 0:
        raise V3EvaluationError("retrieval collection is empty")
    semantic = query_method(
        query_embeddings=[list(embedding)],
        n_results=candidate_count,
        include=["metadatas", "distances"],
    )
    if not isinstance(semantic, Mapping):
        raise V3EvaluationError("collection query returned malformed results")
    hybrid = build_hybrid_results(
        question,
        semantic,
        chunks,
        n_results=n_results,
        corpus=corpus_trace,
    )
    outcome = plan_context_chunks(hybrid, chunks=chunks)
    primary_by_k: dict[str, list[str]] = {}
    for k in K_VALUES if profile_k else ():
        bounded = min(k, candidate_count)
        profile = build_hybrid_results(
            question,
            deepcopy(dict(semantic)),
            chunks,
            n_results=bounded,
            corpus=corpus_trace,
        )
        raw_hybrid = profile.get("hybrid")
        raw_ids = raw_hybrid.get("primary_chunk_ids") if isinstance(raw_hybrid, Mapping) else None
        if not isinstance(raw_ids, list):
            raise V3EvaluationError("hybrid profile omitted primary IDs")
        primary_by_k[str(k)] = [str(value) for value in raw_ids]
    return hybrid, outcome, primary_by_k


def preflight_all_cached_items(cohort: PreparedV3Cohort) -> dict[str, object]:
    """Prove every H item can reach the one-call boundary without an embedding call."""

    item_summaries: list[dict[str, object]] = []
    for item in cohort.items:
        item_id = _required_string(item, "id")
        question = _required_string(item, "question")
        vector = cohort.embeddings.get(item_id)
        if vector is None:
            raise V3EvaluationError(f"cached embedding is missing for {item_id}")
        _, retrieval_outcome, _ = retrieve_with_cached_embedding(
            question=question,
            embedding=vector,
            collection=cohort.collection,
            chunks=cohort.chunks,
            corpus_trace=cohort.corpus_trace,
            profile_k=False,
        )
        dossier = build_retrieval_dossier(
            question,
            retrieval_outcome.final_chunks,
            retrieval_query=question,
        )
        if not dossier.units:
            raise V3EvaluationError(f"{item_id} cannot reach the authoring boundary")
        item_summaries.append(
            {
                "item_id": item_id,
                "finalized_chunk_count": len(retrieval_outcome.final_chunks),
                "dossier_unit_count": len(dossier.units),
            }
        )
    return {
        "item_count": len(item_summaries),
        "items_ready_for_one_authoring_call": len(item_summaries),
        "query_embedding_provider_operations": 0,
        "minimum_finalized_chunks": min(
            int(value["finalized_chunk_count"]) for value in item_summaries
        ),
        "minimum_dossier_units": min(
            int(value["dossier_unit_count"]) for value in item_summaries
        ),
    }


def _score_ids(item: Mapping[str, object], ids: Sequence[str]) -> dict[str, object]:
    raw_relevant = item.get("relevant_chunk_ids")
    if not isinstance(raw_relevant, list):
        raise V3EvaluationError("gold relevant_chunk_ids must be an array")
    relevant = {str(value) for value in raw_relevant}
    retrieved = set(ids)
    overlap = relevant & retrieved
    raw_claims = item.get("claims")
    if not isinstance(raw_claims, list):
        raise V3EvaluationError("gold claims must be an array")
    essential = [claim for claim in raw_claims if isinstance(claim, Mapping) and claim.get("essential") is True]
    essential_covered = 0
    for claim in essential:
        supporting = claim.get("supporting_chunk_ids")
        if not isinstance(supporting, list):
            raise V3EvaluationError("gold supporting_chunk_ids must be an array")
        essential_covered += bool({str(value) for value in supporting} & retrieved)
    return {
        "retrieved_count": len(ids),
        "relevant_count": len(relevant),
        "retrieved_relevant_count": len(overlap),
        "recall": len(overlap) / len(relevant) if relevant else None,
        "hit": bool(overlap) if relevant else None,
        "essential_claim_count": len(essential),
        "covered_essential_claim_count": essential_covered,
        "essential_coverage": essential_covered / len(essential) if essential else None,
    }


def _dossier_chunks(dossier: RetrievalDossier, finalized: Sequence[Mapping[str, object]]) -> list[dict[str, Any]]:
    by_id = {str(chunk.get("chunk_id") or ""): dict(chunk) for chunk in finalized}
    values: list[dict[str, Any]] = []
    for unit in dossier.units:
        if unit.chunk_id not in by_id:
            raise V3EvaluationError("dossier unit is not from finalized retrieval")
        chunk = dict(by_id[unit.chunk_id])
        chunk["text"] = unit.text
        chunk["paragraph_start"] = unit.source.paragraph_start
        chunk["paragraph_end"] = unit.source.paragraph_end
        values.append(chunk)
    return values


def _observation(value: object) -> ProviderObservation:
    def field(name: str) -> object:
        return value.get(name) if isinstance(value, Mapping) else getattr(value, name, None)

    response_id = field("id") or field("_request_id")
    model = field("model")
    status = field("status")
    created_at = field("created_at")
    fingerprint = field("system_fingerprint")
    return ProviderObservation(
        response_id=str(response_id) if response_id is not None else None,
        model=str(model) if model is not None else None,
        status=str(status) if status is not None else None,
        created_at=created_at if isinstance(created_at, (int, float, str)) else None,
        system_fingerprint=str(fingerprint) if fingerprint is not None else None,
    )


class _CapturingResponses:
    def __init__(
        self,
        resource: object,
        observations: list[ProviderObservation],
        attempts: list[int],
        on_provider_attempt: Callable[[], None] | None,
    ) -> None:
        self._resource = resource
        self._observations = observations
        self._attempts = attempts
        self._on_provider_attempt = on_provider_attempt

    def _mark_attempt(self) -> None:
        if self._on_provider_attempt is not None:
            self._on_provider_attempt()
        self._attempts[0] += 1

    def parse(self, **kwargs: object) -> object:
        self._mark_attempt()
        response = getattr(self._resource, "parse")(**kwargs)
        _append_observation(self._observations, response)
        return response

    @property
    def with_raw_response(self) -> _CapturingRawResponses | None:
        resource = getattr(self._resource, "with_raw_response", None)
        if resource is None:
            return None
        return _CapturingRawResponses(
            resource,
            self._observations,
            self._attempts,
            self._on_provider_attempt,
        )

    def __getattr__(self, name: str) -> object:
        return getattr(self._resource, name)


def _raw_response_payload(raw_response: object) -> object | None:
    reader = getattr(raw_response, "json", None)
    if callable(reader):
        try:
            return reader()
        except Exception:
            return None
    http_response = getattr(raw_response, "http_response", None)
    reader = getattr(http_response, "json", None)
    if callable(reader):
        try:
            return reader()
        except Exception:
            return None
    return None


def _append_observation(
    observations: list[ProviderObservation],
    value: object,
) -> bool:
    observation = _observation(value)
    if not any(asdict(observation).values()):
        return False
    if observation not in observations:
        observations.append(observation)
    return True


class _CapturingRawResponse:
    def __init__(
        self,
        raw_response: object,
        observations: list[ProviderObservation],
        raw_observation_captured: bool,
    ) -> None:
        self._raw_response = raw_response
        self._observations = observations
        self._raw_observation_captured = raw_observation_captured

    def parse(self) -> object:
        response = getattr(self._raw_response, "parse")()
        if not self._raw_observation_captured:
            _append_observation(self._observations, response)
        return response

    def __getattr__(self, name: str) -> object:
        return getattr(self._raw_response, name)


class _CapturingRawResponses:
    def __init__(
        self,
        resource: object,
        observations: list[ProviderObservation],
        attempts: list[int],
        on_provider_attempt: Callable[[], None] | None,
    ) -> None:
        self._resource = resource
        self._observations = observations
        self._attempts = attempts
        self._on_provider_attempt = on_provider_attempt

    def parse(self, **kwargs: object) -> _CapturingRawResponse:
        # ``tracked_responses_parse`` performs both budget checks before this
        # method.  The callback therefore seals intent at the actual provider
        # boundary, without turning a local or cost-precheck failure into an
        # ambiguous paid attempt.
        if self._on_provider_attempt is not None:
            self._on_provider_attempt()
        self._attempts[0] += 1
        raw_response = getattr(self._resource, "parse")(**kwargs)
        payload = _raw_response_payload(raw_response)
        captured = payload is not None and _append_observation(self._observations, payload)
        return _CapturingRawResponse(raw_response, self._observations, captured)

    def __getattr__(self, name: str) -> object:
        return getattr(self._resource, name)


class ProviderCapturingClient:
    def __init__(
        self,
        client: object,
        observations: list[ProviderObservation] | None = None,
        attempts: list[int] | None = None,
        on_provider_attempt: Callable[[], None] | None = None,
    ) -> None:
        self._client = client
        self.observations = observations if observations is not None else []
        self._attempts = attempts if attempts is not None else [0]
        self._on_provider_attempt = on_provider_attempt

    @property
    def attempt_count(self) -> int:
        return self._attempts[0]

    @property
    def responses(self) -> _CapturingResponses:
        return _CapturingResponses(
            getattr(self._client, "responses"),
            self.observations,
            self._attempts,
            self._on_provider_attempt,
        )

    def with_options(self, **kwargs: object) -> ProviderCapturingClient:
        configured = getattr(self._client, "with_options")(**kwargs)
        return ProviderCapturingClient(
            configured,
            self.observations,
            self._attempts,
            self._on_provider_attempt,
        )

    def __getattr__(self, name: str) -> object:
        return getattr(self._client, name)


def _item_dir(paths: V3Paths, item_id: str) -> Path:
    return paths.root / "items" / item_id


def _intent_or_resume(*, intent_path: Path, outcome_path: Path, intent: Mapping[str, object]) -> bool:
    """Return true for a sealed pair; never create intent before a paid boundary."""

    if outcome_path.exists():
        if not intent_path.exists() or read_json_object(intent_path) != dict(intent):
            raise V3EvaluationError(f"sealed outcome has a changed intent: {outcome_path}")
        return True
    if intent_path.exists():
        if read_json_object(intent_path) != dict(intent):
            raise V3EvaluationError(f"attempt intent changed: {intent_path}")
        raise V3EvaluationError(
            f"attempt intent exists without outcome; provider-attempt state is ambiguous: {intent_path}"
        )
    return False


def _capturing_attempt_client(
    client: object,
    *,
    intent_path: Path,
    intent: Mapping[str, object],
) -> ProviderCapturingClient:
    def seal_intent() -> None:
        write_json_no_overwrite(intent_path, intent)

    return ProviderCapturingClient(client, on_provider_attempt=seal_intent)


def _turn_operation_evidence(
    paths: V3Paths,
    *,
    turn_id: str,
    expected_operation: str,
) -> dict[str, object]:
    rows: list[sqlite3.Row] = []
    if paths.ledger.exists():
        with sqlite3.connect(paths.ledger) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                """
                SELECT response_id, operation, project_id, conversation_id, turn_id,
                       request_id, requested_model, actual_model, input_tokens,
                       output_tokens, reasoning_tokens, total_tokens,
                       estimated_cost_nano_usd, unpriced
                FROM usage_events
                WHERE request_id = ? AND turn_id = ?
                ORDER BY id
                """,
                (MASTER_REQUEST_ID, turn_id),
            ).fetchall()
    events = [
        {
            "response_id": str(row["response_id"]),
            "operation": str(row["operation"]),
            "requested_model": str(row["requested_model"]),
            "actual_model": str(row["actual_model"]),
            "input_tokens": int(row["input_tokens"]),
            "output_tokens": int(row["output_tokens"]),
            "reasoning_tokens": int(row["reasoning_tokens"]),
            "total_tokens": int(row["total_tokens"]),
            "estimated_cost_nano_usd": (
                int(row["estimated_cost_nano_usd"])
                if row["estimated_cost_nano_usd"] is not None
                else None
            ),
            "unpriced": bool(row["unpriced"]),
        }
        for row in rows
    ]
    scope_valid = all(
        row["project_id"] == MASTER_PROJECT_ID
        and row["conversation_id"] == MASTER_CONVERSATION_ID
        and row["turn_id"] == turn_id
        and row["request_id"] == MASTER_REQUEST_ID
        for row in rows
    )
    operations_valid = all(row["operation"] == expected_operation for row in rows)
    return {
        "turn_id": turn_id,
        "expected_operation": expected_operation,
        "event_count": len(events),
        "scope_valid": scope_valid,
        "operations_valid": operations_valid,
        "at_most_one_event": len(events) <= 1,
        "exactly_one_expected_event": (
            len(events) == 1 and scope_valid and operations_valid and not events[0]["unpriced"]
        ),
        "events": events,
    }


def _require_operation_evidence(
    evidence: Mapping[str, object],
    *,
    completed_response_required: bool,
    label: str,
) -> None:
    del completed_response_required
    event_count = evidence.get("event_count")
    if event_count != 1:
        raise V3EvaluationError(
            f"{label} lacks exactly one priced provider usage event; "
            "billing state is ambiguous and no later call may run"
        )
    if evidence.get("scope_valid") is not True or evidence.get("operations_valid") is not True:
        raise V3EvaluationError(f"{label} provider usage event scope or operation changed")
    if evidence.get("exactly_one_expected_event") is not True:
        raise V3EvaluationError(f"{label} lacks exactly one priced usage event")


def generate_professional_item(
    cohort: PreparedV3Cohort,
    *,
    item: Mapping[str, object],
    client: object,
    author: Callable[..., AuthoredResponseResult] = generate_authored_response,
    require_provider_observation: bool = True,
    on_provider_attempt: Callable[[], None] | None = None,
) -> dict[str, object]:
    item_id = _required_string(item, "id")
    question = _required_string(item, "question")
    vector = cohort.embeddings.get(item_id)
    if vector is None:
        raise V3EvaluationError(f"cached embedding is missing for {item_id}")
    retrieval_started = perf_counter_ns()
    hybrid, retrieval_outcome, primary_by_k = retrieve_with_cached_embedding(
        question=question,
        embedding=vector,
        collection=cohort.collection,
        chunks=cohort.chunks,
        corpus_trace=cohort.corpus_trace,
    )
    retrieval_ms = (perf_counter_ns() - retrieval_started) / 1_000_000
    finalized = list(retrieval_outcome.final_chunks)
    dossier = build_retrieval_dossier(question, finalized, retrieval_query=question)
    if not dossier.units:
        raise V3EvaluationError(f"{item_id} produced no dossier units; authoring call not made")
    dossier_chunks = _dossier_chunks(dossier, finalized)
    packet = compile_evidence_packet(question, dossier_chunks)
    direct = render_direct_evidence_answer(packet)
    resolved_turn = ResolvedTurn(
        standalone_question=question,
        trusted_user_texts=(question,),
    )
    lens, voice, worldview = settings_for_archivist_mode(ArchivistMode.PROFESSIONAL)
    capturing = ProviderCapturingClient(
        client,
        on_provider_attempt=on_provider_attempt,
    )
    generation_started = perf_counter_ns()
    authored = author(
        capturing,
        question=question,
        resolved_turn=resolved_turn,
        dossier=dossier,
        mode=ArchivistMode.PROFESSIONAL,
        historiographical_lens=lens,
        voice=voice,
        worldview=worldview,
    )
    generation_ms = (perf_counter_ns() - generation_started) / 1_000_000
    generated = authored.status is AuthoredResponseStatus.GENERATED and authored.answer is not None
    answer = authored.answer if generated else direct.answer
    observations = capturing.observations
    provider_failed_without_response = (
        authored.status is not AuthoredResponseStatus.GENERATED
        and authored.failure_code is not None
        and authored.failure_code.value == "provider_failure"
        and not observations
    )
    if (
        require_provider_observation
        and len(observations) != 1
        and not provider_failed_without_response
    ):
        raise V3EvaluationError(
            f"{item_id} expected one provider response observation, found {len(observations)}"
        )
    if len(observations) > 1:
        raise V3EvaluationError(f"{item_id} made more than one authoring call")
    if require_provider_observation and capturing.attempt_count != 1:
        raise V3EvaluationError(
            f"{item_id} expected one authoring attempt, found {capturing.attempt_count}"
        )
    provider = observations[0] if observations else ProviderObservation(None, None, None, None, None)
    if provider.model is not None and provider.model != AUTHORED_RESPONSE_SETTINGS.model:
        raise V3EvaluationError(
            f"{item_id} provider model mismatch: {provider.model!r}"
        )

    finalized_ids = [str(chunk.get("chunk_id") or "") for chunk in finalized]
    dossier_ids = [unit.chunk_id for unit in dossier.units]
    if generated:
        used_numbers = list(authored.used_source_numbers)
        cited_ids = [
            dossier_ids[number - 1]
            for number in used_numbers
            if 1 <= number <= len(dossier_ids)
        ]
        displayed_chunks = dossier_chunks
        cited_id_basis = "generated_dossier_source_number"
    else:
        used_numbers = [card.source_number for card in packet.cards]
        cited_ids = [card.chunk_id for card in packet.cards]
        displayed_chunks = list(packet.source_chunks)
        packet_source_ids = [str(chunk.get("chunk_id") or "") for chunk in displayed_chunks]
        if cited_ids != packet_source_ids:
            raise V3EvaluationError("direct fallback card/source mapping changed")
        cited_id_basis = "direct_packet_card_chunk_id"
    displayed_ids = [str(chunk.get("chunk_id") or "") for chunk in displayed_chunks]
    citation = audit_citations(answer, source_count=len(displayed_ids))
    relevant_ids = {str(value) for value in item.get("relevant_chunk_ids", [])}
    hybrid_trace = hybrid.get("hybrid") if isinstance(hybrid, Mapping) else None
    trace = hybrid_trace.get("trace") if isinstance(hybrid_trace, Mapping) else None
    retrieval_metrics = {
        "primary_by_k": {
            k: {"ids": ids, "metrics": _score_ids(item, ids)} for k, ids in primary_by_k.items()
        },
        "finalized": {"ids": finalized_ids, "metrics": _score_ids(item, finalized_ids)},
        "dossier": {"ids": dossier_ids, "metrics": _score_ids(item, dossier_ids)},
        "cited": {"ids": cited_ids, "metrics": _score_ids(item, cited_ids)},
    }
    selection = trace.get("selection") if isinstance(trace, Mapping) else None
    discarded = selection.get("discarded") if isinstance(selection, Mapping) else None
    displacement = Counter(
        str(entry.get("displacement_cause"))
        for entry in discarded or []
        if isinstance(entry, Mapping) and entry.get("displacement_cause")
    )
    retrieval_metrics["fallbacks"] = {
        "raw_primary_fallback_used": bool(
            selection.get("raw_primary_fallback_used")
            if isinstance(selection, Mapping)
            else False
        ),
        "fusion_pool_fallback_used": bool(
            selection.get("fusion_pool_fallback_used")
            if isinstance(selection, Mapping)
            else False
        ),
    }
    retrieval_metrics["displacement_counts"] = dict(displacement)
    return {
        "schema": V3_GENERATION_OUTCOME_SCHEMA,
        "item_id": item_id,
        "question_sha256": normalized_question_sha256(question),
        "status": "generated" if generated else "essential_fallback",
        "answer": answer,
        "answer_sha256": hashlib.sha256(answer.encode("utf-8")).hexdigest(),
        "disposition": authored.disposition.value if authored.disposition is not None else None,
        "failure_code": authored.failure_code.value if authored.failure_code is not None else None,
        "provider": asdict(provider),
        "provider_attempt_count": capturing.attempt_count,
        "attempt_count": 1,
        "automatic_retries": 0,
        "replacement": False,
        "query_embedding_provider_operations": 0,
        "timings_ms": {
            "retrieval_local": retrieval_ms,
            "authored_response_boundary": generation_ms,
        },
        "timing_definition": (
            "authored_response_boundary includes request construction, provider wait, SDK "
            "structured parsing, and local authored-response validation/rendering; it excludes "
            "cached-vector retrieval and dossier construction"
        ),
        "retrieval": retrieval_metrics,
        "retrieval_trace": deepcopy(dict(trace)) if isinstance(trace, Mapping) else {},
        "finalized_retrieval_chunk_ids": finalized_ids,
        "dossier": {
            "dossier_id": dossier.dossier_id,
            "model_visible_units": [
                {
                    "unit_id": unit.unit_id,
                    "chunk_id": unit.chunk_id,
                    "source_numbers": list(unit.source.source_numbers),
                    "text_scope": unit.text_scope,
                    "text": unit.text,
                    "text_sha256": hashlib.sha256(unit.text.encode("utf-8")).hexdigest(),
                }
                for unit in dossier.units
            ],
            "diagnostics": dossier.diagnostics,
        },
        "rendered_used_unit_ids": list(authored.used_unit_ids) if generated else [],
        "rendered_cited_source_numbers": used_numbers,
        "rendered_cited_chunk_ids": cited_ids,
        "rendered_cited_chunk_id_basis": cited_id_basis,
        "displayed_source_chunk_ids": displayed_ids,
        "citation_audit": asdict(citation),
        "cited_source_gold_location_matches": sum(chunk_id in relevant_ids for chunk_id in cited_ids),
        "cited_source_gold_location_total": len(cited_ids),
    }


def _local_technical_generation_outcome(
    cohort: PreparedV3Cohort,
    *,
    item: Mapping[str, object],
    exc: Exception,
) -> dict[str, object]:
    """Compile the deterministic fallback after an already-started call failed."""

    def fallback_author(*_args: object, **_kwargs: object) -> AuthoredResponseResult:
        return AuthoredResponseResult(
            status=AuthoredResponseStatus.FALLBACK_REQUIRED,
            mode=ArchivistMode.PROFESSIONAL,
            answer=None,
            disposition=None,
            paragraphs=(),
            follow_up_questions=(),
            used_unit_ids=(),
            used_source_numbers=(),
            failure_code=AuthoredFailureCode.PROVIDER_FAILURE,
        )

    outcome = generate_professional_item(
        cohort,
        item=item,
        client=object(),
        author=fallback_author,
        require_provider_observation=False,
    )
    outcome.update(
        {
            "status": "technical_failure",
            "delivered_answer_status": "essential_fallback",
            "failure_code": str(
                getattr(exc, "failure_code", "provider_or_validation_failure")
            ),
            "failure_type": type(exc).__name__,
        }
    )
    return outcome


def _generation_intent(item: Mapping[str, object], manifest: Mapping[str, object]) -> dict[str, object]:
    return {
        "schema": V3_GENERATION_INTENT_SCHEMA,
        "evaluation_id": EVALUATION_ID,
        "item_id": _required_string(item, "id"),
        "question_sha256": normalized_question_sha256(_required_string(item, "question")),
        "cohort_manifest_sha256": canonical_json_sha256(manifest),
        "operation": "answer_generation",
        "requested_model": AUTHORED_RESPONSE_SETTINGS.model,
        "attempt_count": 1,
        "automatic_retries": 0,
        "replacement": False,
        "query_embedding_provider_operations": 0,
        "master_request_id": MASTER_REQUEST_ID,
    }


def run_generation_phase(
    cohort: PreparedV3Cohort,
    *,
    client: object,
    maximum_usd: Decimal = MASTER_COST_CAP_USD,
) -> None:
    require_diagnostic_cohort_open(cohort.paths)
    require_instrument_freeze(cohort.paths)
    freeze_sha256 = sha256_file(cohort.paths.instrument_freeze)
    for item in cohort.items:
        item_id = _required_string(item, "id")
        root = _item_dir(cohort.paths, item_id)
        intent_path = root / "generation-intent.json"
        outcome_path = root / "generation.json"
        intent = {
            **_generation_intent(item, cohort.manifest),
            "instrument_freeze_sha256": freeze_sha256,
        }
        if _intent_or_resume(intent_path=intent_path, outcome_path=outcome_path, intent=intent):
            _validate_generation_pair(cohort, item=item, intent=intent)
            continue
        attempt_count = [0]

        def seal_intent() -> None:
            write_json_no_overwrite(intent_path, intent)
            attempt_count[0] += 1

        turn_id = f"{item_id}:generation"
        try:
            with master_usage_scope(
                cohort.paths,
                maximum_usd=maximum_usd,
                turn_id=turn_id,
            ):
                outcome = generate_professional_item(
                    cohort,
                    item=item,
                    client=client,
                    on_provider_attempt=seal_intent,
                )
        except Exception as exc:
            if attempt_count[0] == 0:
                # Local preparation and both cost checks occur before the
                # provider-boundary callback.  They are safe to correct and
                # rerun because no paid attempt has started.
                raise
            outcome = _local_technical_generation_outcome(
                cohort,
                item=item,
                exc=exc,
            )
            outcome["provider_attempt_count"] = attempt_count[0]
        evidence = _turn_operation_evidence(
            cohort.paths,
            turn_id=turn_id,
            expected_operation="answer_generation",
        )
        provider = outcome.get("provider")
        provider_response_observed = bool(
            isinstance(provider, Mapping) and provider.get("response_id")
        )
        completed_response_required = (
            outcome.get("status") != "technical_failure" or provider_response_observed
        )
        operation_error: str | None = None
        try:
            _require_operation_evidence(
                evidence,
                completed_response_required=completed_response_required,
                label=f"{item_id} generation",
            )
        except V3EvaluationError as exc:
            operation_error = str(exc)
        if outcome.get("status") == "essential_fallback" and not provider_response_observed:
            outcome["status"] = "technical_failure"
            outcome["delivered_answer_status"] = "essential_fallback"
            outcome["failure_type"] = "ProviderTransportFailure"
        if operation_error is not None:
            outcome["status"] = "technical_failure"
            outcome["delivered_answer_status"] = "essential_fallback"
            outcome["failure_type"] = "UsageEventContractFailure"
            outcome["usage_event_contract_error"] = operation_error
        outcome.update(
            {
                "cohort_manifest_sha256": canonical_json_sha256(cohort.manifest),
                "instrument_freeze_sha256": freeze_sha256,
                "intent_sha256": canonical_json_sha256(intent),
                "provider_attempt_count": attempt_count[0],
                "operation_evidence": evidence,
            }
        )
        write_json_no_overwrite(outcome_path, outcome)
        _validate_generation_pair(cohort, item=item, intent=intent)
    require_complete_generation(cohort)


def _validate_generation_pair(
    cohort: PreparedV3Cohort,
    *,
    item: Mapping[str, object],
    intent: Mapping[str, object],
    terminal_closure_base_dir: Path | None = None,
    terminal_closure_commit: str | None = None,
) -> Mapping[str, object]:
    item_id = _required_string(item, "id")
    root = _item_dir(cohort.paths, item_id)
    intent_path = root / "generation-intent.json"
    outcome_path = root / "generation.json"
    if not intent_path.is_file() or read_json_object(intent_path) != dict(intent):
        raise V3EvaluationError(f"{item_id} generation intent is missing or changed")
    outcome = read_json_object(outcome_path)
    required_equal = {
        "schema": V3_GENERATION_OUTCOME_SCHEMA,
        "item_id": item_id,
        "question_sha256": intent["question_sha256"],
        "cohort_manifest_sha256": intent["cohort_manifest_sha256"],
        "instrument_freeze_sha256": intent["instrument_freeze_sha256"],
        "intent_sha256": canonical_json_sha256(intent),
        "attempt_count": 1,
        "automatic_retries": 0,
        "replacement": False,
        "query_embedding_provider_operations": 0,
        "provider_attempt_count": 1,
    }
    for field, expected in required_equal.items():
        if outcome.get(field) != expected:
            raise V3EvaluationError(f"{item_id} generation outcome changed {field}")
    answer = _required_string(outcome, "answer")
    if outcome.get("answer_sha256") != hashlib.sha256(answer.encode("utf-8")).hexdigest():
        raise V3EvaluationError(f"{item_id} generation answer hash changed")
    status = outcome.get("status")
    if status not in {"generated", "essential_fallback", "technical_failure"}:
        raise V3EvaluationError(f"{item_id} generation status is invalid")
    provider = outcome.get("provider")
    if not isinstance(provider, Mapping):
        raise V3EvaluationError(f"{item_id} generation provider metadata is invalid")
    provider_response_observed = bool(provider.get("response_id"))
    if provider_response_observed and provider.get("model") != AUTHORED_RESPONSE_SETTINGS.model:
        raise V3EvaluationError(f"{item_id} generation provider model changed")
    current_evidence = _turn_operation_evidence(
        cohort.paths,
        turn_id=f"{item_id}:generation",
        expected_operation="answer_generation",
    )
    if outcome.get("operation_evidence") != current_evidence:
        raise V3EvaluationError(f"{item_id} generation usage evidence changed")
    reserved_h002 = (
        status == "technical_failure"
        and not provider_response_observed
        and current_evidence.get("event_count") == 0
        and _reserved_zero_event_is_valid(
            cohort.paths,
            item_id=item_id,
            terminal_closure_base_dir=terminal_closure_base_dir,
            terminal_closure_commit=terminal_closure_commit,
        )
    )
    if not reserved_h002:
        _require_operation_evidence(
            current_evidence,
            completed_response_required=(
                status != "technical_failure" or provider_response_observed
            ),
            label=f"{item_id} generation",
        )
    if status == "technical_failure" and outcome.get("delivered_answer_status") != "essential_fallback":
        raise V3EvaluationError(f"{item_id} technical generation did not bind its fallback")
    if status != "generated":
        cited_ids = outcome.get("rendered_cited_chunk_ids")
        displayed_ids = outcome.get("displayed_source_chunk_ids")
        if (
            outcome.get("rendered_cited_chunk_id_basis")
            != "direct_packet_card_chunk_id"
            or cited_ids != displayed_ids
        ):
            raise V3EvaluationError(f"{item_id} fallback citations are not packet-bound")
    timings = outcome.get("timings_ms")
    if not isinstance(timings, Mapping) or "authored_response_boundary" not in timings:
        raise V3EvaluationError(f"{item_id} generation timing boundary is missing")
    if not isinstance(outcome.get("citation_audit"), Mapping):
        raise V3EvaluationError(f"{item_id} generation citation audit is missing")
    return outcome


def require_complete_generation(
    cohort: PreparedV3Cohort,
    *,
    terminal_closure_base_dir: Path | None = None,
    terminal_closure_commit: str | None = None,
) -> None:
    missing = [
        _required_string(item, "id")
        for item in cohort.items
        if not (_item_dir(cohort.paths, _required_string(item, "id")) / "generation.json").is_file()
    ]
    if missing:
        raise V3EvaluationError(f"generation phase is incomplete: {missing}")
    freeze_sha256 = sha256_file(cohort.paths.instrument_freeze)
    for item in cohort.items:
        intent = {
            **_generation_intent(item, cohort.manifest),
            "instrument_freeze_sha256": freeze_sha256,
        }
        _validate_generation_pair(
            cohort,
            item=item,
            intent=intent,
            terminal_closure_base_dir=terminal_closure_base_dir,
            terminal_closure_commit=terminal_closure_commit,
        )


def _dev_answer(path: Path) -> str:
    payload = read_json_object(path)
    response = payload.get("response")
    answer = response.get("answer") if isinstance(response, Mapping) else None
    if not isinstance(answer, str) or not answer.strip():
        raise V3EvaluationError(f"development artifact has no answer: {path}")
    return answer


def _decomposition_paths(paths: V3Paths, item_id: str, *, development: bool) -> tuple[Path, Path]:
    parent = paths.root / ("development" if development else "items") / item_id
    return parent / "decomposition-intent.json", parent / "decomposition.json"


def _judge_failure_provider(
    capturing: ProviderCapturingClient,
    exc: Exception,
) -> Mapping[str, object] | None:
    provider = getattr(exc, "provider", None)
    if provider is not None:
        return asdict(provider)
    if not capturing.observations:
        return None
    observed = capturing.observations[-1]
    return {
        "id": observed.response_id,
        "model": observed.model,
        "created_at": observed.created_at,
        "system_fingerprint": observed.system_fingerprint,
        "status": observed.status,
    }


def _decomposition_outcome(
    *,
    item_id: str,
    answer_sha256: str,
    intent: Mapping[str, object],
    result: object | None,
    failure: Exception | None,
    capturing: ProviderCapturingClient,
    evidence: Mapping[str, object],
) -> dict[str, object]:
    if result is not None:
        parsed = getattr(result, "parsed")
        provider = asdict(getattr(result, "provider"))
        outcome: dict[str, object] = {
            "schema": V3_DECOMPOSITION_OUTCOME_SCHEMA,
            "item_id": item_id,
            "status": "valid",
            "answer_sha256": getattr(result, "answer_sha256"),
            "claim_count": len(parsed.claims),
            "claims": [claim.model_dump(mode="json") for claim in parsed.claims],
            "provider": provider,
        }
    else:
        assert failure is not None
        outcome = {
            "schema": V3_DECOMPOSITION_OUTCOME_SCHEMA,
            "item_id": item_id,
            "status": "technical_failure",
            "answer_sha256": answer_sha256,
            "failure_type": type(failure).__name__,
            "failure_code": str(
                getattr(failure, "failure_code", "provider_or_validation_failure")
            ),
            "provider": _judge_failure_provider(capturing, failure),
        }
    provider_value = outcome.get("provider")
    response_observed = bool(
        isinstance(provider_value, Mapping) and provider_value.get("id")
    )
    operation_error: str | None = None
    try:
        _require_operation_evidence(
            evidence,
            completed_response_required=(result is not None or response_observed),
            label=f"{item_id} decomposition",
        )
    except V3EvaluationError as exc:
        operation_error = str(exc)
    if operation_error is not None:
        outcome["status"] = "technical_failure"
        outcome["failure_type"] = "UsageEventContractFailure"
        outcome["failure_code"] = "usage_event_contract_failure"
        outcome["usage_event_contract_error"] = operation_error
        outcome.pop("claims", None)
        outcome.pop("claim_count", None)
    outcome.update(
        {
            "intent_sha256": canonical_json_sha256(intent),
            "provider_attempt_count": capturing.attempt_count,
            "operation_evidence": dict(evidence),
            "attempt_count": 1,
            "automatic_retries": 0,
        }
    )
    return outcome


def _validate_decomposition_pair(
    paths: V3Paths,
    *,
    item_id: str,
    intent: Mapping[str, object],
    development: bool,
    terminal_closure_base_dir: Path | None = None,
    terminal_closure_commit: str | None = None,
) -> Mapping[str, object]:
    intent_path, outcome_path = _decomposition_paths(
        paths,
        item_id,
        development=development,
    )
    if not intent_path.is_file() or read_json_object(intent_path) != dict(intent):
        raise V3EvaluationError(f"{item_id} decomposition intent is missing or changed")
    outcome = read_json_object(outcome_path)
    for field, expected in {
        "schema": V3_DECOMPOSITION_OUTCOME_SCHEMA,
        "item_id": item_id,
        "answer_sha256": intent["answer_sha256"],
        "intent_sha256": canonical_json_sha256(intent),
        "provider_attempt_count": 1,
        "attempt_count": 1,
        "automatic_retries": 0,
    }.items():
        if outcome.get(field) != expected:
            raise V3EvaluationError(f"{item_id} decomposition outcome changed {field}")
    status = outcome.get("status")
    if status not in {"valid", "technical_failure"}:
        raise V3EvaluationError(f"{item_id} decomposition status is invalid")
    instrument = intent.get("instrument")
    if not isinstance(instrument, Mapping):
        raise V3EvaluationError(f"{item_id} decomposition instrument is missing")
    current_evidence = _turn_operation_evidence(
        paths,
        turn_id=f"{item_id}:decomposition",
        expected_operation=str(instrument["operation"]),
    )
    if outcome.get("operation_evidence") != current_evidence:
        raise V3EvaluationError(f"{item_id} decomposition usage evidence changed")
    provider = outcome.get("provider")
    response_observed = bool(isinstance(provider, Mapping) and provider.get("id"))
    reserved_zero_event = (
        status == "technical_failure"
        and not response_observed
        and _reserved_zero_event_is_valid(
            paths,
            item_id=item_id,
            phase="decomposition",
            terminal_closure_base_dir=terminal_closure_base_dir,
            terminal_closure_commit=terminal_closure_commit,
        )
    )
    if not reserved_zero_event:
        _require_operation_evidence(
            current_evidence,
            completed_response_required=(status == "valid" or response_observed),
            label=f"{item_id} decomposition",
        )
    if status == "valid":
        claims = outcome.get("claims")
        if not isinstance(claims, list) or outcome.get("claim_count") != len(claims):
            raise V3EvaluationError(f"{item_id} decomposition claims are invalid")
        if not isinstance(provider, Mapping) or provider.get("model") != instrument.get("model"):
            raise V3EvaluationError(f"{item_id} decomposition provider model changed")
    elif "claims" in outcome or "claim_count" in outcome:
        raise V3EvaluationError(f"{item_id} failed decomposition contains scored claims")
    return outcome


def run_development_decomposition_phase(
    paths: V3Paths,
    *,
    source_root: Path,
    client: object,
    maximum_usd: Decimal = MASTER_COST_CAP_USD,
) -> None:
    require_diagnostic_cohort_open(paths)
    from archivist.evaluation.evaluation_decomposition_v2 import decompose_answer_claims_v2

    identity = dict(_decomposition_identity())
    for ordinal in range(1, 11):
        item_id = f"G{ordinal:03d}"
        answer = _dev_answer(source_root / f"{item_id}.json")
        intent_path, outcome_path = _decomposition_paths(paths, item_id, development=True)
        intent = {
            "schema": V3_DECOMPOSITION_INTENT_SCHEMA,
            "evaluation_id": EVALUATION_ID,
            "item_id": item_id,
            "answer_sha256": hashlib.sha256(answer.encode("utf-8")).hexdigest(),
            "instrument": identity,
            "input_boundary": "answer_only_no_gold_no_source_text",
            "attempt_count": 1,
            "automatic_retries": 0,
            "master_request_id": MASTER_REQUEST_ID,
        }
        if _intent_or_resume(intent_path=intent_path, outcome_path=outcome_path, intent=intent):
            _validate_decomposition_pair(
                paths,
                item_id=item_id,
                intent=intent,
                development=True,
            )
            continue
        capturing = _capturing_attempt_client(
            client,
            intent_path=intent_path,
            intent=intent,
        )
        result = None
        failure: Exception | None = None
        try:
            with master_usage_scope(
                paths,
                maximum_usd=maximum_usd,
                turn_id=f"{item_id}:decomposition",
            ):
                result = decompose_answer_claims_v2(capturing, answer=answer)
        except Exception as exc:
            if capturing.attempt_count == 0:
                raise
            failure = exc
        evidence = _turn_operation_evidence(
            paths,
            turn_id=f"{item_id}:decomposition",
            expected_operation=str(identity["operation"]),
        )
        outcome = _decomposition_outcome(
            item_id=item_id,
            answer_sha256=hashlib.sha256(answer.encode("utf-8")).hexdigest(),
            intent=intent,
            result=result,
            failure=failure,
            capturing=capturing,
            evidence=evidence,
        )
        write_json_no_overwrite(outcome_path, outcome)
        _validate_decomposition_pair(
            paths,
            item_id=item_id,
            intent=intent,
            development=True,
        )


def freeze_decomposition_instrument(paths: V3Paths) -> dict[str, object]:
    require_diagnostic_cohort_open(paths)
    outcomes: list[dict[str, object]] = []
    for ordinal in range(1, 11):
        item_id = f"G{ordinal:03d}"
        _, path = _decomposition_paths(paths, item_id, development=True)
        if not path.is_file():
            raise V3EvaluationError(f"development decomposition is missing: {item_id}")
        intent_path, _ = _decomposition_paths(paths, item_id, development=True)
        intent = read_json_object(intent_path)
        _validate_decomposition_pair(
            paths,
            item_id=item_id,
            intent=intent,
            development=True,
        )
        value = read_json_object(path)
        if value.get("status") != "valid":
            raise V3EvaluationError(f"development decomposition did not validate: {item_id}")
        outcomes.append(value)
    frozen = {
        "schema": V3_INSTRUMENT_FREEZE_SCHEMA,
        "evaluation_id": EVALUATION_ID,
        "instrument": dict(_decomposition_identity()),
        "development_item_ids": [f"G{ordinal:03d}" for ordinal in range(1, 11)],
        "valid_item_count": len(outcomes),
        "failed_item_count": 0,
        "outcome_sha256": {
            str(value["item_id"]): canonical_json_sha256(value) for value in outcomes
        },
        "frozen_at": datetime.now(UTC).isoformat(),
    }
    if paths.instrument_freeze.exists():
        existing = read_json_object(paths.instrument_freeze)
        comparable_existing = {key: value for key, value in existing.items() if key != "frozen_at"}
        comparable_expected = {key: value for key, value in frozen.items() if key != "frozen_at"}
        if comparable_existing != comparable_expected:
            raise V3EvaluationError("instrument freeze changed")
        return existing
    write_json_no_overwrite(paths.instrument_freeze, frozen)
    return frozen


def require_instrument_freeze(paths: V3Paths) -> Mapping[str, object]:
    if not paths.instrument_freeze.is_file():
        raise V3EvaluationError("decomposition instrument has not been frozen on G001-G010")
    value = read_json_object(paths.instrument_freeze)
    if value.get("instrument") != dict(_decomposition_identity()):
        raise V3EvaluationError("frozen decomposition instrument identity changed")
    if value.get("valid_item_count") != 10 or value.get("failed_item_count") != 0:
        raise V3EvaluationError("frozen development instrument did not validate all ten items")
    outcome_hashes = value.get("outcome_sha256")
    if not isinstance(outcome_hashes, Mapping):
        raise V3EvaluationError("frozen development outcome hashes are missing")
    for ordinal in range(1, 11):
        item_id = f"G{ordinal:03d}"
        intent_path, outcome_path = _decomposition_paths(paths, item_id, development=True)
        intent = read_json_object(intent_path)
        if intent.get("instrument") != dict(_decomposition_identity()):
            raise V3EvaluationError(f"frozen development intent changed: {item_id}")
        outcome = _validate_decomposition_pair(
            paths,
            item_id=item_id,
            intent=intent,
            development=True,
        )
        if outcome_hashes.get(item_id) != canonical_json_sha256(outcome):
            raise V3EvaluationError(f"frozen development outcome hash changed: {item_id}")
    return value


def run_held_out_decomposition_phase(
    cohort: PreparedV3Cohort,
    *,
    client: object,
    maximum_usd: Decimal = MASTER_COST_CAP_USD,
) -> None:
    require_diagnostic_cohort_open(cohort.paths)
    from archivist.evaluation.evaluation_decomposition_v2 import decompose_answer_claims_v2

    require_instrument_freeze(cohort.paths)
    require_complete_generation(cohort)
    identity = dict(_decomposition_identity())
    freeze_sha256 = sha256_file(cohort.paths.instrument_freeze)
    for item in cohort.items:
        item_id = _required_string(item, "id")
        generated = read_json_object(_item_dir(cohort.paths, item_id) / "generation.json")
        answer = _required_string(generated, "answer")
        intent_path, outcome_path = _decomposition_paths(cohort.paths, item_id, development=False)
        intent = {
            "schema": V3_DECOMPOSITION_INTENT_SCHEMA,
            "evaluation_id": EVALUATION_ID,
            "item_id": item_id,
            "answer_sha256": generated["answer_sha256"],
            "instrument": identity,
            "instrument_freeze_sha256": freeze_sha256,
            "input_boundary": "answer_only_no_gold_no_source_text",
            "attempt_count": 1,
            "automatic_retries": 0,
            "master_request_id": MASTER_REQUEST_ID,
        }
        if _intent_or_resume(intent_path=intent_path, outcome_path=outcome_path, intent=intent):
            _validate_decomposition_pair(
                cohort.paths,
                item_id=item_id,
                intent=intent,
                development=False,
            )
            continue
        capturing = _capturing_attempt_client(
            client,
            intent_path=intent_path,
            intent=intent,
        )
        result = None
        failure: Exception | None = None
        try:
            with master_usage_scope(cohort.paths, maximum_usd=maximum_usd, turn_id=f"{item_id}:decomposition"):
                result = decompose_answer_claims_v2(capturing, answer=answer)
        except Exception as exc:
            if capturing.attempt_count == 0:
                raise
            failure = exc
        evidence = _turn_operation_evidence(
            cohort.paths,
            turn_id=f"{item_id}:decomposition",
            expected_operation=str(identity["operation"]),
        )
        outcome = _decomposition_outcome(
            item_id=item_id,
            answer_sha256=str(generated["answer_sha256"]),
            intent=intent,
            result=result,
            failure=failure,
            capturing=capturing,
            evidence=evidence,
        )
        write_json_no_overwrite(outcome_path, outcome)
        _validate_decomposition_pair(
            cohort.paths,
            item_id=item_id,
            intent=intent,
            development=False,
        )
    require_complete_decomposition(cohort)


def require_complete_decomposition(cohort: PreparedV3Cohort) -> None:
    missing = []
    for item in cohort.items:
        item_id = _required_string(item, "id")
        _, path = _decomposition_paths(cohort.paths, item_id, development=False)
        if not path.is_file():
            missing.append(item_id)
    if missing:
        raise V3EvaluationError(f"decomposition phase is incomplete: {missing}")
    identity = dict(_decomposition_identity())
    freeze_sha256 = sha256_file(cohort.paths.instrument_freeze)
    for item in cohort.items:
        item_id = _required_string(item, "id")
        generated = read_json_object(_item_dir(cohort.paths, item_id) / "generation.json")
        intent = {
            "schema": V3_DECOMPOSITION_INTENT_SCHEMA,
            "evaluation_id": EVALUATION_ID,
            "item_id": item_id,
            "answer_sha256": generated["answer_sha256"],
            "instrument": identity,
            "instrument_freeze_sha256": freeze_sha256,
            "input_boundary": "answer_only_no_gold_no_source_text",
            "attempt_count": 1,
            "automatic_retries": 0,
            "master_request_id": MASTER_REQUEST_ID,
        }
        _validate_decomposition_pair(
            cohort.paths,
            item_id=item_id,
            intent=intent,
            development=False,
        )


def _validate_rubric_pair(
    cohort: PreparedV3Cohort,
    *,
    item: Mapping[str, object],
    intent: Mapping[str, object],
) -> Mapping[str, object]:
    item_id = _required_string(item, "id")
    root = _item_dir(cohort.paths, item_id)
    intent_path = root / "rubric-intent.json"
    outcome_path = root / "rubric.json"
    if not intent_path.is_file() or read_json_object(intent_path) != dict(intent):
        raise V3EvaluationError(f"{item_id} rubric intent is missing or changed")
    outcome = read_json_object(outcome_path)
    expected_attempts = int(intent["attempt_count"])
    for field, expected in {
        "schema": V3_RUBRIC_OUTCOME_SCHEMA,
        "item_id": item_id,
        "measurement_status": "exploratory_uncalibrated",
        "answer_sha256": intent["answer_sha256"],
        "decomposition_sha256": intent["decomposition_sha256"],
        "intent_sha256": canonical_json_sha256(intent),
        "provider_attempt_count": expected_attempts,
        "attempt_count": expected_attempts,
        "automatic_retries": 0,
    }.items():
        if outcome.get(field) != expected:
            raise V3EvaluationError(f"{item_id} rubric outcome changed {field}")
    status = outcome.get("status")
    allowed = {"scored", "technical_failure", "not_scored_decomposition_failure"}
    if status not in allowed:
        raise V3EvaluationError(f"{item_id} rubric status is invalid")
    current_evidence = _turn_operation_evidence(
        cohort.paths,
        turn_id=f"{item_id}:rubric",
        expected_operation="eval_item_rubric",
    )
    if outcome.get("operation_evidence") != current_evidence:
        raise V3EvaluationError(f"{item_id} rubric usage evidence changed")
    provider = outcome.get("provider")
    response_observed = bool(isinstance(provider, Mapping) and provider.get("id"))
    if expected_attempts:
        reserved_zero_event = (
            status == "technical_failure"
            and not response_observed
            and _reserved_zero_event_is_valid(
                cohort.paths,
                item_id=item_id,
                phase="rubric",
            )
        )
        if not reserved_zero_event:
            _require_operation_evidence(
                current_evidence,
                completed_response_required=(status == "scored" or response_observed),
                label=f"{item_id} rubric",
            )
    elif current_evidence["event_count"] != 0:
        raise V3EvaluationError(f"{item_id} unscored rubric recorded a provider event")
    if status == "scored":
        if not isinstance(outcome.get("coverage"), Mapping) or not isinstance(
            outcome.get("verdict"), Mapping
        ):
            raise V3EvaluationError(f"{item_id} scored rubric has no verdict")
        if not isinstance(provider, Mapping) or provider.get("model") != JUDGE_MODEL:
            raise V3EvaluationError(f"{item_id} rubric provider model changed")
    return outcome


def require_complete_rubric(cohort: PreparedV3Cohort) -> None:
    missing = []
    for item in cohort.items:
        item_id = _required_string(item, "id")
        if not (_item_dir(cohort.paths, item_id) / "rubric.json").is_file():
            missing.append(item_id)
    if missing:
        raise V3EvaluationError(f"rubric phase is incomplete: {missing}")
    for item in cohort.items:
        item_id = _required_string(item, "id")
        generated = read_json_object(_item_dir(cohort.paths, item_id) / "generation.json")
        decomposition = read_json_object(_item_dir(cohort.paths, item_id) / "decomposition.json")
        intent = {
            "schema": V3_RUBRIC_INTENT_SCHEMA,
            "evaluation_id": EVALUATION_ID,
            "item_id": item_id,
            "answer_sha256": generated["answer_sha256"],
            "decomposition_sha256": canonical_json_sha256(decomposition),
            "measurement_status": "exploratory_uncalibrated",
            "phase_precondition": "all_37_generation_and_decomposition_outcomes_sealed",
            "attempt_count": 1 if decomposition.get("status") == "valid" else 0,
            "automatic_retries": 0,
            "master_request_id": MASTER_REQUEST_ID,
        }
        _validate_rubric_pair(cohort, item=item, intent=intent)


def run_exploratory_rubric_phase(
    cohort: PreparedV3Cohort,
    *,
    client: object,
    maximum_usd: Decimal = MASTER_COST_CAP_USD,
) -> None:
    require_diagnostic_cohort_open(cohort.paths)
    from archivist.evaluation.evaluation_decomposition_v2 import (
        aggregate_gold_claim_coverage,
        judge_item_rubric_v2,
    )
    from archivist.evaluation.evaluation_judge import AtomicClaim, ClaimDecomposition

    require_complete_generation(cohort)
    require_complete_decomposition(cohort)
    for item in cohort.items:
        item_id = _required_string(item, "id")
        generated = read_json_object(_item_dir(cohort.paths, item_id) / "generation.json")
        decomposition = read_json_object(_item_dir(cohort.paths, item_id) / "decomposition.json")
        root = _item_dir(cohort.paths, item_id)
        intent_path = root / "rubric-intent.json"
        outcome_path = root / "rubric.json"
        intent = {
            "schema": V3_RUBRIC_INTENT_SCHEMA,
            "evaluation_id": EVALUATION_ID,
            "item_id": item_id,
            "answer_sha256": generated["answer_sha256"],
            "decomposition_sha256": canonical_json_sha256(decomposition),
            "measurement_status": "exploratory_uncalibrated",
            "phase_precondition": "all_37_generation_and_decomposition_outcomes_sealed",
            "attempt_count": 1 if decomposition.get("status") == "valid" else 0,
            "automatic_retries": 0,
            "master_request_id": MASTER_REQUEST_ID,
        }
        if _intent_or_resume(intent_path=intent_path, outcome_path=outcome_path, intent=intent):
            _validate_rubric_pair(cohort, item=item, intent=intent)
            continue
        if decomposition.get("status") != "valid":
            write_json_no_overwrite(intent_path, intent)
            write_json_no_overwrite(
                outcome_path,
                {
                    "schema": V3_RUBRIC_OUTCOME_SCHEMA,
                    "item_id": item_id,
                    "status": "not_scored_decomposition_failure",
                    "measurement_status": "exploratory_uncalibrated",
                    "answer_sha256": generated["answer_sha256"],
                    "decomposition_sha256": canonical_json_sha256(decomposition),
                    "intent_sha256": canonical_json_sha256(intent),
                    "provider_attempt_count": 0,
                    "operation_evidence": _turn_operation_evidence(
                        cohort.paths,
                        turn_id=f"{item_id}:rubric",
                        expected_operation="eval_item_rubric",
                    ),
                    "attempt_count": 0,
                    "automatic_retries": 0,
                },
            )
            _validate_rubric_pair(cohort, item=item, intent=intent)
            continue
        claims = ClaimDecomposition(
            claims=[AtomicClaim.model_validate(value) for value in decomposition["claims"]]
        )
        rubric = build_item_rubric_input(
            question=_required_string(item, "question"),
            gold_item=item,
        )
        capturing = _capturing_attempt_client(
            client,
            intent_path=intent_path,
            intent=intent,
        )
        result = None
        failure: Exception | None = None
        try:
            with master_usage_scope(cohort.paths, maximum_usd=maximum_usd, turn_id=f"{item_id}:rubric"):
                result = judge_item_rubric_v2(
                    capturing,
                    answer=_required_string(generated, "answer"),
                    decomposition=claims,
                    rubric=rubric,
                )
        except Exception as exc:
            if capturing.attempt_count == 0:
                raise
            failure = exc
        evidence = _turn_operation_evidence(
            cohort.paths,
            turn_id=f"{item_id}:rubric",
            expected_operation="eval_item_rubric",
        )
        if result is not None:
            coverage = aggregate_gold_claim_coverage(rubric=rubric, verdict=result.parsed)
            outcome: dict[str, object] = {
                "schema": V3_RUBRIC_OUTCOME_SCHEMA,
                "item_id": item_id,
                "status": "scored",
                "measurement_status": "exploratory_uncalibrated",
                "formal_or_owner_adjudicated": False,
                "verdict": result.parsed.model_dump(mode="json"),
                "coverage": asdict(coverage),
                "provider": asdict(result.provider),
            }
        else:
            assert failure is not None
            outcome = {
                "schema": V3_RUBRIC_OUTCOME_SCHEMA,
                "item_id": item_id,
                "status": "technical_failure",
                "measurement_status": "exploratory_uncalibrated",
                "failure_type": type(failure).__name__,
                "provider": _judge_failure_provider(capturing, failure),
            }
        provider = outcome.get("provider")
        response_observed = bool(isinstance(provider, Mapping) and provider.get("id"))
        try:
            _require_operation_evidence(
                evidence,
                completed_response_required=(result is not None or response_observed),
                label=f"{item_id} rubric",
            )
        except V3EvaluationError as exc:
            outcome["status"] = "technical_failure"
            outcome["failure_type"] = "UsageEventContractFailure"
            outcome["usage_event_contract_error"] = str(exc)
            outcome.pop("verdict", None)
            outcome.pop("coverage", None)
        outcome.update(
            {
                "answer_sha256": generated["answer_sha256"],
                "decomposition_sha256": canonical_json_sha256(decomposition),
                "intent_sha256": canonical_json_sha256(intent),
                "provider_attempt_count": capturing.attempt_count,
                "operation_evidence": evidence,
                "attempt_count": 1,
                "automatic_retries": 0,
            }
        )
        write_json_no_overwrite(outcome_path, outcome)
        _validate_rubric_pair(cohort, item=item, intent=intent)
    require_complete_rubric(cohort)


def _percentile(values: Sequence[float], proportion: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    rank = max(0, min(len(ordered) - 1, math.ceil(proportion * len(ordered)) - 1))
    return ordered[rank]


def _phase_pair_inventory(
    paths: V3Paths,
    *,
    item_ids: Sequence[str],
    phase: str,
    development: bool = False,
) -> dict[str, object]:
    pairs: dict[str, object] = {}
    for item_id in item_ids:
        if phase == "generation":
            parent = _item_dir(paths, item_id)
            intent_path = parent / "generation-intent.json"
            outcome_path = parent / "generation.json"
        elif phase == "decomposition":
            intent_path, outcome_path = _decomposition_paths(
                paths,
                item_id,
                development=development,
            )
        elif phase == "rubric":
            parent = _item_dir(paths, item_id)
            intent_path = parent / "rubric-intent.json"
            outcome_path = parent / "rubric.json"
        else:
            raise V3EvaluationError(f"unknown inventory phase: {phase}")
        if not intent_path.is_file() or not outcome_path.is_file():
            raise V3EvaluationError(f"{item_id} {phase} artifact pair is incomplete")
        pairs[item_id] = {
            "intent_file_sha256": sha256_file(intent_path),
            "outcome_file_sha256": sha256_file(outcome_path),
        }
    return {
        "item_count": len(pairs),
        "item_ids": list(pairs),
        "artifact_pair_map_sha256": canonical_json_sha256(pairs),
    }


def _sealed_cohort_item_ids(paths: V3Paths) -> list[str]:
    manifest = read_json_object(paths.cohort_manifest)
    items = manifest.get("items")
    if not isinstance(items, list):
        raise V3EvaluationError("sealed cohort manifest has no item identities")
    item_ids = [
        _required_string(value, "id")
        for value in items
        if isinstance(value, Mapping)
    ]
    if (
        len(item_ids) != EXPECTED_ITEM_COUNT
        or len(item_ids) != len(set(item_ids))
        or len(item_ids) != len(items)
    ):
        raise V3EvaluationError("sealed cohort manifest item identities changed")
    return item_ids


def _diagnostic_artifact_inventory(paths: V3Paths) -> dict[str, object]:
    generation_ids = _sealed_cohort_item_ids(paths)
    development_ids = [f"G{ordinal:03d}" for ordinal in range(1, 11)]
    ambiguity_files = {
        paths.ambiguity_continuation.name: sha256_file(paths.ambiguity_continuation),
        **{
            f"{paths.ambiguity_entries.name}/{path.name}": sha256_file(path)
            for path in _ambiguity_entry_files(paths)
        },
    }
    return {
        "cohort_manifest_file_sha256": sha256_file(paths.cohort_manifest),
        "instrument_freeze_file_sha256": sha256_file(paths.instrument_freeze),
        "usage_ledger_file_sha256": sha256_file(paths.ledger),
        "development_decomposition": _phase_pair_inventory(
            paths,
            item_ids=development_ids,
            phase="decomposition",
            development=True,
        ),
        "generation": _phase_pair_inventory(
            paths,
            item_ids=generation_ids,
            phase="generation",
        ),
        "held_out_decomposition": _phase_pair_inventory(
            paths,
            item_ids=DIAGNOSTIC_DECOMPOSITION_ITEM_IDS,
            phase="decomposition",
        ),
        "rubric": {
            "item_count": 0,
            "item_ids": [],
            "artifact_pair_map_sha256": canonical_json_sha256({}),
        },
        "ambiguity_continuations": {
            "file_count": len(ambiguity_files),
            "file_map_sha256": canonical_json_sha256(ambiguity_files),
        },
    }


def _validate_diagnostic_terminal_state(
    cohort: PreparedV3Cohort,
    *,
    base_dir: Path,
) -> dict[str, object]:
    closure_commit = _git_commit(base_dir)
    validate_terminal_closure_continuation(
        cohort.paths,
        base_dir=base_dir,
        closure_commit=closure_commit,
    )
    require_complete_generation(
        cohort,
        terminal_closure_base_dir=base_dir,
        terminal_closure_commit=closure_commit,
    )
    require_instrument_freeze(cohort.paths)
    chain = _ambiguity_chain_state(cohort.paths)
    reservations = chain["reservations"]
    if (
        len(reservations) != 11
        or reservations[-1]["turn_id"] != "H014:decomposition"
        or chain["cumulative_reserved_nano_usd"] != 3_510_393_750
    ):
        raise V3EvaluationError(
            "diagnostic closure requires the sealed H014 decomposition ambiguity reserve"
        )

    present_decompositions: list[str] = []
    present_rubrics: list[str] = []
    for item in cohort.items:
        item_id = _required_string(item, "id")
        decomp_intent, decomp_outcome = _decomposition_paths(
            cohort.paths,
            item_id,
            development=False,
        )
        if decomp_intent.exists() != decomp_outcome.exists():
            raise V3EvaluationError(f"{item_id} decomposition artifact pair is incomplete")
        if decomp_outcome.exists():
            intent = read_json_object(decomp_intent)
            _validate_decomposition_pair(
                cohort.paths,
                item_id=item_id,
                intent=intent,
                development=False,
                terminal_closure_base_dir=base_dir,
                terminal_closure_commit=closure_commit,
            )
            present_decompositions.append(item_id)
        rubric_intent = _item_dir(cohort.paths, item_id) / "rubric-intent.json"
        rubric_outcome = _item_dir(cohort.paths, item_id) / "rubric.json"
        if rubric_intent.exists() != rubric_outcome.exists():
            raise V3EvaluationError(f"{item_id} rubric artifact pair is incomplete")
        if rubric_outcome.exists():
            present_rubrics.append(item_id)
    if tuple(present_decompositions) != DIAGNOSTIC_DECOMPOSITION_ITEM_IDS:
        raise V3EvaluationError(
            "diagnostic closure requires exactly H001-H014 decomposition outcomes"
        )
    if present_rubrics:
        raise V3EvaluationError("diagnostic closure requires the rubric phase to be unstarted")
    master_budget_state(cohort.paths.ledger)
    return chain


def _master_usage_event_count(path: Path) -> int:
    if not path.exists():
        return 0
    with sqlite3.connect(path) as connection:
        return int(
            connection.execute(
                "SELECT COUNT(*) FROM usage_events WHERE request_id = ?",
                (MASTER_REQUEST_ID,),
            ).fetchone()[0]
        )


def build_diagnostic_partial_summary(
    cohort: PreparedV3Cohort,
    *,
    base_dir: Path,
) -> dict[str, object]:
    """Build a public-safe terminal summary without pretending scoring completed."""

    chain = _validate_diagnostic_terminal_state(cohort, base_dir=base_dir)
    generations = [
        read_json_object(_item_dir(cohort.paths, _required_string(item, "id")) / "generation.json")
        for item in cohort.items
    ]
    decompositions = [
        read_json_object(_item_dir(cohort.paths, item_id) / "decomposition.json")
        for item_id in DIAGNOSTIC_DECOMPOSITION_ITEM_IDS
    ]
    latencies = [
        float(value["timings_ms"]["authored_response_boundary"])
        for value in generations
    ]
    statuses = Counter(str(value["status"]) for value in generations)
    dispositions = Counter(
        str(value.get("disposition") or "not_applicable_fallback")
        for value in generations
    )
    failure_codes = Counter(
        str(value["failure_code"])
        for value in generations
        if value.get("failure_code") is not None
    )
    citation_fields = (
        "well_formed_group_count",
        "source_reference_count",
        "malformed_bracket_token_count",
        "resolvable_group_count",
        "resolvable_reference_count",
        "out_of_range_reference_count",
    )
    citations = {
        field: sum(int(value["citation_audit"][field]) for value in generations)
        for field in citation_fields
    }
    retrieval: dict[str, object] = {}
    for label in (*[f"primary_at_{k}" for k in K_VALUES], "finalized", "dossier", "cited"):
        scored = []
        for value in generations:
            if label.startswith("primary_at_"):
                k = label.removeprefix("primary_at_")
                metrics = value["retrieval"]["primary_by_k"][k]["metrics"]
            else:
                metrics = value["retrieval"][label]["metrics"]
            if metrics["recall"] is not None:
                scored.append(metrics)
        essential_total = sum(int(value["essential_claim_count"]) for value in scored)
        retrieval[label] = {
            "applicable_items": len(scored),
            "macro_recall": (
                sum(float(value["recall"]) for value in scored) / len(scored)
                if scored
                else None
            ),
            "hit_rate": (
                sum(bool(value["hit"]) for value in scored) / len(scored)
                if scored
                else None
            ),
            "essential_claim_context_coverage": (
                sum(int(value["covered_essential_claim_count"]) for value in scored)
                / essential_total
                if essential_total
                else None
            ),
        }
    retrieval["fallbacks"] = {
        "raw_primary_fallback_item_count": sum(
            bool(value["retrieval"]["fallbacks"]["raw_primary_fallback_used"])
            for value in generations
        ),
        "fusion_pool_fallback_item_count": sum(
            bool(value["retrieval"]["fallbacks"]["fusion_pool_fallback_used"])
            for value in generations
        ),
    }

    valid_claims = [
        claim
        for value in decompositions
        if value.get("status") == "valid"
        for claim in value.get("claims", [])
        if isinstance(claim, Mapping)
    ]
    cited_claim_count = sum(bool(claim.get("cited_sources")) for claim in valid_claims)
    decomp_statuses = Counter(str(value["status"]) for value in decompositions)
    reserved_turn_ids = {
        str(value["turn_id"])
        for value in chain["reservations"]
        if isinstance(value, Mapping)
    }
    zero_event_decomposition_count = sum(
        f"{value['item_id']}:decomposition" in reserved_turn_ids
        for value in decompositions
    )
    budget = master_budget_state(cohort.paths.ledger)
    accounted_worst_case_nano = (
        int(budget["tracked_spend_nano_usd"])
        + int(budget["ambiguity_reserve_nano_usd"])
    )
    return {
        "schema": V3_DIAGNOSTIC_PARTIAL_SUMMARY_SCHEMA,
        "evaluation_id": EVALUATION_ID,
        "classification": COHORT_CLASSIFICATION,
        "terminal_status": "closed_incomplete_timeout_diagnostic",
        "closure_reason": (
            "The cohort was stopped after generation exposed a material timeout/fallback "
            "failure mode; unfinished scoring is intentionally unavailable."
        ),
        "product_commit": PRODUCT_COMMIT,
        "cohort_harness_commit": cohort.manifest["system_under_test"]["harness_commit"],
        "phase_completeness": {
            "generation_outcomes": len(generations),
            "decomposition_outcomes": len(decompositions),
            "rubric_outcomes": 0,
            "expected_each": EXPECTED_ITEM_COUNT,
            "all_required_phases_complete": False,
            "next_unattempted_decomposition_item_id": "H015",
        },
        "generation": {
            "status_counts": dict(statuses),
            "disposition_counts": dict(dispositions),
            "failure_code_counts": dict(failure_codes),
            "fallback_count": statuses["essential_fallback"],
            "success_count": statuses["generated"],
            "attempt_count": sum(int(value["attempt_count"]) for value in generations),
            "automatic_retries": 0,
            "query_embedding_provider_operations": 0,
        },
        "authored_response_boundary_wall_time_ms": {
            "count": len(latencies),
            "mean": sum(latencies) / len(latencies) if latencies else None,
            "median": median(latencies) if latencies else None,
            "p95_nearest_rank": _percentile(latencies, 0.95),
            "minimum": min(latencies) if latencies else None,
            "maximum": max(latencies) if latencies else None,
            "scope": (
                "request construction plus provider wait, SDK structured parsing, and local "
                "validation/rendering; retrieval excluded"
            ),
        },
        "retrieval": retrieval,
        "citation_syntax_and_local_resolvability": {
            **citations,
            "answer_scope": "all rendered answers, including Essential fallbacks",
            "not_measured": "semantic entailment, source correctness, or faithfulness",
        },
        "citation_completeness": {
            "cited_factual_claims": cited_claim_count,
            "decomposed_factual_claims": len(valid_claims),
            "rate": cited_claim_count / len(valid_claims) if valid_claims else None,
            "scope": "only the nine schema-valid exact-text decompositions",
        },
        "cited_chunk_gold_location_overlap": {
            "matches": sum(
                int(value["cited_source_gold_location_matches"]) for value in generations
            ),
            "total": sum(
                int(value["cited_source_gold_location_total"]) for value in generations
            ),
            "definition": (
                "mechanical cited-chunk overlap with locked gold locations; not entailment"
            ),
        },
        "decomposition": {
            "attempt_count": len(decompositions),
            "status_counts": dict(decomp_statuses),
            "valid_count": decomp_statuses["valid"],
            "technical_failure_count": decomp_statuses["technical_failure"],
            "zero_event_technical_failure_count": zero_event_decomposition_count,
            "provider_observed_validation_failure_count": (
                decomp_statuses["technical_failure"] - zero_event_decomposition_count
            ),
            "unattempted_count": EXPECTED_ITEM_COUNT - len(decompositions),
        },
        "gold_claim_coverage": {
            "measurement_status": "not_run",
            "scored_item_count": 0,
            "rate": None,
            "reason": "rubric phase intentionally never started",
        },
        "social_behavior": {
            "measurement_status": "not_run",
            "case_count": 0,
        },
        "cost": {
            "owner_authorized_cap_nano_usd": MASTER_COST_CAP_NANO_USD,
            "recorded_tracked_spend_nano_usd": budget["tracked_spend_nano_usd"],
            "recorded_tracked_spend_usd_exact": budget["tracked_spend_usd_exact"],
            "ambiguity_reservation_count": budget["ambiguity_reservation_count"],
            "cumulative_ambiguity_reserved_nano_usd": budget[
                "ambiguity_reserve_nano_usd"
            ],
            "cumulative_ambiguity_reserved_usd_exact": budget[
                "ambiguity_reserve_usd_exact"
            ],
            "recorded_plus_ambiguity_reserve_nano_usd": accounted_worst_case_nano,
            "recorded_plus_ambiguity_reserve_usd_exact": (
                f"{Decimal(accounted_worst_case_nano) / Decimal(1_000_000_000):.9f}"
            ),
            "recorded_provider_usage_event_count": _master_usage_event_count(
                cohort.paths.ledger
            ),
            "unknown_actual_cost_turn_ids": sorted(reserved_turn_ids),
        },
        "privacy": {
            "contains_questions": False,
            "contains_answers": False,
            "contains_manuscript_text": False,
            "contains_provider_response_metadata": False,
        },
        "limitations": [
            "The reused locked benchmark is not a pristine held-out cohort.",
            "Gold-claim coverage and rubric faithfulness are unavailable because scoring did not run.",
            "Reserved zero-event cost is conservative exposure, not confirmed provider billing.",
            "This partial cohort diagnoses timeout behavior and is not a complete quality evaluation.",
        ],
    }


def validate_diagnostic_closure(paths: V3Paths) -> dict[str, object]:
    closure = read_json_object(paths.diagnostic_closure)
    summary = read_json_object(paths.diagnostic_partial_summary)
    if (
        closure.get("schema") != V3_DIAGNOSTIC_CLOSURE_SCHEMA
        or closure.get("evaluation_id") != EVALUATION_ID
        or closure.get("terminal_status") != "closed_incomplete_timeout_diagnostic"
        or closure.get("paid_phases_permanently_disabled") is not True
        or closure.get("partial_summary_file_sha256")
        != sha256_file(paths.diagnostic_partial_summary)
        or closure.get("partial_summary_canonical_sha256")
        != canonical_json_sha256(summary)
        or closure.get("sealed_artifact_inventory")
        != _diagnostic_artifact_inventory(paths)
    ):
        raise V3EvaluationError("diagnostic closure identity changed")
    return closure


def close_diagnostic_cohort(
    cohort: PreparedV3Cohort,
    *,
    base_dir: Path,
) -> dict[str, object]:
    """Seal the stopped cohort without a retry or any provider operation."""

    if cohort.paths.diagnostic_closure.exists():
        validate_diagnostic_closure(cohort.paths)
        return read_json_object(cohort.paths.diagnostic_partial_summary)
    summary = build_diagnostic_partial_summary(cohort, base_dir=base_dir)
    write_or_validate_json(cohort.paths.diagnostic_partial_summary, summary)
    inventory = _diagnostic_artifact_inventory(cohort.paths)
    closure = {
        "schema": V3_DIAGNOSTIC_CLOSURE_SCHEMA,
        "evaluation_id": EVALUATION_ID,
        "terminal_status": "closed_incomplete_timeout_diagnostic",
        "closure_reason_code": "material_authoring_timeout_fallback_rate",
        "closed_at": datetime.now(UTC).isoformat(),
        "closure_harness_commit": _git_commit(base_dir),
        "partial_summary_file": cohort.paths.diagnostic_partial_summary.name,
        "partial_summary_file_sha256": sha256_file(
            cohort.paths.diagnostic_partial_summary
        ),
        "partial_summary_canonical_sha256": canonical_json_sha256(summary),
        "sealed_artifact_inventory": inventory,
        "paid_phases_permanently_disabled": True,
        "provider_operations_during_closure": 0,
        "retries_during_closure": 0,
        "resume_turn_id": None,
        "privacy": {
            "contains_questions": False,
            "contains_answers": False,
            "contains_manuscript_text": False,
            "contains_provider_response_metadata": False,
        },
    }
    write_json_no_overwrite(cohort.paths.diagnostic_closure, closure)
    validate_diagnostic_closure(cohort.paths)
    return summary


def read_closed_diagnostic_summary(paths: V3Paths) -> dict[str, object]:
    validate_diagnostic_closure(paths)
    return read_json_object(paths.diagnostic_partial_summary)


def build_public_summary(cohort: PreparedV3Cohort) -> dict[str, object]:
    require_complete_generation(cohort)
    require_complete_decomposition(cohort)
    require_complete_rubric(cohort)
    generations = [
        read_json_object(_item_dir(cohort.paths, _required_string(item, "id")) / "generation.json")
        for item in cohort.items
    ]
    decompositions = []
    rubrics = []
    for item in cohort.items:
        item_id = _required_string(item, "id")
        decomp = _item_dir(cohort.paths, item_id) / "decomposition.json"
        rubric = _item_dir(cohort.paths, item_id) / "rubric.json"
        decompositions.append(read_json_object(decomp))
        rubrics.append(read_json_object(rubric))
    latencies = [
        float(value["timings_ms"]["authored_response_boundary"])
        for value in generations
    ]
    statuses = Counter(str(value["status"]) for value in generations)
    dispositions = Counter(
        str(value.get("disposition") or "not_applicable_fallback")
        for value in generations
    )
    failure_codes = Counter(
        str(value["failure_code"])
        for value in generations
        if value.get("failure_code") is not None
    )
    citation_fields = (
        "well_formed_group_count",
        "source_reference_count",
        "malformed_bracket_token_count",
        "resolvable_group_count",
        "resolvable_reference_count",
        "out_of_range_reference_count",
    )
    citations = {
        field: sum(int(value["citation_audit"][field]) for value in generations)
        for field in citation_fields
    }
    retrieval: dict[str, object] = {}
    for label in (*[f"primary_at_{k}" for k in K_VALUES], "finalized", "dossier", "cited"):
        scored = []
        for value in generations:
            if label.startswith("primary_at_"):
                k = label.removeprefix("primary_at_")
                metrics = value["retrieval"]["primary_by_k"][k]["metrics"]
            else:
                metrics = value["retrieval"][label]["metrics"]
            if metrics["recall"] is not None:
                scored.append(metrics)
        retrieval[label] = {
            "applicable_items": len(scored),
            "macro_recall": (
                sum(float(metrics["recall"]) for metrics in scored) / len(scored)
                if scored
                else None
            ),
            "hit_rate": (
                sum(bool(metrics["hit"]) for metrics in scored) / len(scored)
                if scored
                else None
            ),
            "essential_claim_context_coverage": (
                sum(int(metrics["covered_essential_claim_count"]) for metrics in scored)
                / sum(int(metrics["essential_claim_count"]) for metrics in scored)
                if sum(int(metrics["essential_claim_count"]) for metrics in scored)
                else None
            ),
        }
    retrieval["fallbacks"] = {
        "raw_primary_fallback_item_count": sum(
            bool(value["retrieval"]["fallbacks"]["raw_primary_fallback_used"])
            for value in generations
        ),
        "fusion_pool_fallback_item_count": sum(
            bool(value["retrieval"]["fallbacks"]["fusion_pool_fallback_used"])
            for value in generations
        ),
    }
    retrieval["displacement_counts"] = dict(
        sum(
            (
                Counter(value["retrieval"]["displacement_counts"])
                for value in generations
            ),
            Counter(),
        )
    )
    coverage_rows = [value["coverage"] for value in rubrics if value.get("status") == "scored"]
    valid_claims = [
        claim
        for value in decompositions
        if value.get("status") == "valid"
        for claim in value.get("claims", [])
        if isinstance(claim, Mapping)
    ]
    cited_claim_count = sum(bool(claim.get("cited_sources")) for claim in valid_claims)
    all_total = sum(int(value["all_total"]) for value in coverage_rows)
    all_present = sum(int(value["all_present"]) for value in coverage_rows)
    essential_total = sum(int(value["essential_total"]) for value in coverage_rows)
    essential_present = sum(int(value["essential_present"]) for value in coverage_rows)
    item_by_id = {_required_string(item, "id"): item for item in cohort.items}
    rubric_by_id = {str(value["item_id"]): value for value in rubrics}
    by_stratum: dict[str, object] = {}
    for stratum in sorted({_required_string(item, "stratum") for item in cohort.items}):
        stratum_generations = [
            value
            for value in generations
            if _required_string(item_by_id[str(value["item_id"])], "stratum") == stratum
        ]
        context_metrics = [
            value["retrieval"]["finalized"]["metrics"]
            for value in stratum_generations
            if value["retrieval"]["finalized"]["metrics"]["recall"] is not None
        ]
        stratum_coverages = [
            rubric_by_id[str(value["item_id"])]["coverage"]
            for value in stratum_generations
            if str(value["item_id"]) in rubric_by_id
            and rubric_by_id[str(value["item_id"])].get("status") == "scored"
        ]
        stratum_all_total = sum(int(value["all_total"]) for value in stratum_coverages)
        stratum_all_present = sum(int(value["all_present"]) for value in stratum_coverages)
        by_stratum[stratum] = {
            "item_count": len(stratum_generations),
            "generation_fallback_count": sum(
                value["status"] == "essential_fallback" for value in stratum_generations
            ),
            "authored_response_boundary_latency_median_ms": median(
                [
                    float(value["timings_ms"]["authored_response_boundary"])
                    for value in stratum_generations
                ]
            ),
            "finalized_context_macro_recall": (
                sum(float(value["recall"]) for value in context_metrics)
                / len(context_metrics)
                if context_metrics
                else None
            ),
            "exploratory_gold_claim_present_rate": (
                stratum_all_present / stratum_all_total if stratum_all_total else None
            ),
        }
    ledger = UsageLedger(cohort.paths.ledger)
    usage = ledger.summary(recent_limit=0) if cohort.paths.ledger.exists() else None
    budget = master_budget_state(cohort.paths.ledger)
    accounted_worst_case_nano = (
        int(budget["tracked_spend_nano_usd"])
        + int(budget["ambiguity_reserve_nano_usd"])
    )
    chain = _ambiguity_chain_state(cohort.paths)
    ambiguity_items = [
        {
            "sequence": value["sequence"],
            "item_id": value["item_id"],
            "turn_id": value["turn_id"],
            "phase": value["phase"],
            "operation": value["operation"],
            "provider_boundary_attempt_count": 1,
            "provider_response_observed": False,
            "usage_event_count": 0,
            "retried": False,
            "projected_worst_case_reserved_nano_usd": value[
                "projected_worst_case_reserved_nano_usd"
            ],
            "cumulative_reserved_nano_usd": value[
                "cumulative_reserved_nano_usd"
            ],
            "effective_tracked_ceiling_nano_usd": value[
                "effective_tracked_ceiling_nano_usd"
            ],
            "recovery_harness_commit": value["recovery_harness_commit"],
            "continuation_file_sha256": value["continuation_file_sha256"],
        }
        for value in chain["reservations"]
        if isinstance(value, Mapping)
    ]
    return {
        "schema": V3_PUBLIC_SUMMARY_SCHEMA,
        "evaluation_id": EVALUATION_ID,
        "classification": COHORT_CLASSIFICATION,
        "product_commit": PRODUCT_COMMIT,
        "harness_commit": cohort.manifest["system_under_test"]["harness_commit"],
        "ambiguity_continuations": {
            "schema": V3_AMBIGUITY_CONTINUATION_CHAIN_SCHEMA,
            "original_harness_commit": ORIGINAL_HARNESS_COMMIT,
            "reservation_count": len(ambiguity_items),
            "reservations": ambiguity_items,
            "cumulative_reserved_nano_usd": chain[
                "cumulative_reserved_nano_usd"
            ],
            "effective_tracked_ceiling_nano_usd": chain[
                "effective_tracked_ceiling_nano_usd"
            ],
            "tail_recovery_harness_commit": chain[
                "tail_recovery_harness_commit"
            ],
        },
        "item_count": len(generations),
        "phase_completeness": {
            "generation_outcomes": len(generations),
            "decomposition_outcomes": len(decompositions),
            "rubric_outcomes": len(rubrics),
            "expected_each": EXPECTED_ITEM_COUNT,
            "all_required_phases_complete": (
                len(generations)
                == len(decompositions)
                == len(rubrics)
                == EXPECTED_ITEM_COUNT
            ),
        },
        "generation": {
            "status_counts": dict(statuses),
            "disposition_counts": dict(dispositions),
            "failure_code_counts": dict(failure_codes),
            "fallback_count": statuses["essential_fallback"],
            "delivered_essential_fallback_count": sum(
                value.get("delivered_answer_status") == "essential_fallback"
                for value in generations
            ),
            "attempt_count": sum(int(value["attempt_count"]) for value in generations),
            "automatic_retries": 0,
            "query_embedding_provider_operations": 0,
        },
        "authored_response_boundary_wall_time_ms": {
            "count": len(latencies),
            "median": median(latencies) if latencies else None,
            "p95_nearest_rank": _percentile(latencies, 0.95),
            "minimum": min(latencies) if latencies else None,
            "maximum": max(latencies) if latencies else None,
            "scope": (
                "request construction plus provider wait, SDK structured parsing, and local "
                "authored-response validation/rendering; cached-vector retrieval and dossier "
                "construction excluded; not a provider-only or end-to-end latency metric"
            ),
        },
        "retrieval": retrieval,
        "by_stratum": by_stratum,
        "citation_syntax_and_local_resolvability": {
            **citations,
            "answer_scope": "all rendered answers, including Essential fallbacks",
            "not_measured": "semantic entailment, source correctness, or faithfulness",
        },
        "citation_completeness": {
            "cited_factual_claims": cited_claim_count,
            "decomposed_factual_claims": len(valid_claims),
            "rate": (
                cited_claim_count / len(valid_claims) if valid_claims else None
            ),
            "scope": "only schema-valid exact-text decompositions",
        },
        "cited_chunk_gold_location_overlap": {
            "matches": sum(int(value["cited_source_gold_location_matches"]) for value in generations),
            "total": sum(int(value["cited_source_gold_location_total"]) for value in generations),
            "definition": (
                "mechanical overlap between locally resolved cited chunk IDs and the gold "
                "relevant_chunk_ids set; not citation entailment or semantic accuracy"
            ),
        },
        "decomposition": {
            "outcome_count": len(decompositions),
            "valid_count": sum(value.get("status") == "valid" for value in decompositions),
            "technical_failure_count": sum(
                value.get("status") == "technical_failure" for value in decompositions
            ),
        },
        "gold_claim_coverage": {
            "measurement_status": "exploratory_uncalibrated",
            "formal_or_owner_adjudicated": False,
            "scored_item_count": len(coverage_rows),
            "all_claims_present": all_present,
            "all_claims_total": all_total,
            "all_claim_present_rate": all_present / all_total if all_total else None,
            "essential_claims_present": essential_present,
            "essential_claims_total": essential_total,
            "essential_claim_present_rate": (
                essential_present / essential_total if essential_total else None
            ),
            "must_not_claim_asserted": sum(
                int(value["must_not_claim_asserted"]) for value in coverage_rows
            ),
        },
        "cost": {
            "maximum_total_usd": float(MASTER_COST_CAP_USD),
            "owner_authorized_cap_nano_usd": budget[
                "owner_authorized_cap_nano_usd"
            ],
            "owner_authorized_cap_usd_exact": budget[
                "owner_authorized_cap_usd_exact"
            ],
            "cumulative_ambiguity_reserved_nano_usd": budget[
                "ambiguity_reserve_nano_usd"
            ],
            "cumulative_ambiguity_reserved_usd_exact": budget[
                "ambiguity_reserve_usd_exact"
            ],
            "ambiguity_reservation_count": budget["ambiguity_reservation_count"],
            "ambiguity_reservations": ambiguity_items,
            "effective_tracked_ceiling_nano_usd": budget[
                "effective_tracked_ceiling_nano_usd"
            ],
            "effective_tracked_ceiling_usd_exact": budget[
                "effective_tracked_ceiling_usd_exact"
            ],
            "recorded_tracked_spend_nano_usd": budget["tracked_spend_nano_usd"],
            "recorded_tracked_spend_usd_exact": budget["tracked_spend_usd_exact"],
            "recorded_total_usd": usage["all_time_usd"] if usage else 0.0,
            "recorded_plus_ambiguity_reserve_nano_usd": accounted_worst_case_nano,
            "recorded_plus_ambiguity_reserve_usd_exact": (
                f"{Decimal(accounted_worst_case_nano) / Decimal(1_000_000_000):.9f}"
            ),
            "unknown_actual_cost_item_ids": [value["item_id"] for value in ambiguity_items],
            "unknown_actual_cost_turn_ids": [value["turn_id"] for value in ambiguity_items],
            "unpriced_events": usage["unpriced_events"] if usage else 0,
            "operations": usage["operations"] if usage else [],
            "shared_with_development_and_social_phases": True,
        },
        "limitations": [
            "The benchmark was reused after prior V26 exposure and is not pristine held-out data.",
            "Cached query vectors eliminate query-embedding calls; reported authoring-boundary wall time is neither provider-only nor end-to-end latency.",
            "Semantic gold-claim coverage is an exploratory uncalibrated judge estimate, not owner-adjudicated formal scoring.",
            "Canonical model names are mutable provider snapshots; requested and returned IDs are retained per item.",
            "Each listed ambiguity reached the provider boundary once without a response or usage observation; none was retried, each exact projected worst-case cost was reserved, and continuation required a separately committed hash-chain entry.",
        ],
    }


def write_public_summary(cohort: PreparedV3Cohort) -> dict[str, object]:
    summary = build_public_summary(cohort)
    path = cohort.paths.root / "public-summary.json"
    write_or_validate_json(path, summary)
    return summary


__all__ = [
    "AMBIGUOUS_H002_RESERVED_NANO_USD",
    "COHORT_CLASSIFICATION",
    "EVALUATION_ID",
    "MASTER_COST_CAP_NANO_USD",
    "MASTER_COST_CAP_USD",
    "MASTER_REQUEST_ID",
    "PRODUCT_COMMIT",
    "RECOVERY_EFFECTIVE_TRACKED_CAP_NANO_USD",
    "PreparedV3Cohort",
    "ProviderCapturingClient",
    "V3EvaluationError",
    "V3Paths",
    "build_diagnostic_partial_summary",
    "build_public_summary",
    "build_v3_manifest",
    "canonical_json_sha256",
    "close_diagnostic_cohort",
    "default_paths",
    "freeze_decomposition_instrument",
    "generate_professional_item",
    "master_usage_scope",
    "master_budget_state",
    "prepare_v3_cohort",
    "preflight_all_cached_items",
    "read_closed_diagnostic_summary",
    "reconcile_generation_ambiguity",
    "reconcile_provider_ambiguity",
    "require_complete_decomposition",
    "require_complete_generation",
    "require_diagnostic_cohort_open",
    "require_instrument_freeze",
    "retrieve_with_cached_embedding",
    "run_development_decomposition_phase",
    "run_exploratory_rubric_phase",
    "run_generation_phase",
    "run_held_out_decomposition_phase",
    "validate_ambiguity_continuation",
    "validate_diagnostic_closure",
    "validate_master_ledger",
    "write_public_summary",
]
