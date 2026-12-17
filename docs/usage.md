# Usage

## Register the transform

`TurkishTextNormalizer` is a Pipecat `TextTransform`. Register it on the TTS
service. Here the service is a local Piper voice behind a Piper HTTP server:

```python
from pipecat.services.piper.tts import PiperHttpTTSService
from pipecat.utils.text.transforms import strip_markdown

from pipecat_normalizer_tr import TurkishTextNormalizer

tts = PiperHttpTTSService(
    base_url="http://localhost:5000/synthesize",
    aiohttp_session=session,
    settings=PiperHttpTTSService.Settings(voice="tr_TR-dfki-medium"),
    text_transforms=[
        ("*", strip_markdown),  # optional, but before the normalizer
        ("*", TurkishTextNormalizer()),
    ],
)
```

A transform registered on the TTS changes only what the voice says. The
conversation context, transcripts and RTVI `bot-output` keep the text as the
LLM wrote it (`2.500 TL`); Pipecat guarantees this for TTS text transforms.
Register the transform on an `LLMTextProcessor` instead only if you want the
spelled-out text everywhere.

## Keep ordinals in one sentence on Pipecat 1.12–1.17

On Pipecat 1.12–1.17, add an `LLMTextProcessor` with `TurkishSentenceAggregator`
between the LLM and the TTS, so that `3. taksiti` is not split after `3.`.
Pipecat 1.18.0 does this itself when the TTS language is Turkish. See
[Streaming](https://github.com/erdemtuna/pipecat-normalizer-tr/blob/main/docs/streaming.md).

```python
from pipecat.processors.aggregators.llm_text_processor import LLMTextProcessor

from pipecat_normalizer_tr import TurkishSentenceAggregator, TurkishTextNormalizer

llm_text_processor = LLMTextProcessor(text_aggregator=TurkishSentenceAggregator())
tts = PiperHttpTTSService(
    ...,
    text_transforms=[("*", TurkishTextNormalizer())],
)

pipeline = Pipeline(
    [
        transport.input(),
        stt,
        user_aggregator,
        llm,
        llm_text_processor,
        tts,
        transport.output(),
        assistant_aggregator,
    ]
)
```

## Options

| Parameter | Default | Description |
|---|---|---|
| `policy` | `"preserve"` | `"preserve"`, `"fallback"` or `"reject"`; see [Policies and diagnostics](https://github.com/erdemtuna/pipecat-normalizer-tr/blob/main/docs/policies.md). Settable at runtime. |
| `on_report` | `None` | Sync or async callable receiving each `NormalizationReport`. |
| `log_diagnostics` | `True` | Log issues and fallbacks at DEBUG level and errors at WARNING level with loguru. |
| `deadline_ms` | `None` | Time limit per normalization, 1–60000 ms. |
| `normalize_tokens` | `False` | Also normalize `"token"` text; see [Streaming](https://github.com/erdemtuna/pipecat-normalizer-tr/blob/main/docs/streaming.md). |
| `enabled` | `True` | Turn the transform off and on at runtime, for example when the bot switches language. |
| `normalizer` | new instance | A shared `normalizer_tr.Normalizer`. |

`normalizer.policy` and `normalizer.enabled` can be changed while the pipeline
runs. `normalizer.normalizer_id` returns the normalizer-tr build, such as
`normalizer-tr/0.11.0`.

## When to use it

Use it with TTS engines that have no Turkish text normalization of their own,
such as small or local models (for example Piper) and OpenAI-compatible TTS
servers that read their input as written.

Do not normalize twice with engines that already normalize Turkish text:

- **Cloud TTS services** such as Azure Speech, ElevenLabs or Cartesia generally
  normalize text on the service side. Compare a few of your typical sentences
  with and without the transform before keeping it.
- **[EMA Lightning](https://github.com/canberk7/ema-lightning)** runs
  normalizer-tr (`fallback` policy) internally. Add this package only if you
  need a different policy, such as `preserve`, and then turn the engine's own
  normalization off if it allows it.
- **Multilingual bots**: the transform assumes Turkish. Toggle
  `normalizer.enabled` when the conversation changes language, or register it
  only on a Turkish TTS service.

## Combining with other transforms

- Put `strip_markdown` **before** the normalizer, otherwise `fallback` reads
  `**` as *yıldız yıldız*.
- Do **not** combine with `VoiceFormatter`'s expansions. Its currency, number,
  percentage, unit, date, acronym and e-mail steps write English words, and its
  phone step spaces out digits before the normalizer can read them as a phone
  number. Use `strip_markdown` on its own, or a `VoiceFormatter` with
  `expand_currency`, `expand_numbers`, `expand_percentages`, `expand_units`,
  `normalize_dates`, `normalize_acronyms`, `email_to_speech` and
  `expand_phone_numbers` all set to `False`.
- Pronunciation transforms (for example `pronunciation_transform_ipa()`) go
  **last**, as Pipecat recommends.
- normalizer-tr treats SSML and other markup as text. Do not put
  markup-inserting transforms before it.
