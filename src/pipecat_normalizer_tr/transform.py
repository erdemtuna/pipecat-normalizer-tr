#
# Copyright (c) 2026, Erdem Tuna
#
# SPDX-License-Identifier: Apache-2.0
#

"""Turkish text normalization as a Pipecat text transform.

:class:`TurkishTextNormalizer` is an async callable with the Pipecat
``TextTransform`` signature ``(text, text_type) -> text``. Register it on a TTS
service so numbers, amounts, dates, times, units and symbols are spelled out in
Turkish before the text reaches the synthesizer::

    tts = CartesiaTTSService(
        ...,
        text_transforms=[("*", TurkishTextNormalizer())],
    )

Normalization is done by `normalizer-tr <https://github.com/erdemtuna/normalizer-tr>`_.
"""

from __future__ import annotations

import inspect
import re
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Literal

from loguru import logger
from normalizer_tr import FallbackDiagnostic, Hint, Issue, NormalizationError, Normalizer

AmbiguityPolicy = Literal["preserve", "fallback"]
"""How :class:`TurkishTextNormalizer` treats expressions it cannot resolve with certainty.

- ``"preserve"``: leave the expression as written and report it as an issue.
- ``"fallback"``: read it with normalizer-tr's preferred interpretation and report
  the assumption as a fallback diagnostic.
"""

_POLICIES: tuple[str, ...] = ("preserve", "fallback")

ReportCallback = Callable[["NormalizationReport"], Awaitable[None] | None]
"""A sync or async callable that receives every :class:`NormalizationReport`."""

# Turkish writes an ordinal as a number and a period ("3. taksit"). Match one
# followed by a lowercase word, but not the end of a grouped number or date
# ("2.500.", "05.03.2026.") or a range ("1-3.").
_ORDINAL = re.compile(r"(?<![\w.,/\-–])\d{1,4}\.(?=[ \t]+[a-zçğıöşüâîû])")


@dataclass(frozen=True, slots=True)
class NormalizationReport:
    """The outcome of normalizing one piece of text.

    Byte offsets in ``issues`` and ``fallbacks`` refer to the UTF-8 encoding of
    ``input_text``; use :meth:`span_text` to get the substring they point to.

    Parameters:
        input_text: The text as it reached the transform.
        output_text: The text returned to Pipecat. Equal to ``input_text`` when
            normalization failed.
        text_type: The Pipecat text type the text was aggregated as (for example
            ``"sentence"``).
        policy: The ambiguity policy used.
        complete: Whether normalizer-tr resolved every expression. Always ``True``
            with the ``"fallback"`` policy unless an error occurred.
        issues: Expressions left as written (``"preserve"`` policy), or the issues
            attached to an error.
        fallbacks: Assumptions made by the ``"fallback"`` policy.
        error: The normalizer-tr error, if normalization failed. The transform then
            returns the input unchanged.
        hints: The hints passed to normalizer-tr (see ``hint_ordinals``).
        elapsed_ms: Time spent in normalizer-tr, in milliseconds.
    """

    input_text: str
    output_text: str
    text_type: str
    policy: str
    complete: bool
    issues: tuple[Issue, ...] = ()
    fallbacks: tuple[FallbackDiagnostic, ...] = ()
    error: NormalizationError | None = None
    hints: tuple[Hint, ...] = ()
    elapsed_ms: float = 0.0

    @property
    def changed(self) -> bool:
        """Whether the text sent to the TTS differs from the input."""
        return self.input_text != self.output_text

    @property
    def has_diagnostics(self) -> bool:
        """Whether there is anything to look at: an issue, a fallback or an error."""
        return bool(self.issues or self.fallbacks or self.error)

    def span_text(self, start_byte: int, end_byte: int) -> str:
        """Return the part of ``input_text`` between two UTF-8 byte offsets.

        Args:
            start_byte: Start offset, inclusive.
            end_byte: End offset, exclusive.

        Returns:
            The substring of ``input_text`` the offsets point to.
        """
        return self.input_text.encode("utf-8")[start_byte:end_byte].decode(
            "utf-8", errors="replace"
        )

    def describe(self) -> list[str]:
        """Describe each diagnostic in one human-readable line.

        Returns:
            One line per issue, fallback and error, quoting the affected text.
        """
        lines = [
            f"{issue.category} {self.span_text(issue.start_byte, issue.end_byte)!r}: "
            f"{issue.explanation}"
            for issue in self.issues
        ]
        lines.extend(
            f"fallback {self.span_text(fb.start_byte, fb.end_byte)!r}: read as "
            f"{fb.attempted_class} ({fb.reason}, strategy {fb.strategy})"
            for fb in self.fallbacks
        )
        if self.error is not None:
            lines.append(f"error {self.error.code}: {self.error}")
        return lines


