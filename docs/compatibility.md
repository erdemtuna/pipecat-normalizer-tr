# Compatibility

| | Versions |
|---|---|
| Pipecat | `>=1.12.0,<2`. CI tests 1.12.0 (the minimum) and 1.18.0 (the latest release). 1.12.0 is the first release where TTS sentence splitting follows `Settings.language`. |
| normalizer-tr | `>=0.11,<0.12` |
| Python | 3.11–3.14. Python 3.15 is blocked upstream; see below. |
| Platforms | Linux x86_64, macOS (x86_64 and arm64) and Windows, wherever normalizer-tr has prebuilt wheels. CI runs on Ubuntu and Windows. |

## Python 3.15

normalizer-tr 0.11 ships CPython 3.15 wheels, but Pipecat cannot be installed on
3.15 yet. pipecat-ai 1.12.0 and 1.18.0, the versions CI tests, depend on
`onnxruntime>=1.24.3`,
and no onnxruntime release has 3.15 wheels or an sdist: the latest, 1.32.0,
ships `cp311`–`cp314` only. A CI run with 3.15 fails at dependency resolution
on Ubuntu and Windows for both Pipecat versions
([run](https://github.com/erdemtuna/pipecat-normalizer-tr/actions/runs/50030582772)).
Upstream tracks it in
[microsoft/onnxruntime#33271](https://github.com/microsoft/onnxruntime/issues/33271).
`requires-python` stays `<3.15` until onnxruntime publishes 3.15 wheels and CI
passes on 3.15.

## normalizer-tr versions

normalizer-tr changes readings only in minor releases; patch releases keep
readings and diagnostics unchanged
([normalizer-tr compatibility policy](https://github.com/erdemtuna/normalizer-tr/blob/main/docs/compatibility.md)).
This package pins one normalizer-tr minor version, so the text your TTS
receives changes only when you upgrade pipecat-normalizer-tr. A new release
moves to the next normalizer-tr minor version after its behavior changes are
reviewed, and its changelog says so.

## Caching audio

If you cache synthesized audio, key it on `report.output_text` together with
your voice and model settings; a reading change then only causes cache misses.
If you key on the input text, include `normalizer.normalizer_id` (for example
`normalizer-tr/0.11.0`) in the key.
