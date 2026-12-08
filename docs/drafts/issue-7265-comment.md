# Draft: comment on pipecat-ai/pipecat#7265

> Status: draft only. Not posted. Post after the repository is public and the
> package is on PyPI, so the links work for readers.

---

For Turkish, there is a community package that covers direction 2 outside core,
in case it helps users while this is decided:
[pipecat-normalizer-tr](https://github.com/erdemtuna/pipecat-normalizer-tr). It is a
regular TTS text transform backed by [normalizer-tr](https://github.com/erdemtuna/normalizer-tr)
(a Rust Turkish normalizer, Apache-2.0), so it composes with option 1: turn the
English expansions off and register the Turkish one.

```python
from pipecat_normalizer_tr import TurkishTextNormalizer

tts = CartesiaTTSService(
    ...,
    settings=CartesiaTTSService.Settings(voice=..., language=Language.TR),
    text_transforms=[("*", strip_markdown), ("*", TurkishTextNormalizer())],
)
```

On the inputs from this issue (Pipecat 1.17.0, normalizer-tr 0.8.2):

| input | `VoiceFormatter(expand_numbers=True)` | `TurkishTextNormalizer()` |
|---|---|---|
| `Bakiye 2.500 TL.` | `Bakiye two point five zero zero T L.` | `Bakiye iki bin beş yüz Türk lirası.` |
| `5 km yürüyün.` | `five kilometers yürüyün.` | `beş kilometre yürüyün.` |
| `Son ödeme tarihi 05.03.2026, saat 14:30.` | `Son ödeme tarihi five point zero three.two thousand and twenty-six, saat fourteen:thirty.` | `Son ödeme tarihi beş Mart iki bin yirmi altı, saat on dört otuz.` |

Two observations from building it that may be useful for the core design,
whichever direction you take:

1. **Not guessing is a feature.** normalizer-tr leaves an expression it cannot
   resolve as written (`preserve`) or reads it with a documented preference
   (`fallback`), and reports which one happened with byte offsets. For a voice,
   leaving `05.03.2026` to the TTS engine is often safer than a confident wrong
   reading; that is the same argument as option 1, applied per expression rather
   than per language. If core transforms ever become language-aware, a way to
   surface "left as written" diagnostics would help users tune prompts.
2. **Granularity.** Transforms see one aggregation, so in `TOKEN` mode `2.500`
   can arrive as `2` / `.` / `500`. The package passes token text through
   unchanged and recommends an `LLMTextProcessor` in front of the TTS for token
   streaming. A note in the `TextTransform` / `VoiceFormatter` docs that number
   transforms need sentence aggregation might save others the same debugging.
   (Turkish ordinals such as `3. taksit` were also split into two sentences
   before 1.18.0; thanks for the sentencex update that fixed it when the TTS
   language is Turkish.)

Happy to help test option 1 or a Turkish path for option 2 if useful.
