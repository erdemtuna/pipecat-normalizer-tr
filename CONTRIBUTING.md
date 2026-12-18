# Contributing

Report reading problems (how a number, date or symbol is spoken) to
[normalizer-tr](https://github.com/erdemtuna/normalizer-tr/issues); this package
passes its output through unchanged. Report Pipecat integration problems here,
with a minimal synthetic example: the text, the policy, what the TTS received,
what you expected, and your Pipecat, normalizer-tr and Python versions. Do not
include credentials or private customer text.

## Set up

Install [uv](https://docs.astral.sh/uv/), then:

```sh
git clone https://github.com/erdemtuna/pipecat-normalizer-tr.git
cd pipecat-normalizer-tr
uv sync --group dev
```

## Checks

```sh
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

CI runs the same checks, the tests against Pipecat 1.12.0 and 1.19.0 on Python
3.11–3.14 on Ubuntu and Windows, the offline example, and a build with
`twine check --strict`.

## Code layout

| Path | Contents |
|---|---|
| `src/pipecat_normalizer_tr/transform.py` | `TurkishTextNormalizer`, `NormalizationReport` and the policy type |
| `src/pipecat_normalizer_tr/aggregator.py` | `TurkishSentenceAggregator` |
| `tests/test_transform.py` | The transform on its own, including a test that its output equals normalizer-tr's |
| `tests/test_aggregator.py` | Sentence boundaries with 1–7 character tokens |
| `tests/test_pipeline.py` | The transform and aggregator inside real Pipecat pipelines (`LLMTextProcessor` → TTS service) |
| `examples/` | See the [examples guide](https://github.com/erdemtuna/pipecat-normalizer-tr/blob/main/examples/README.md) |

The transform must not add readings, hints or rules of its own, and must not
raise into Pipecat: on a normalizer-tr error it returns the text unchanged.

## Moving to a new normalizer-tr minor version

1. Read its *Breaking changes* and *Behavior changes* in the
   [normalizer-tr changelog](https://github.com/erdemtuna/normalizer-tr/blob/main/CHANGELOG.md).
2. Update the pin in `pyproject.toml`.
3. Run the tests and the offline demo, and update the outputs quoted in the
   README and `docs/`.
4. Note the move in `CHANGELOG.md`.

## Releasing

1. Set `version` in `pyproject.toml` and date the entry in `CHANGELOG.md`.
2. Merge to `main` with CI green.
3. Publish a GitHub release tagged `v<version>` on that commit, with the
   changelog entry as notes.

Publishing the release runs [`release.yml`](https://github.com/erdemtuna/pipecat-normalizer-tr/blob/main/.github/workflows/release.yml),
which checks that the tag matches the package version, builds the sdist and
wheel, and uploads them to PyPI with trusted publishing (environment `pypi`).
