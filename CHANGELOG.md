# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed

- CI tests Pipecat 1.19.0, the latest release, instead of 1.18.0, alongside the
  minimum 1.12.0.

## [0.2.0] - 2026-12-17

Adds the `reject` policy. The `preserve` and `fallback` policies and the default
are unchanged.

### Added

- `policy="reject"`, passed to normalizer-tr as its `reject` policy, in the
  constructor and the runtime `policy` setter. A sentence with an unresolved
  expression goes to the TTS as written and normalizer-tr's `unresolved` error is
  reported in `report.error`, with the unresolved spans in `report.issues`;
  other sentences are read exactly as under `preserve`. The offline demo shows
  all three policies.

### Changed

- The README is now a short landing page: what the package does, install, a
  minimal example and a documentation index. The detail moved into guides:
  `docs/usage.md`, `docs/policies.md`, `docs/streaming.md` and
  `docs/compatibility.md`, plus `examples/README.md` and `CONTRIBUTING.md`.
- The sdist includes the new guides.
- `docs/compatibility.md` explains why Python 3.15 is not supported yet:
  pipecat-ai depends on onnxruntime, which has no CPython 3.15 wheels
  ([microsoft/onnxruntime#33271](https://github.com/microsoft/onnxruntime/issues/33271)).

## [0.1.0] - 2026-12-17

First release.

### Added

- `TurkishTextNormalizer`, a Pipecat text transform that normalizes Turkish text
  with normalizer-tr before it reaches the TTS service. Supports the `preserve`
  (default) and `fallback` ambiguity policies, switchable at runtime. It passes
  normalizer-tr's output and diagnostics through unchanged and adds no readings
  of its own.
- `NormalizationReport` with issues, fallbacks and errors, delivered to an
  optional sync or async `on_report` callback and logged with loguru.
- Token text (`TextAggregationMode.TOKEN`) is passed through unchanged unless
  `normalize_tokens=True`; normalizer-tr errors send the text unchanged instead
  of silencing the turn.
- `TurkishSentenceAggregator`, a sentence aggregator for `LLMTextProcessor`
  that does not split a sentence after a Turkish ordinal on Pipecat 1.12–1.17
  (Pipecat 1.18.0 handles this itself when the TTS language is Turkish).
- Examples: `offline-demo.py` (no API keys) and `voice-agent-turkish.py`
  (Deepgram, OpenAI and a local Piper voice).
- Requires normalizer-tr 0.11 (`>=0.11,<0.12`). normalizer-tr changes readings
  only in minor releases; a deadline overrun is its `deadline_exceeded` error,
  and the text then goes to the TTS unchanged.
- Tested with Pipecat 1.12.0 and 1.18.0 on Python 3.11–3.14, Ubuntu and Windows.

[Unreleased]: https://github.com/erdemtuna/pipecat-normalizer-tr/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/erdemtuna/pipecat-normalizer-tr/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/erdemtuna/pipecat-normalizer-tr/releases/tag/v0.1.0
