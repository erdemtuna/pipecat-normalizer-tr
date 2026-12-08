#
# Copyright (c) 2026, Erdem Tuna
#
# SPDX-License-Identifier: Apache-2.0
#

"""Turkish voice agent whose TTS reads numbers, amounts and dates in Turkish.

Deepgram transcribes the user, OpenAI answers in Turkish and a local Piper voice
speaks the answer. Piper has no Turkish text normalization of its own, which is
the kind of engine this package is for. Two pieces from pipecat-normalizer-tr
sit between the LLM and the voice:

- ``LLMTextProcessor(text_aggregator=TurkishSentenceAggregator())`` cuts the
  streamed reply into sentences without splitting ``"3. taksit"`` after ``"3."``.
  Needed on Pipecat 1.12-1.17; harmless on 1.18.
- ``TurkishTextNormalizer`` on the TTS turns ``"Bakiye 2.500 TL."`` into
  ``"Bakiye iki bin beş yüz Türk lirası."`` before Piper reads it. The
  conversation context keeps the text as the LLM wrote it.

Run a Piper HTTP server with a Turkish voice::

    uv sync --group examples
    uv run python -m piper.download_voices tr_TR-dfki-medium
    uv run python -m piper.http_server -m tr_TR-dfki-medium

then, in another terminal::

    cp examples/env.example .env   # and fill in the keys
    uv run examples/voice-agent-turkish.py

then open http://localhost:7860/client and allow the microphone.
"""

import os

import aiohttp
from dotenv import load_dotenv
from loguru import logger
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.frames.frames import LLMRunFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.processors.aggregators.llm_text_processor import LLMTextProcessor
from pipecat.runner.types import RunnerArguments
from pipecat.runner.utils import create_transport
from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.piper.tts import PiperHttpTTSService
from pipecat.transcriptions.language import Language
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pipecat.utils.text.transforms import strip_markdown
from pipecat.workers.runner import WorkerRunner

from pipecat_normalizer_tr import (
    NormalizationReport,
    TurkishSentenceAggregator,
    TurkishTextNormalizer,
)

load_dotenv(override=True)

transport_params = {
    "webrtc": lambda: TransportParams(audio_in_enabled=True, audio_out_enabled=True),
}

SYSTEM_INSTRUCTION = (
    "Sen Türkçe konuşan bir bankacılık asistanısın. Yanıtların sesli okunacak; emoji, "
    "madde işareti veya biçimlendirme kullanma. Tutarları, tarihleri ve saatleri rakamla "
    "yaz (örneğin 2.500 TL, 05.03.2026, 14:30). Kısa ve yardımsever yanıt ver."
)


def log_unresolved(report: NormalizationReport):
    """Log what the normalizer left as written, so prompts or data can be improved."""
    if report.issues:
        logger.info(f"Left as written for the TTS: {report.describe()}")


async def run_bot(transport: BaseTransport, runner_args: RunnerArguments):
    logger.info("Starting bot")
    async with aiohttp.ClientSession() as session:
        await _run_bot(transport, runner_args, session)


async def _run_bot(
    transport: BaseTransport, runner_args: RunnerArguments, session: aiohttp.ClientSession
):
    stt = DeepgramSTTService(
        api_key=os.environ["DEEPGRAM_API_KEY"],
        settings=DeepgramSTTService.Settings(language=Language.TR),
    )

    llm = OpenAILLMService(
        api_key=os.environ["OPENAI_API_KEY"],
        settings=OpenAILLMService.Settings(system_instruction=SYSTEM_INSTRUCTION),
    )

    # Sentences without splitting ordinals (Pipecat 1.12-1.17). The TTS speaks
    # these as they are.
    llm_text_processor = LLMTextProcessor(text_aggregator=TurkishSentenceAggregator())

    normalizer = TurkishTextNormalizer(
        policy=os.getenv("NORMALIZER_POLICY") or "preserve",  # or "fallback"
        on_report=log_unresolved,
    )

    tts = PiperHttpTTSService(
        base_url=os.getenv("PIPER_URL") or "http://localhost:5000/synthesize",
        aiohttp_session=session,
        settings=PiperHttpTTSService.Settings(
            voice=os.getenv("PIPER_VOICE") or "tr_TR-dfki-medium",
        ),
        # Strip Markdown first, so the normalizer never reads "**" as symbols.
        text_transforms=[("*", strip_markdown), ("*", normalizer)],
    )

    context = LLMContext()
    user_aggregator, assistant_aggregator = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(vad_analyzer=SileroVADAnalyzer()),
    )

    pipeline = Pipeline(
        [
            transport.input(),
            stt,
            user_aggregator,
            llm,
            llm_text_processor,
            tts,
            transport.output(),
            assistant_aggregator,
        ]
    )

    worker = PipelineWorker(
        pipeline,
        params=PipelineParams(enable_metrics=True, enable_usage_metrics=True),
        idle_timeout_secs=runner_args.pipeline_idle_timeout_secs,
    )

    runner = WorkerRunner(handle_sigint=runner_args.handle_sigint)
    await runner.add_workers(worker)

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, client):
        logger.info("Client connected")
        context.add_message(
            {
                "role": "developer",
                "content": (
                    "Kullanıcıyı selamla ve hesabındaki 2.500 TL bakiyenin son ödeme "
                    "tarihinin 05.03.2026 olduğunu söyle."
                ),
            }
        )
        await worker.queue_frames([LLMRunFrame()])

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        logger.info("Client disconnected")
        await runner.cancel()

    await runner.run()


async def bot(runner_args: RunnerArguments):
    """Main bot entry point compatible with Pipecat Cloud."""
    transport = await create_transport(runner_args, transport_params)
    await run_bot(transport, runner_args)


if __name__ == "__main__":
    from pipecat.runner.run import main

    main()
