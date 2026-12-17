# pipecat-normalizer-tr

Turkish text normalization for [Pipecat](https://github.com/pipecat-ai/pipecat) TTS pipelines, powered by [normalizer-tr](https://github.com/erdemtuna/normalizer-tr).

An LLM writes `Bakiye 2.500 TL.`; a Turkish voice should say *"Bakiye iki bin beş yüz Türk lirası."* This package adds a Pipecat text transform that spells out numbers, amounts, dates, times, percentages, units, phone numbers and symbols in Turkish before the text reaches the TTS service. It also includes a sentence aggregator for Pipecat 1.12–1.17 that keeps Turkish ordinals (`3. taksit`) in one sentence while the reply streams.

> **Status:** early (0.1.0), community-maintained, not affiliated with Daily or the Pipecat team. The author also maintains normalizer-tr.

## Why

By default Pipecat sends the LLM's text to the TTS service as written. Its optional built-in text transforms, such as `VoiceFormatter`, are opt-in and English-oriented, and Pipecat has no Turkish normalization step. Engines that do not normalize Turkish themselves then get raw digits and symbols. This package plugs normalizer-tr into a TTS service with one line:

| Sent to the TTS as written | With `TurkishTextNormalizer()` |
|---|---|
| `Bakiye 2.500 TL.` | `Bakiye iki bin beş yüz Türk lirası.` |
| `5 km yürüyün.` | `beş kilometre yürüyün.` |
| `Toplam 1.250,75 TL, %18 KDV dahil.` | `Toplam bin iki yüz elli Türk lirası yetmiş beş kuruş, yüzde on sekiz katma değer vergisi dahil.` |
| `Son ödeme tarihi 05.03.2026, saat 14:30.` | `Son ödeme tarihi beş Mart iki bin yirmi altı, saat on dört otuz.` |
| `Lütfen 3. taksiti ödeyin.` | `Lütfen üçüncü taksiti ödeyin.` |
| `TC kimlik 12345678901.` | `te ce kimlik bir iki üç dört beş altı yedi sekiz dokuz sıfır bir.` |

(Output of [`examples/offline-demo.py`](https://github.com/erdemtuna/pipecat-normalizer-tr/blob/main/examples/offline-demo.py) with normalizer-tr 0.11.0.)

Related: [pipecat-ai/pipecat#7265](https://github.com/pipecat-ai/pipecat/issues/7265) discusses making `VoiceFormatter`'s opt-in transforms language-aware for several languages.

## When to use it

Use it with TTS engines that have no Turkish text normalization of their own, such as small or local models (for example Piper) and OpenAI-compatible TTS servers that read their input as written.

You usually do not need it, and should not normalize twice, with engines that already normalize Turkish text:

- **Cloud TTS services** such as Azure Speech, ElevenLabs or Cartesia generally normalize text on the service side. Compare a few of your typical sentences with and without the transform before keeping it.
- **EMA Lightning** runs normalizer-tr (`fallback` policy) internally. Add this package only if you need a different policy (e.g. `preserve`), and then turn the engine's own normalization off if it allows it.
- **Multilingual bots**: the transform assumes Turkish. Toggle `normalizer.enabled` when the conversation changes language, or register it only on a Turkish TTS service.

## Installation

```bash
pip install pipecat-normalizer-tr
```

or, with uv:

```bash
uv add pipecat-normalizer-tr
```

It depends on `pipecat-ai>=1.12.0,<2` and `normalizer-tr>=0.11,<0.12` (prebuilt wheels for Python 3.11–3.14 on Linux x86_64, macOS and Windows). No API keys or network access are needed: normalization runs locally in normalizer-tr's Rust core, typically in well under a millisecond per sentence.

normalizer-tr changes readings only in minor releases, so the dependency is pinned to one minor version. A new pipecat-normalizer-tr release moves to the next one after its behavior changes are reviewed. If you cache synthesized audio by input text, include the normalizer-tr version (`normalizer.normalizer_id`) in the cache key.

## Usage

Register `TurkishTextNormalizer` as a text transform on your TTS service. Here it is a local Piper voice behind a Piper HTTP server:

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

That is all most pipelines need. On Pipecat 1.12–1.17, add an `LLMTextProcessor` with `TurkishSentenceAggregator` between the LLM and the TTS so that ordinals are not split from their noun (see [Streaming](#streaming-and-sentence-boundaries)); Pipecat 1.18.0 handles this itself when the TTS language is Turkish:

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

The transform registered on the TTS changes only what the voice says. The conversation context, transcripts and RTVI `bot-output` keep the text as the LLM wrote it (`2.500 TL`), which Pipecat guarantees for TTS text transforms. Register the transform on `LLMTextProcessor` instead only if you want the spelled-out text everywhere.

## Ambiguity policy

This package makes no linguistic decisions. It hands each sentence and the chosen policy to normalizer-tr and returns normalizer-tr's output and diagnostics as they are, with no hints, rules or readings of its own. What is read, and how, is normalizer-tr's call.

normalizer-tr does not guess. When a written form has more than one reasonable reading and the sentence gives no cue, it either leaves it alone or uses a documented preference, and it reports what it did. `TurkishTextNormalizer` exposes that choice as normalizer-tr's `ambiguity_policy`:

| `policy` | Unresolved expression | Reported as |
|---|---|---|
| `"preserve"` (default) | Left as written; the TTS engine reads it its own way. | `report.issues` |
| `"fallback"` | Read with normalizer-tr's preferred interpretation. | `report.fallbacks` |

| Input | `"preserve"` | `"fallback"` |
|---|---|---|
| `Son ödeme 05.03.2026.` | `Son ödeme 05.03.2026.` | `Son ödeme beş Mart iki bin yirmi altı.` |
| `**Not** 5 km` | `**Not** beş kilometre` | `yıldız yıldız Not yıldız yıldız beş kilometre` |

Unambiguous expressions (`2.500 TL`, `%50`, `5 km`, `14:30`, `3. taksiti`, `05.03.2026` after *tarihi*) are normalized the same way under both policies. `preserve` is the safe default when your TTS engine reads digits reasonably on its own; `fallback` is better for engines that read raw digits poorly. The policy can be changed at runtime with `normalizer.policy = "fallback"`.

`reject`, normalizer-tr's third policy, is not offered: Pipecat drops a turn's audio when a text transform raises, and a silent bot is worse than a digit read by the TTS.

### Readings come from normalizer-tr

Readings come from normalizer-tr, and so do its gaps; this package does not patch them. With normalizer-tr 0.11, ordinals with a known noun (`3. taksiti`, `XIV. yüzyılda`) and identity numbers (`TC kimlik 12345678901`) are read as such. `fallback` still reads symbols it does not know by name, such as Markdown `**` (*yıldız yıldız*); strip Markdown first.

Report reading problems to [normalizer-tr](https://github.com/erdemtuna/normalizer-tr/issues); fixes there reach this package through the dependency.

### Diagnostics

Every normalization produces a `NormalizationReport`. Pass `on_report` (sync or async) to log, count or alert on what was left unresolved or assumed:

```python
from pipecat_normalizer_tr import NormalizationReport, TurkishTextNormalizer


async def on_report(report: NormalizationReport):
    if report.issues:  # preserved as written
        logger.info(f"Unresolved: {report.describe()}")
    if report.fallbacks:  # read with an assumption
        metrics.increment("tts.normalizer.fallback", len(report.fallbacks))


normalizer = TurkishTextNormalizer(policy="preserve", on_report=on_report)
```

`report.describe()` gives one line per diagnostic, e.g. `ambiguous '05.03.2026': expression requires an explicit supported cue or hint`. Byte offsets in `issues` and `fallbacks` refer to the UTF-8 input; `report.span_text(start, end)` returns the text they point to. The report also has `input_text`, `output_text`, `text_type`, `policy`, `complete`, `error` and `elapsed_ms`.

With `log_diagnostics=True` (the default) issues and fallbacks are also logged at DEBUG level and errors at WARNING level through loguru, like Pipecat's own logs. `normalizer.normalize(text)` returns a report directly, without logging or callbacks, which is handy in tests.

### Failure behavior

The transform never silences a turn. If normalizer-tr rejects the input (control characters, input over its 32 KiB limit, a `deadline_ms` overrun reported as `deadline_exceeded`), the text goes to the TTS unchanged and the error is logged and reported in `report.error`. Whitespace-only text is passed through.

### Options

| Parameter | Default | Description |
|---|---|---|
| `policy` | `"preserve"` | `"preserve"` or `"fallback"`, see above. Settable at runtime. |
| `on_report` | `None` | Sync or async callable receiving each `NormalizationReport`. |
| `log_diagnostics` | `True` | Log diagnostics with loguru. |
| `deadline_ms` | `None` | Time limit per normalization (1–60000 ms). |
| `normalize_tokens` | `False` | Also normalize `"token"` text (see below). |
| `enabled` | `True` | Turn the transform off and on at runtime, e.g. when the bot switches language. |
| `normalizer` | new instance | A shared `normalizer_tr.Normalizer`. |

## Streaming and sentence boundaries

Pipecat calls a TTS text transform once per **aggregation**, not once per reply. What an aggregation is depends on the TTS service's `text_aggregation_mode`:

- **`TextAggregationMode.SENTENCE`** (the default). The TTS buffers LLM tokens and cuts them into sentences with [sentencex](https://github.com/santhoshtr/sentencex), using the rules for the service's `Settings.language`. Numbers, amounts, dates and times are not cut: `2.500`, `1.250,75`, `05.03.2026`, `14.30` and `12,5` stay in their sentence however the tokens arrive (tested with 1–7 character tokens). The transform sees each whole sentence.
- **`TextAggregationMode.TOKEN`**. The transform sees single tokens, so `2.500` may arrive as `2`, `.` and `500`. Normalizing those separately would be wrong, so `TurkishTextNormalizer` passes token text through unchanged and logs one warning. Set `normalize_tokens=True` to override, or put an `LLMTextProcessor` in front of the TTS: the TTS then speaks the processor's sentences as they are, in either mode.

**Ordinals** are the one case that needs attention, and only before Pipecat 1.18.0. Pipecat 1.18.0 (sentencex 1.0.37) no longer ends a sentence after a Turkish ordinal when the TTS language is Turkish, so on 1.18 with `Settings.language` set to Turkish you do not need the aggregator. In Pipecat 1.12–1.17 the sentence splitter ends a sentence at `3.` in `Lütfen 3. taksiti ödeyin.`, so the TTS receives `Lütfen 3.` and `taksiti ödeyin.` separately: the voice pauses mid-phrase and neither the normalizer nor the TTS sees the phrase whole. `TurkishSentenceAggregator` is for those versions, or for a TTS service whose language is not set to Turkish: when a sentence ends in a number (or Roman numeral) and a period and the next text starts with a lowercase letter, it joins the two. Anything else is split exactly as Pipecat splits it, with no added delay. Use it with `LLMTextProcessor` as shown above.

The aggregator only decides where a sentence ends. It does not change the text or decide how `3.` is read; that stays with normalizer-tr (see [Readings come from normalizer-tr](#readings-come-from-normalizer-tr)) or the TTS. With normalizer-tr 0.11, an ordinal that reaches it in one sentence (`Lütfen 3. maddeyi okuyun.`) is read as an ordinal (*üçüncü maddeyi*); split after `3.`, it cannot be. The join rule is a heuristic based on Turkish spelling; when it is wrong, the only effect is that two sentences reach the TTS together.

## Combining with other transforms

- Put `strip_markdown` **before** the normalizer, otherwise `fallback` reads `**` as *yıldız yıldız*.
- Do **not** combine with `VoiceFormatter`'s expansions. Its currency, number, percentage, unit, date, acronym and e-mail steps write English words, and its phone step spaces out digits before the normalizer can read them as a phone number. Use `strip_markdown` on its own, or a `VoiceFormatter` with `expand_currency`, `expand_numbers`, `expand_percentages`, `expand_units`, `normalize_dates`, `normalize_acronyms`, `email_to_speech` and `expand_phone_numbers` all set to `False`.
- Pronunciation transforms (e.g. `pronunciation_transform_ipa()`) go **last**, as Pipecat recommends.
- normalizer-tr treats SSML or other markup as text. Do not put markup-inserting transforms before it.

## Examples

- [`examples/offline-demo.py`](https://github.com/erdemtuna/pipecat-normalizer-tr/blob/main/examples/offline-demo.py): no API keys or audio. Shows what the TTS receives as written and with both policies, then streams a reply token by token through `LLMTextProcessor` and a TTS service that prints what it would synthesize.

  ```bash
  uv run examples/offline-demo.py
  ```

- [`examples/voice-agent-turkish.py`](https://github.com/erdemtuna/pipecat-normalizer-tr/blob/main/examples/voice-agent-turkish.py): a Turkish voice agent (Deepgram STT, OpenAI LLM, a local Piper voice for TTS) over Pipecat's SmallWebRTC transport. Start a Piper HTTP server with the Turkish voice first:

  ```bash
  uv sync --group examples
  uv run python -m piper.download_voices tr_TR-dfki-medium
  uv run python -m piper.http_server -m tr_TR-dfki-medium    # port 5000
  ```

  then, in another terminal:

  ```bash
  cp examples/env.example .env    # fill in DEEPGRAM_API_KEY and OPENAI_API_KEY
  uv run examples/voice-agent-turkish.py
  ```

  Open http://localhost:7860/client, allow the microphone and ask about your balance. Unresolved expressions are logged by the `on_report` callback. Note that Pipecat's Piper integration (the `pipecat-ai[piper]` extra, installed by the `examples` group) depends on `piper-tts`, which is GPL-3.0 licensed; it is not a dependency of this package.

## Compatibility

| | Versions |
|---|---|
| Pipecat | **Tested with Pipecat v1.18.0** (latest) and v1.12.0 (minimum) on Ubuntu and Windows; CI runs the test suite against each. Requires `>=1.12.0`, the first release where TTS sentence splitting follows `Settings.language`. |
| normalizer-tr | 0.11 (`>=0.11,<0.12`) |
| Python | 3.11–3.14 |

## Development

```bash
uv sync --group dev
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

The tests run the transform and aggregator on their own and inside real Pipecat pipelines (`LLMTextProcessor` → TTS service).

Releases are published to PyPI by [`release.yml`](https://github.com/erdemtuna/pipecat-normalizer-tr/blob/main/.github/workflows/release.yml) with trusted publishing when a GitHub release tagged `v<version>` is published; the tag must match `version` in `pyproject.toml`.

## License

Apache-2.0, like normalizer-tr. Pipecat is BSD-2-Clause.
