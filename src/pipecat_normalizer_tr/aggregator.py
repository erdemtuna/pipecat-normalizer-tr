#
# Copyright (c) 2026, Erdem Tuna
#
# SPDX-License-Identifier: Apache-2.0
#

"""Sentence aggregation that keeps Turkish ordinals with their noun.

In Turkish an ordinal is written as a number followed by a period: ``"3. taksit"``
(third instalment), ``"1. madde"`` (first article), ``"XIV. yüzyıl"``. A sentence
splitter that treats that period as the end of a sentence sends ``"... 3."`` and
``"taksit ..."`` to the TTS separately: the voice pauses in the middle of the
phrase and neither the TTS nor a text transform sees the ordinal as a whole.

Pipecat 1.18.0 handles this upstream (sentencex 1.0.37): with the TTS language set
to Turkish, ``"3. taksit"`` stays in one sentence. :class:`TurkishSentenceAggregator`
is for Pipecat 1.12–1.17, or for text aggregated with another language's rules.
"""

from __future__ import annotations

import re
from collections.abc import AsyncIterator

from pipecat.utils.text.base_text_aggregator import Aggregation
from pipecat.utils.text.simple_text_aggregator import SimpleTextAggregator

# A sentence that ends in an Arabic or Roman number followed by a period, the
# way Turkish writes ordinals: "1.", "21.", "XIV.". A thousands-grouped number
# ("2.500.") or a date ("05.03.2026.") is preceded by a period, not a space, and
# is not matched.
_ORDINAL_END = re.compile(r"(?:^|[\s(\[{\"'“‘«-])(?:\d{1,4}|[IVXLCDM]{1,7})\.$")


class TurkishSentenceAggregator(SimpleTextAggregator):
    """Sentence aggregator that does not split after a Turkish ordinal.

    Wraps Pipecat's ``SimpleTextAggregator``. When a sentence it produces ends
    in a number and a period and the text after it starts with a lowercase
    letter (``"Lütfen 1."`` followed by ``"maddeyi okuyun."``), the two are
    joined and emitted as one sentence. A sentence followed by an uppercase
    letter is emitted as usual, so ``"Sıra 2. Peki?"`` still splits.

    Use it with ``LLMTextProcessor`` in front of the TTS service: the TTS then
    receives the aggregated sentences as they are, and its text transforms see
    whole sentences::

        llm_text_processor = LLMTextProcessor(text_aggregator=TurkishSentenceAggregator())
        pipeline = Pipeline([..., llm, llm_text_processor, tts, ...])

    In token mode (``aggregation_type="token"``) text is passed through, as in
    the parent class.

    This decides only where a sentence ends, never how anything is read: the
    text is not changed, and whether ``"3."`` is an ordinal is left to the
    normalizer or the TTS. The rule itself is a heuristic (a number or Roman
    numeral, a period, then a lowercase letter); its only effect when it is
    wrong is that two sentences are sent to the TTS together.
    """

    def __init__(self, *, language: str | None = "tr", **kwargs):
        """Initialize the aggregator.

        Args:
            language: Language code for Pipecat's sentence tokenizer. Defaults
                to ``"tr"``.
            **kwargs: Additional arguments passed to ``SimpleTextAggregator``
                (e.g. ``aggregation_type``).
        """
        super().__init__(language=language, **kwargs)
        self._pending: Aggregation | None = None
        # True once the text after the pending sentence is known to continue it.
        self._pending_continues = False

    @property
    def text(self) -> Aggregation:
        """Get the currently aggregated text, including a held-back sentence."""
        buffered = super().text
        if self._pending is None:
            return buffered
        return Aggregation(text=_join(self._pending.text, buffered.text), type=buffered.type)

    async def aggregate(self, text: str) -> AsyncIterator[Aggregation]:
        """Aggregate text and yield completed sentences.

        Args:
            text: Text to aggregate.

        Yields:
            Completed sentences, with ordinal splits joined back together.
        """
        if self._is_token_mode():
            async for aggregation in super().aggregate(text):
                yield aggregation
            return

        async for aggregation in super().aggregate(text):
            for ready in self._accept(aggregation):
                yield ready

        # The splitter may emit a sentence before the next word is visible. Once
        # it is, a held sentence that does not continue in lowercase can go.
        if self._pending is not None and not self._pending_continues:
            lookahead = self._lookahead()
            if lookahead is not None:
                if lookahead.islower():
                    self._pending_continues = True
                else:
                    yield self._take_pending()

    async def flush(self) -> Aggregation | None:
        """Flush the remaining text, including a held-back sentence.

        Returns:
            The remaining text as a sentence, or None if there is none.
        """
        # Take the held sentence first: the parent's flush() calls reset().
        pending = self._take_pending() if self._pending is not None else None
        remaining = await super().flush()
        if pending is None:
            return remaining
        if remaining is None or not remaining.text.strip():
            return pending
        return Aggregation(text=_join(pending.text, remaining.text), type=pending.type)

    async def handle_interruption(self):
        """Discard buffered and held-back text on an interruption."""
        await super().handle_interruption()
        self._clear_pending()

    async def reset(self):
        """Clear buffered and held-back text."""
        await super().reset()
        self._clear_pending()

    def _accept(self, aggregation: Aggregation) -> list[Aggregation]:
        """Join an emitted sentence to a held one if needed, and decide whether to hold it."""
        ready: list[Aggregation] = []
        if self._pending is not None:
            first = aggregation.text.lstrip()[:1]
            if self._pending_continues or first.islower():
                aggregation = Aggregation(
                    text=_join(self._pending.text, aggregation.text), type=self._pending.type
                )
                self._clear_pending()
            else:
                ready.append(self._take_pending())

        if _ORDINAL_END.search(aggregation.text):
            lookahead = self._lookahead()
            if lookahead is None or lookahead.islower():
                self._pending = aggregation
                self._pending_continues = lookahead is not None
                return ready

        ready.append(aggregation)
        return ready

    def _lookahead(self) -> str | None:
        """Return the first non-whitespace character buffered after the last sentence."""
        buffered = super().text.text.lstrip()
        return buffered[0] if buffered else None

    def _take_pending(self) -> Aggregation:
        pending = self._pending
        assert pending is not None
        self._clear_pending()
        return pending

    def _clear_pending(self) -> None:
        self._pending = None
        self._pending_continues = False

    def _is_token_mode(self) -> bool:
        return str(self.aggregation_type) == "token"


def _join(first: str, second: str) -> str:
    if not first:
        return second
    if not second:
        return first
    return f"{first} {second}"
