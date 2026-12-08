#
# Copyright (c) 2026, Erdem Tuna
#
# SPDX-License-Identifier: Apache-2.0
#

"""See what a TTS service would receive, with no API keys or audio devices.

Part 1 compares Pipecat's ``VoiceFormatter`` (English-only, pipecat-ai/pipecat#7265)
with ``TurkishTextNormalizer`` in both policies.

Part 2 runs a real Pipecat pipeline: a reply is streamed token by token, as an LLM
would stream it, through ``LLMTextProcessor`` with ``TurkishSentenceAggregator``
into a TTS service that prints the text it is asked to synthesize.

Run::

    uv run examples/offline-demo.py
"""

import asyncio
import sys
from collections.abc import AsyncGenerator

from pipecat.frames.frames import (
    EndFrame,
    Frame,
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMTextFrame,
    TTSAudioRawFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineWorker
from pipecat.processors.aggregators.llm_text_processor import LLMTextProcessor
from pipecat.services.settings import TTSSettings
from pipecat.services.tts_service import TTSService
from pipecat.utils.text.transforms import VoiceFormatter
from pipecat.workers.runner import WorkerRunner

from pipecat_normalizer_tr import TurkishSentenceAggregator, TurkishTextNormalizer

SAMPLES = [
    "Bakiye 2.500 TL.",
    "5 km yürüyün.",
    "Toplam 1.250,75 TL, %18 KDV dahil.",
    "Son ödeme tarihi 05.03.2026, saat 14:30.",
    "Lütfen 3. taksiti ödeyin.",
]

REPLY = (
    "Merhaba! Hesabınızdaki bakiye 2.500 TL. Lütfen 3. taksiti 05.03.2026 tarihine "
    "kadar ödeyin. Toplam borcunuz 1.250,75 TL ve faiz oranı %3,5."
)


class PrintingTTSService(TTSService):
    """A TTS service that prints its input instead of synthesizing it."""

    def __init__(self, **kwargs):
        super().__init__(
            push_start_frame=True,
            push_stop_frames=True,
            sample_rate=16000,
            settings=TTSSettings(model=None, voice=None, language="tr"),
            **kwargs,
        )

    def can_generate_metrics(self) -> bool:
        return False

    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame, None]:
        print(f"  TTS <- {text.strip()!r}")
        yield TTSAudioRawFrame(
            audio=b"\x00\x00" * 160, sample_rate=16000, num_channels=1, context_id=context_id
        )


async def compare_formatters():
    print("Part 1: what each transform sends to the TTS\n")
    transforms = {
        "VoiceFormatter(expand_numbers=True)": VoiceFormatter(expand_numbers=True),
        'TurkishTextNormalizer(policy="preserve")': TurkishTextNormalizer(),
        'TurkishTextNormalizer(policy="fallback")': TurkishTextNormalizer(policy="fallback"),
        'TurkishTextNormalizer(policy="fallback", hint_ordinals=True)': TurkishTextNormalizer(
            policy="fallback", hint_ordinals=True
        ),
    }
    for sample in SAMPLES:
        print(f"{sample}")
        for name, transform in transforms.items():
            print(f"  {name:60} {await transform(sample, 'sentence')}")
        print()


async def stream_through_pipeline():
    print("Part 2: a streamed reply in a Pipecat pipeline\n")
    normalizer = TurkishTextNormalizer(policy="fallback", hint_ordinals=True)
    tts = PrintingTTSService(text_transforms=[("*", normalizer)])
    pipeline = Pipeline([LLMTextProcessor(text_aggregator=TurkishSentenceAggregator()), tts])
    worker = PipelineWorker(pipeline)

    tokens = [REPLY[i : i + 4] for i in range(0, len(REPLY), 4)]
    await worker.queue_frames(
        [
            LLMFullResponseStartFrame(),
            *(LLMTextFrame(token) for token in tokens),
            LLMFullResponseEndFrame(),
            EndFrame(),
        ]
    )

    runner = WorkerRunner(handle_sigint=False)
    await runner.add_workers(worker)
    await runner.run()


async def main():
    from loguru import logger

    logger.remove()
    logger.add(sys.stderr, level="WARNING")

    await compare_formatters()
    await stream_through_pipeline()


if __name__ == "__main__":
    asyncio.run(main())
