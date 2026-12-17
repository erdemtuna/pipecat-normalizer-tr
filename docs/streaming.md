# Streaming and sentence boundaries

Pipecat calls a TTS text transform once per **aggregation**, not once per reply.
What an aggregation is depends on the TTS service's `text_aggregation_mode`.

## Sentence aggregation

`TextAggregationMode.SENTENCE` is the default. The TTS buffers LLM tokens and
cuts them into sentences with [sentencex](https://github.com/santhoshtr/sentencex),
using the rules for the service's `Settings.language`. Numbers, amounts, dates
and times are not cut: `2.500`, `1.250,75`, `05.03.2026`, `14.30` and `12,5`
stay in their sentence however the tokens arrive (tested with 1–7 character
tokens). The transform sees each whole sentence.

## Token aggregation

With `TextAggregationMode.TOKEN` the transform sees single tokens, so `2.500`
may arrive as `2`, `.` and `500`. Normalizing those separately would be wrong,
so `TurkishTextNormalizer` passes token text through unchanged and logs one
warning. Set `normalize_tokens=True` to override, or put an `LLMTextProcessor`
in front of the TTS: the TTS then speaks the processor's sentences as they are,
in either mode.

## Ordinals

Turkish writes an ordinal as a number and a period: `3. taksit`, `1. madde`,
`XIV. yüzyıl`. In Pipecat 1.12–1.17 the sentence splitter ends a sentence at
`3.` in `Lütfen 3. taksiti ödeyin.`, so the TTS receives `Lütfen 3.` and
`taksiti ödeyin.` separately: the voice pauses mid-phrase and neither the
normalizer nor the TTS sees the phrase whole. When the ordinal reaches
normalizer-tr in one sentence, normalizer-tr 0.11 reads it as an ordinal
(`Lütfen üçüncü taksiti ödeyin.`).

Pipecat 1.18.0 (sentencex 1.0.37) no longer ends a sentence after a Turkish
ordinal when the TTS language is Turkish. On 1.18 with `Settings.language` set
to Turkish, you do not need the aggregator.

## TurkishSentenceAggregator

`TurkishSentenceAggregator` is for Pipecat 1.12–1.17, or for a TTS service whose
language is not set to Turkish. Use it with `LLMTextProcessor` between the LLM
and the TTS:

```python
from pipecat.processors.aggregators.llm_text_processor import LLMTextProcessor

from pipecat_normalizer_tr import TurkishSentenceAggregator

llm_text_processor = LLMTextProcessor(text_aggregator=TurkishSentenceAggregator())
pipeline = Pipeline([..., llm, llm_text_processor, tts, ...])
```

When a sentence ends in a number or Roman numeral and a period, and the next
text starts with a lowercase letter, the aggregator joins the two. Anything
else is split exactly as Pipecat's `SimpleTextAggregator` splits it, with no
added delay: `Sıra 2. Peki?` still splits. In token mode
(`aggregation_type="token"`) it passes text through, as the parent class does.

The aggregator only decides where a sentence ends. It does not change the text
or decide how `3.` is read; that stays with normalizer-tr or the TTS. The join
rule is based on Turkish spelling; when it is wrong, the only effect is that
two sentences reach the TTS together.
