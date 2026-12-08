# Draft: pipecat-ai/docs pull request

> Status: draft only. Nothing has been opened. Prerequisites from
> [COMMUNITY_INTEGRATIONS.md](https://github.com/pipecat-ai/pipecat/blob/main/COMMUNITY_INTEGRATIONS.md):
> public repository, package on PyPI, a 30–60 s demo video, and a post in the
> `#community-integrations` Discord channel after the PR is opened.

## Files to change in a fork of `pipecat-ai/docs`

1. `api-reference/server/services/supported-services.mdx`: add a row to the
   **Extensions** table ("built from frame processors rather than wrapping a
   third-party API"), keeping alphabetical order:

   ```mdx
   | [Pipecat Normalizer TR](/api-reference/server/extensions/pipecat-normalizer-tr) | `uv add pipecat-normalizer-tr` | Community  |
   ```

2. New page `api-reference/server/extensions/pipecat-normalizer-tr.mdx`
   (content below).

3. `docs.json`: add `"api-reference/server/extensions/pipecat-normalizer-tr"` to
   the navigation group next to `"api-reference/server/extensions/pipecat-guardrails"`.
   Existing extension pages have no redirect entry; add one only if reviewers ask.

## PR title

```
Add Pipecat Normalizer TR (Turkish text normalization) to community extensions
```

## PR description

```markdown
Adds [pipecat-normalizer-tr](https://github.com/erdemtuna/pipecat-normalizer-tr),
a community-maintained text transform that normalizes Turkish text before TTS:
numbers, amounts, dates, times, percentages, units and symbols are spelled out
in Turkish (`Bakiye 2.500 TL.` → `Bakiye iki bin beş yüz Türk lirası.`).

It addresses the Turkish case of pipecat-ai/pipecat#7265, where the English-only
`VoiceFormatter` reads `2.500` as "two point five zero zero".

- Supported Services: new row under **Extensions** (Community).
- New page: `api-reference/server/extensions/pipecat-normalizer-tr.mdx`.
- Navigation: page added to `docs.json`.

Repository: https://github.com/erdemtuna/pipecat-normalizer-tr
PyPI: https://pypi.org/project/pipecat-normalizer-tr/
Tested with Pipecat v1.18.0 (also v1.17.0 and v1.12.0 in CI).
Demo video: <link>

Maintainer: @erdemtuna (also the author of normalizer-tr).
```

## Page draft: `api-reference/server/extensions/pipecat-normalizer-tr.mdx`

````mdx
---
title: "Pipecat Normalizer TR"
description: "Turkish text normalization for TTS: numbers, amounts, dates and units spelled out in Turkish before the voice reads them"
---

import { CommunityMaintained } from "/snippets/community-maintained.mdx";

<CommunityMaintained
  maintainer="erdemtuna"
  maintainerUrl="https://github.com/erdemtuna"
  repo="https://github.com/erdemtuna/pipecat-normalizer-tr"
/>

## Overview

`TurkishTextNormalizer` is a TTS text transform that turns written Turkish into
the words a speaker would say, using [normalizer-tr](https://github.com/erdemtuna/normalizer-tr):
`Bakiye 2.500 TL.` becomes `Bakiye iki bin beş yüz Türk lirası.` It runs locally,
needs no API key, and changes only what the voice says; the conversation context
keeps the text as the LLM wrote it.

normalizer-tr does not guess. An expression it cannot resolve is left as written
(`policy="preserve"`, the default) or read with a documented preference
(`policy="fallback"`), and every case is reported to an optional callback.

`TurkishSentenceAggregator` is a sentence aggregator for `LLMTextProcessor` that
keeps Turkish ordinals (`3. taksit`) in one sentence while a reply streams.

<CardGroup cols={2}>
  <Card
    title="Source Repository"
    icon="github"
    href="https://github.com/erdemtuna/pipecat-normalizer-tr"
  >
    Source code, examples, and issues for Pipecat Normalizer TR
  </Card>
  <Card
    title="PyPI Package"
    icon="cube"
    href="https://pypi.org/project/pipecat-normalizer-tr/"
  >
    The `pipecat-normalizer-tr` package on PyPI
  </Card>
</CardGroup>

## Installation

This is a community-maintained package distributed separately from `pipecat-ai`:

```bash
uv add pipecat-normalizer-tr
```

## Prerequisites

None. Normalization runs locally; no account or API key is required. Use a TTS
voice that speaks Turkish.

## Configuration

`TurkishTextNormalizer` parameters:

| Parameter          | Default      | Description                                                              |
| ------------------ | ------------ | ------------------------------------------------------------------------ |
| `policy`           | `"preserve"` | `"preserve"` leaves unresolved expressions as written; `"fallback"` reads them with normalizer-tr's preference. Settable at runtime. |
| `hint_ordinals`    | `False`      | Read `3. taksit` as "üçüncü taksit".                                     |
| `on_report`        | `None`       | Sync or async callback receiving a `NormalizationReport` per text.       |
| `log_diagnostics`  | `True`       | Log issues and fallbacks (DEBUG) and errors (WARNING) with loguru.       |
| `normalize_tokens` | `False`      | Also normalize token text in `TextAggregationMode.TOKEN`.                |
| `enabled`          | `True`       | Toggle at runtime, e.g. when the conversation changes language.          |

## Usage

```python
from pipecat.processors.aggregators.llm_text_processor import LLMTextProcessor
from pipecat.services.cartesia.tts import CartesiaTTSService
from pipecat.transcriptions.language import Language
from pipecat.utils.text.transforms import strip_markdown
from pipecat_normalizer_tr import TurkishSentenceAggregator, TurkishTextNormalizer

llm_text_processor = LLMTextProcessor(text_aggregator=TurkishSentenceAggregator())

tts = CartesiaTTSService(
    api_key=os.getenv("CARTESIA_API_KEY"),
    settings=CartesiaTTSService.Settings(voice="...", language=Language.TR),
    text_transforms=[("*", strip_markdown), ("*", TurkishTextNormalizer())],
)

pipeline = Pipeline([
    transport.input(),
    stt,
    user_aggregator,
    llm,
    llm_text_processor,
    tts,
    transport.output(),
    assistant_aggregator,
])
```

Do not combine it with `VoiceFormatter`'s number, currency, date, percentage or
unit expansions, which write English, or with a TTS engine that already
normalizes Turkish text itself. See the repository README for details.

## Compatibility

Tested with Pipecat v1.18.0. Requires `pipecat-ai>=1.12.0`.
````
