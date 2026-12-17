"""Pipeline-level tests: the transform and aggregator inside a real Pipecat pipeline."""

from collections.abc import AsyncGenerator

import pytest
from normalizer_tr import Normalizer
from pipecat.frames.frames import (
    AggregatedTextFrame,
    Frame,
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMTextFrame,
    TTSAudioRawFrame,
    TTSTextFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.processors.aggregators.llm_text_processor import LLMTextProcessor
from pipecat.services.settings import TTSSettings
from pipecat.services.tts_service import TextAggregationMode, TTSService
from pipecat.tests.utils import run_test

from pipecat_normalizer_tr import TurkishSentenceAggregator, TurkishTextNormalizer

_SAMPLE_RATE = 16000


class RecordingTTSService(TTSService):
    """HTTP-style TTS service that records the text it is asked to synthesize."""

    def __init__(self, **kwargs):
        super().__init__(
            push_start_frame=True,
            push_stop_frames=True,
            sample_rate=_SAMPLE_RATE,
            stop_frame_timeout_s=0.1,
            settings=TTSSettings(model=None, voice=None, language="tr"),
            **kwargs,
        )
        self.raw_requests: list[str] = []

    @property
    def requests(self) -> list[str]:
        """Synthesized texts without the whitespace Pipecat may add around them."""
        return [text.strip() for text in self.raw_requests]

    def can_generate_metrics(self) -> bool:
        return False

    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame, None]:
        self.raw_requests.append(text)
        yield TTSAudioRawFrame(
            audio=b"\x00\x01" * 320,
            sample_rate=_SAMPLE_RATE,
            num_channels=1,
            context_id=context_id,
        )


def llm_response(text: str, token_size: int = 3) -> list[Frame]:
    """Frames an LLM service pushes for a reply streamed in small tokens."""
    tokens = [text[i : i + token_size] for i in range(0, len(text), token_size)]
    return [
        LLMFullResponseStartFrame(),
        *(LLMTextFrame(token) for token in tokens),
        LLMFullResponseEndFrame(),
    ]


def spoken_text_frames(frames) -> str:
    """The text Pipecat pushes downstream for the context and clients."""
    return " ".join(
        f.text for f in frames if isinstance(f, (TTSTextFrame, AggregatedTextFrame)) and f.text
    )


async def test_tts_speaks_turkish_amount_and_context_keeps_digits():
    tts = RecordingTTSService(text_transforms=[("*", TurkishTextNormalizer())])

    down, _ = await run_test(tts, frames_to_send=llm_response("Bakiye 2.500 TL."))

    assert tts.requests == ["Bakiye iki bin beş yüz Türk lirası."]
    # The transform only changes what the voice says: the text pushed downstream
    # for the context and the client keeps the digits.
    assert "2.500" in spoken_text_frames(down)
    assert "iki bin" not in spoken_text_frames(down)


async def test_streamed_reply_is_normalized_per_sentence():
    tts = RecordingTTSService(text_transforms=[("*", TurkishTextNormalizer(policy="fallback"))])

    await run_test(
        tts,
        frames_to_send=llm_response(
            "Bakiye 2.500 TL. Son ödeme 05.03.2026. Saat 14.30'da 12,5 km koşu var.",
            token_size=2,
        ),
    )

    assert tts.requests == [
        "Bakiye iki bin beş yüz Türk lirası.",
        "Son ödeme beş Mart iki bin yirmi altı.",
        "Saat on dört otuzda on iki virgül beş kilometre koşu var.",
    ]


async def test_llm_text_processor_with_turkish_aggregator_keeps_ordinals():
    tts = RecordingTTSService(text_transforms=[("*", TurkishTextNormalizer())])
    pipeline = Pipeline([LLMTextProcessor(text_aggregator=TurkishSentenceAggregator()), tts])

    await run_test(
        pipeline,
        frames_to_send=llm_response("Lütfen 3. maddeyi okuyun. Bakiye 2.500 TL.", token_size=1),
    )

    # The ordinal reaches normalizer-tr in one sentence; how it is read is up to it.
    normalizer = Normalizer()
    assert tts.requests == [
        normalizer.normalize("Lütfen 3. maddeyi okuyun.").normalized_text,
        "Bakiye iki bin beş yüz Türk lirası.",
    ]


@pytest.mark.parametrize("with_processor", [False, True])
async def test_token_streaming(with_processor):
    # In token mode the TTS hands single tokens to its transforms, so the
    # normalizer leaves them alone; an LLMTextProcessor in front restores
    # sentences, and with them normalization.
    tts = RecordingTTSService(
        text_aggregation_mode=TextAggregationMode.TOKEN,
        text_transforms=[("*", TurkishTextNormalizer())],
    )
    processors = [tts]
    if with_processor:
        processors.insert(0, LLMTextProcessor(text_aggregator=TurkishSentenceAggregator()))

    await run_test(Pipeline(processors), frames_to_send=llm_response("Bakiye 2.500 TL."))

    if with_processor:
        assert tts.requests == ["Bakiye iki bin beş yüz Türk lirası."]
    else:
        assert "".join(tts.raw_requests) == "Bakiye 2.500 TL."