class TurkishTextNormalizer:
    """Pipecat text transform that normalizes Turkish text for speech.

    Turns written forms into the words a Turkish speaker would say, for example
    ``"Bakiye 2.500 TL."`` into ``"Bakiye iki bin beş yüz Türk lirası."``.

    The transform never makes a turn silent: if normalizer-tr reports an error,
    the text is passed on unchanged and the error is logged and reported.
    (Pipecat drops a turn's audio when a text transform raises.)

    Token streaming: with ``TextAggregationMode.TOKEN`` a transform sees single
    LLM tokens, so ``"2.500"`` may arrive as ``"2"``, ``"."`` and ``"500"`` and
    cannot be normalized correctly. Token text is therefore passed through
    unchanged unless ``normalize_tokens=True``. Use sentence aggregation, or an
    ``LLMTextProcessor`` with :class:`~pipecat_normalizer_tr.TurkishSentenceAggregator`
    in front of the TTS.

    Example::

        normalizer = TurkishTextNormalizer(policy="fallback")
        tts = CartesiaTTSService(..., text_transforms=[("*", normalizer)])
    """

    def __init__(
        self,
        *,
        policy: AmbiguityPolicy = "preserve",
        hint_ordinals: bool = False,
        on_report: ReportCallback | None = None,
        log_diagnostics: bool = True,
        deadline_ms: int | None = None,
        normalize_tokens: bool = False,
        enabled: bool = True,
        normalizer: Normalizer | None = None,
    ):
        """Initialize the transform.

        Args:
            policy: How to treat expressions normalizer-tr cannot resolve with
                certainty. ``"preserve"`` (default) leaves them as written, for
                the TTS to read; ``"fallback"`` reads them with normalizer-tr's
                preferred interpretation. See :data:`AmbiguityPolicy`.
            hint_ordinals: Tell normalizer-tr that a number followed by a period
                and a lowercase word is an ordinal, following Turkish spelling
                (``"3. taksit"`` is read ``"üçüncü taksit"``). normalizer-tr does
                not assume this on its own: without the hint ``"3."`` is left as
                written (``"preserve"``) or read as a cardinal (``"fallback"``).
                Off by default because it is an assumption made outside
                normalizer-tr; the hints used are listed in the report.
            on_report: Optional sync or async callable that receives a
                :class:`NormalizationReport` for every text the transform
                normalizes. Use it to log, count or alert on diagnostics.
                Exceptions it raises are logged and otherwise ignored.
            log_diagnostics: Log issues and fallbacks at DEBUG level and errors
                at WARNING level with loguru, as Pipecat does.
            deadline_ms: Optional time limit for one normalization, 1 to 60000.
                When it is exceeded the text is passed on unchanged.
            normalize_tokens: Also normalize text of type ``"token"``. Off by
                default because tokens can split a number or a date.
            enabled: Whether the transform does anything. Can be toggled at
                runtime, for example when the conversation switches language.
            normalizer: A ``normalizer_tr.Normalizer`` to use. Defaults to a new one.
        """
        self._policy = self._validate_policy(policy)
        self._hint_ordinals = hint_ordinals
        self._on_report = on_report
        self._log_diagnostics = log_diagnostics
        self._deadline_ms = deadline_ms
        self._normalize_tokens = normalize_tokens
        self._enabled = enabled
        self._normalizer = normalizer or Normalizer()
        self._warned_tokens = False

    def __repr__(self) -> str:
        return f"{type(self).__name__}(policy={self._policy!r}, enabled={self._enabled})"

    @property
    def policy(self) -> AmbiguityPolicy:
        """The ambiguity policy. Can be changed at runtime."""
        return self._policy  # type: ignore[return-value]

    @policy.setter
    def policy(self, value: AmbiguityPolicy) -> None:
        self._policy = self._validate_policy(value)

    @property
    def enabled(self) -> bool:
        """Whether the transform normalizes text. Can be changed at runtime."""
        return self._enabled

    @enabled.setter
    def enabled(self, value: bool) -> None:
        self._enabled = bool(value)

    @property
    def normalizer_id(self) -> str:
        """The normalizer-tr build identifier, e.g. ``"normalizer-tr/0.8.2"``."""
        return self._normalizer.normalizer_id

    async def __call__(self, text: str, text_type: str) -> str:
        """Normalize text on its way to the TTS (the Pipecat ``TextTransform`` call).

        Args:
            text: The aggregated text.
            text_type: Its Pipecat text type, such as ``"sentence"`` or ``"token"``.

        Returns:
            The normalized text, or ``text`` unchanged when the transform is
            disabled, the text is only whitespace, it is an unnormalized token,
            or normalization failed.
        """
        if not self._enabled or not text.strip():
            return text
        if str(text_type) == "token" and not self._normalize_tokens:
            if not self._warned_tokens:
                self._warned_tokens = True
                logger.warning(
                    f"{self}: received token text; passing it through unchanged because "
                    "tokens can split numbers and dates. Use sentence aggregation, or set "
                    "normalize_tokens=True to normalize tokens anyway."
                )
            return text

        report = self.normalize(text, text_type)
        if self._log_diagnostics:
            self._log(report)
        if self._on_report is not None:
            await self._emit(report)
        return report.output_text

    def normalize(self, text: str, text_type: str = "sentence") -> NormalizationReport:
        """Normalize text and return the full report.

        Unlike calling the transform, this always runs normalizer-tr (no token,
        whitespace or ``enabled`` checks), and does not log or call ``on_report``.

        Args:
            text: The text to normalize.
            text_type: The text type to record in the report.

        Returns:
            The normalization report. On error, ``output_text`` is ``text``.
        """
        start = time.perf_counter()
        hints = _ordinal_hints(text) if self._hint_ordinals else ()
        try:
            try:
                result = self._normalizer.normalize(
                    text,
                    ambiguity_policy=self._policy,
                    hints=hints,
                    deadline_ms=self._deadline_ms,
                )
            except NormalizationError as e:
                # Keep only the hints normalizer-tr accepts; a rejected hint
                # should cost its reading, not the whole sentence.
                if not hints or e.code != "invalid_hint":
                    raise
                hints = tuple(h for h in hints if self._accepts_hint(text, h))
                result = self._normalizer.normalize(
                    text,
                    ambiguity_policy=self._policy,
                    hints=hints,
                    deadline_ms=self._deadline_ms,
                )
        except NormalizationError as e:
            return NormalizationReport(
                input_text=text,
                output_text=text,
                text_type=str(text_type),
                policy=self._policy,
                complete=False,
                issues=e.issues,
                error=e,
                hints=hints,
                elapsed_ms=(time.perf_counter() - start) * 1000,
            )
        return NormalizationReport(
            input_text=text,
            output_text=result.normalized_text,
            text_type=str(text_type),
            policy=self._policy,
            complete=result.complete,
            issues=result.issues,
            fallbacks=result.fallbacks,
            hints=hints,
            elapsed_ms=(time.perf_counter() - start) * 1000,
        )

    @staticmethod
    def _validate_policy(policy: str) -> str:
        if policy not in _POLICIES:
            raise ValueError(f"policy must be one of {_POLICIES}, not {policy!r}")
        return policy

    def _accepts_hint(self, text: str, hint: Hint) -> bool:
        try:
            self._normalizer.normalize(text, ambiguity_policy="fallback", hints=(hint,))
        except NormalizationError as e:
            return e.code != "invalid_hint"
        return True

    def _log(self, report: NormalizationReport) -> None:
        if report.error is not None:
            logger.warning(
                f"{self}: normalization failed, sending text unchanged "
                f"[{report.input_text}]: {'; '.join(report.describe())}"
            )
        elif report.has_diagnostics:
            logger.debug(f"{self}: [{report.input_text}] {'; '.join(report.describe())}")

    async def _emit(self, report: NormalizationReport) -> None:
        try:
            result = self._on_report(report)  # type: ignore[misc]
            if inspect.isawaitable(result):
                await result
        except Exception as e:
            logger.error(f"{self}: on_report callback failed: {e}")


def _ordinal_hints(text: str) -> tuple[Hint, ...]:
    """Build ordinal hints, at UTF-8 byte offsets, for the ordinals in ``text``."""
    hints = []
    for match in _ORDINAL.finditer(text):
        start = len(text[: match.start()].encode("utf-8"))
        hints.append(Hint(start, start + len(match.group().encode("utf-8")), "ordinal"))
    return tuple(hints)
