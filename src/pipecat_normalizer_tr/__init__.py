#
# Copyright (c) 2026, Erdem Tuna
#
# SPDX-License-Identifier: Apache-2.0
#

"""Turkish text normalization for Pipecat TTS pipelines, powered by normalizer-tr."""

from importlib.metadata import PackageNotFoundError, version

from pipecat_normalizer_tr.aggregator import TurkishSentenceAggregator
from pipecat_normalizer_tr.transform import (
    AmbiguityPolicy,
    NormalizationReport,
    ReportCallback,
    TurkishTextNormalizer,
)

try:
    __version__ = version("pipecat-normalizer-tr")
except PackageNotFoundError:  # pragma: no cover
    __version__ = "0.0.0"

__all__ = [
    "AmbiguityPolicy",
    "NormalizationReport",
    "ReportCallback",
    "TurkishSentenceAggregator",
    "TurkishTextNormalizer",
    "__version__",
]
