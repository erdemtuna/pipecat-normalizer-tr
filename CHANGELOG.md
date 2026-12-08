# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-08

### Added

- `TurkishTextNormalizer`, a Pipecat text transform that normalizes Turkish text
  with normalizer-tr before it reaches the TTS service. Supports the `preserve`
  (default) and `fallback` ambiguity policies, switchable at runtime.
- `hint_ordinals` option that reads `3. taksit` as *üçüncü taksit* by passing
  ordinal hints to normalizer-tr.
- `NormalizationReport` with issues, fallbacks, hints and errors, delivered to an
  optional sync or async `on_report` callback and logged with loguru.
- Token text (`TextAggregationMode.TOKEN`) is passed through unchanged unless
  `normalize_tokens=True`; normalizer-tr errors send the text unchanged instead
  of silencing the turn.
- `TurkishSentenceAggregator`, a sentence aggregator for `LLMTextProcessor`
  that does not split a sentence after a Turkish ordinal on Pipecat 1.12–1.17.
- Examples: `offline-demo.py` (no API keys) and `voice-agent-turkish.py`.
- Tested with Pipecat 1.12.0, 1.17.0 and 1.18.0 and normalizer-tr 0.8.2.

[Unreleased]: https://github.com/erdemtuna/pipecat-normalizer-tr/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/erdemtuna/pipecat-normalizer-tr/releases/tag/v0.1.0
