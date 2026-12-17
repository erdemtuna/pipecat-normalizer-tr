# Policies and diagnostics

This package makes no linguistic decisions. It hands each sentence and the
chosen policy to normalizer-tr and returns normalizer-tr's output and
diagnostics as they are, with no hints, rules or readings of its own.

## Ambiguity policy

When a written form has more than one reasonable reading and the sentence gives
no cue, normalizer-tr either leaves it alone or uses a documented preference,
and reports what it did. `TurkishTextNormalizer` exposes that choice as
normalizer-tr's `ambiguity_policy`:

| `policy` | Unresolved expression | Reported as |
|---|---|---|
| `"preserve"` (default) | Left as written; the rest of the sentence is normalized. | `report.issues` |
| `"fallback"` | Read with normalizer-tr's preferred interpretation. | `report.fallbacks` |
| `"reject"` | The whole sentence goes to the TTS as written. | `report.error` (`code="unresolved"`), with the spans in `report.issues` |

| Input | `"preserve"` | `"fallback"` | `"reject"` |
|---|---|---|---|
| `Son ödeme 05.03.2026.` | `Son ödeme 05.03.2026.` | `Son ödeme beş Mart iki bin yirmi altı.` | `Son ödeme 05.03.2026.` (error reported) |
| `**Not** 5 km` | `**Not** beş kilometre` | `yıldız yıldız Not yıldız yıldız beş kilometre` | `**Not** beş kilometre` |
| `Bakiye 2.500 TL.` | `Bakiye iki bin beş yüz Türk lirası.` | `Bakiye iki bin beş yüz Türk lirası.` | `Bakiye iki bin beş yüz Türk lirası.` |

Unambiguous expressions (`2.500 TL`, `%50`, `5 km`, `14:30`, `3. taksiti`,
`05.03.2026` after *tarihi*) are read the same way under all three policies.
Change the policy at runtime with `normalizer.policy = "fallback"`.

Which policy fits:

- **`preserve`** suits TTS engines that read digits reasonably on their own:
  everything clear is spelled out, and the TTS reads the rest its own way.
- **`fallback`** suits engines that read raw digits poorly: every expression is
  spelled out, and the assumptions are reported.
- **`reject`** suits pipelines that treat a sentence as either fully normalized
  or left as written, with no partly normalized sentences. Count or log the
  rejected sentences through `on_report`. The voice still speaks: the
  transform never raises into Pipecat, so a rejected sentence goes to the TTS
  as written, numbers and all.

## Readings come from normalizer-tr

Readings come from normalizer-tr, and so do its gaps; this package does not
patch them. With normalizer-tr 0.11, ordinals before a known noun
(`3. taksiti`, `XIV. yüzyılda`) and identity numbers (`TC kimlik 12345678901`)
are read as such. `fallback` reads symbols it does not know by name, such as
Markdown `**` (*yıldız yıldız*); strip Markdown first.

See normalizer-tr's
[normalization reference](https://github.com/erdemtuna/normalizer-tr/blob/main/docs/normalization.md)
and [fallback guide](https://github.com/erdemtuna/normalizer-tr/blob/main/docs/fallback.md)
for what it reads and how. Report reading problems to
[normalizer-tr](https://github.com/erdemtuna/normalizer-tr/issues); fixes there
reach this package through the dependency.

## Reports

Every normalization produces a `NormalizationReport`. Pass `on_report`, sync or
async, to log, count or alert on what was left unresolved or assumed:

```python
from pipecat_normalizer_tr import NormalizationReport, TurkishTextNormalizer


async def on_report(report: NormalizationReport):
    if report.issues:  # preserved as written
        logger.info(f"Unresolved: {report.describe()}")
    if report.fallbacks:  # read with an assumption
        metrics.increment("tts.normalizer.fallback", len(report.fallbacks))


normalizer = TurkishTextNormalizer(policy="preserve", on_report=on_report)
```

| Field | Meaning |
|---|---|
| `input_text`, `output_text` | The text before and after normalization. |
| `text_type` | The Pipecat text type, such as `"sentence"`. |
| `policy` | The policy used. |
| `complete` | normalizer-tr's `complete` flag; `False` when an error occurred. |
| `issues` | normalizer-tr `Issue` records: expressions left as written, or the issues attached to an error. |
| `fallbacks` | normalizer-tr `FallbackDiagnostic` records: assumptions made by `fallback`. |
| `error` | The `normalizer_tr.NormalizationError`, if normalization failed. |
| `elapsed_ms` | Time spent in normalizer-tr. |
| `changed`, `has_diagnostics` | Whether the text changed; whether there is an issue, fallback or error. |

`report.describe()` gives one line per diagnostic, for example
`ambiguous '05.03.2026': expression requires an explicit supported cue or hint`.
Byte offsets in `issues` and `fallbacks` refer to the UTF-8 input;
`report.span_text(start, end)` returns the text they point to.

Diagnostic labels and error codes come from normalizer-tr and are open sets:
a later normalizer-tr minor release can add new ones, so keep a default branch
when matching them. Explanation text is not a stable contract.

An exception raised by `on_report` is logged and otherwise ignored. With
`log_diagnostics=True` (the default), issues and fallbacks are also logged at
DEBUG level and errors at WARNING level through loguru, like Pipecat's own
logs. `normalizer.normalize(text)` returns a report directly, without logging
or callbacks.

## Failure behavior

The transform never raises into Pipecat, so a turn never goes silent. If
normalizer-tr reports an error, the text goes to the TTS unchanged and the error
is logged at WARNING level and reported in `report.error`. Errors include an
unresolved expression under `reject` (`unresolved`), control characters
(`invalid_input`), input over normalizer-tr's 32 KiB limit (`limit_exceeded`)
and a `deadline_ms` overrun (`deadline_exceeded`).

The transform also passes text through unchanged, without calling
normalizer-tr, when it is disabled, when the text is only whitespace, and for
token text unless `normalize_tokens=True`.
