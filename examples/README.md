# Examples

Run the examples from a clone of the repository with [uv](https://docs.astral.sh/uv/).

## Offline demo

[`offline-demo.py`](https://github.com/erdemtuna/pipecat-normalizer-tr/blob/main/examples/offline-demo.py)
needs no API keys or audio devices. It prints what a TTS service receives as
written and with each policy, then streams a reply token by token through
`LLMTextProcessor` with `TurkishSentenceAggregator` into a TTS service that
prints the text it would synthesize.

```sh
uv run examples/offline-demo.py
```

## Turkish voice agent

[`voice-agent-turkish.py`](https://github.com/erdemtuna/pipecat-normalizer-tr/blob/main/examples/voice-agent-turkish.py)
is a Turkish voice agent: Deepgram STT, an OpenAI LLM and a local Piper voice for
TTS, over Pipecat's SmallWebRTC transport. Unresolved expressions are logged by
its `on_report` callback.

Start a Piper HTTP server with the Turkish voice:

```sh
uv sync --group examples
uv run python -m piper.download_voices tr_TR-dfki-medium
uv run python -m piper.http_server -m tr_TR-dfki-medium    # port 5000
```

Then, in another terminal:

```sh
cp examples/env.example .env    # fill in DEEPGRAM_API_KEY and OPENAI_API_KEY
uv run examples/voice-agent-turkish.py
```

Open http://localhost:7860/client, allow the microphone and ask about your
balance. [`env.example`](https://github.com/erdemtuna/pipecat-normalizer-tr/blob/main/examples/env.example)
also sets the Piper URL and voice, and `NORMALIZER_POLICY` (`preserve` or
`fallback`).

Pipecat's Piper integration (the `pipecat-ai[piper]` extra, installed by the
`examples` group) depends on `piper-tts`, which is GPL-3.0 licensed. It is not a
dependency of this package.
