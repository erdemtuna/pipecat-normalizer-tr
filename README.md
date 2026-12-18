# pipecat-normalizer-tr

[![CI](https://github.com/erdemtuna/pipecat-normalizer-tr/actions/workflows/ci.yml/badge.svg)](https://github.com/erdemtuna/pipecat-normalizer-tr/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/pipecat-normalizer-tr)](https://pypi.org/project/pipecat-normalizer-tr/)
[![Python versions](https://img.shields.io/pypi/pyversions/pipecat-normalizer-tr)](https://pypi.org/project/pipecat-normalizer-tr/)
[![Apache-2.0 license](https://img.shields.io/github/license/erdemtuna/pipecat-normalizer-tr)](https://github.com/erdemtuna/pipecat-normalizer-tr/blob/main/LICENSE)

Turkish text normalization for [Pipecat](https://github.com/pipecat-ai/pipecat)
voice agents. A text transform spells out numbers, money, dates, times, units
and identifiers in Turkish before the text reaches the TTS service, using
[normalizer-tr](https://github.com/erdemtuna/normalizer-tr). Runs locally, with
no API keys or network calls.

Community-maintained; not affiliated with Daily or the Pipecat team.

## At a glance

| Sent to the TTS as written | With `TurkishTextNormalizer()` |
|---|---|
| `Bakiye 2.500 TL.` | `Bakiye iki bin beş yüz Türk lirası.` |
| `5 km yürüyün.` | `beş kilometre yürüyün.` |
| `Toplam 1.250,75 TL, %18 KDV dahil.` | `Toplam bin iki yüz elli Türk lirası yetmiş beş kuruş, yüzde on sekiz katma değer vergisi dahil.` |
| `Son ödeme tarihi 05.03.2026, saat 14:30.` | `Son ödeme tarihi beş Mart iki bin yirmi altı, saat on dört otuz.` |
| `Lütfen 3. taksiti ödeyin.` | `Lütfen üçüncü taksiti ödeyin.` |
| `TC kimlik 12345678901.` | `te ce kimlik bir iki üç dört beş altı yedi sekiz dokuz sıfır bir.` |

## Install

```sh
pip install pipecat-normalizer-tr
```

Requires Python 3.11–3.14, `pipecat-ai>=1.12.0,<2` and `normalizer-tr>=0.11,<0.12`. Tested with Pipecat v1.12.0 and v1.19.0.

## Use

Register the transform on your TTS service:

```python
from pipecat_normalizer_tr import TurkishTextNormalizer

tts = PiperHttpTTSService(
    ...,
    text_transforms=[("*", TurkishTextNormalizer())],
)
```

Only the voice hears the normalized text. The conversation context,
transcripts and RTVI `bot-output` keep the text as the LLM wrote it.

## Why

Pipecat sends the LLM's text to the TTS service as written. Its optional
`VoiceFormatter` is English-oriented, and Pipecat has no Turkish normalization
step, so a TTS engine without its own Turkish normalization gets raw digits and
symbols. Use this package with such engines, for example Piper or other local
models. Engines that already normalize Turkish text, including most cloud TTS
services and [EMA Lightning](https://github.com/canberk7/ema-lightning), do not
need it.

## Choose how to handle ambiguity

| `policy` | An expression with no clear reading |
|---|---|
| `"preserve"` (default) | Stays as written for the TTS, and is reported in `report.issues`. |
| `"fallback"` | Is read with normalizer-tr's preferred interpretation, and is reported in `report.fallbacks`. |
| `"reject"` | Makes the whole sentence go to the TTS as written, and is reported as an `unresolved` error in `report.error`. |

`Son ödeme 05.03.2026.` stays as written under `preserve` and `reject`, and
becomes `Son ödeme beş Mart iki bin yirmi altı.` under `fallback`. Sentences
without such an expression are read the same way under all three. The
transform returns normalizer-tr's output unchanged and adds no readings of its
own. It never raises into Pipecat: on any normalizer-tr error the text goes to
the TTS unchanged, so a turn never goes silent.

## Documentation

| Guide | Contents |
|---|---|
| [Usage](https://github.com/erdemtuna/pipecat-normalizer-tr/blob/main/docs/usage.md) | Pipeline setup, options, when to use it, combining with other transforms |
| [Policies and diagnostics](https://github.com/erdemtuna/pipecat-normalizer-tr/blob/main/docs/policies.md) | Ambiguity policies, reports, logging and failure behavior |
| [Streaming](https://github.com/erdemtuna/pipecat-normalizer-tr/blob/main/docs/streaming.md) | Sentence and token aggregation, ordinals, `TurkishSentenceAggregator` |
| [Compatibility](https://github.com/erdemtuna/pipecat-normalizer-tr/blob/main/docs/compatibility.md) | Supported versions, pinning and cache keys |
| [Examples](https://github.com/erdemtuna/pipecat-normalizer-tr/blob/main/examples/README.md) | An offline demo and a Turkish voice agent |
| [Contributing](https://github.com/erdemtuna/pipecat-normalizer-tr/blob/main/CONTRIBUTING.md) | Development setup, checks and releases |

Readings come from normalizer-tr; report reading problems
[there](https://github.com/erdemtuna/normalizer-tr/issues). Changes are listed in the
[changelog](https://github.com/erdemtuna/pipecat-normalizer-tr/blob/main/CHANGELOG.md).

## License

[Apache-2.0](https://github.com/erdemtuna/pipecat-normalizer-tr/blob/main/LICENSE),
like normalizer-tr. Pipecat is BSD-2-Clause.
