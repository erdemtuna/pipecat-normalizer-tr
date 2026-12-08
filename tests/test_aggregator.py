import pytest
from pipecat.utils.text.simple_text_aggregator import SimpleTextAggregator

from pipecat_normalizer_tr import TurkishSentenceAggregator

TEXT = (
    "Bakiye 2.500 TL. Son ödeme tarihi 05.03.2026. "
    "Lütfen 1. maddeyi ve 3. sınıf kuralını okuyun. "
    "Saat 14.30'da 12,5 km koşu var. XIV. yüzyılda yazıldı. Toplam 1.250,75 TL!"
)


async def collect(aggregator, text: str, chunk_size: int) -> list[str]:
    out = []
    for i in range(0, len(text), chunk_size):
        async for aggregation in aggregator.aggregate(text[i : i + chunk_size]):
            out.append(aggregation.text)
    remaining = await aggregator.flush()
    if remaining:
        out.append(remaining.text)
    return out


@pytest.mark.parametrize("chunk_size", [1, 2, 3, 7, len(TEXT)])
async def test_numbers_dates_and_ordinals_stay_in_one_sentence(chunk_size):
    sentences = await collect(TurkishSentenceAggregator(), TEXT, chunk_size)

    assert sentences == [
        "Bakiye 2.500 TL.",
        "Son ödeme tarihi 05.03.2026.",
        "Lütfen 1. maddeyi ve 3. sınıf kuralını okuyun.",
        "Saat 14.30'da 12,5 km koşu var.",
        "XIV. yüzyılda yazıldı.",
        "Toplam 1.250,75 TL!",
    ]


@pytest.mark.parametrize(
    "text",
    [
        "Sıra 2. Peki ne yapalım?",
        "Bakiye 2.500 TL. Son ödeme yarın.",
        "Merhaba! Nasılsınız? İyiyim.",
    ],
)
async def test_sentences_not_followed_by_lowercase_split_as_in_pipecat(text):
    # The aggregator only joins an ordinal to lowercase text after it. Anything
    # else is split exactly as Pipecat's own aggregator splits it.
    expected = await collect(SimpleTextAggregator(language="tr"), text, 1)

    assert await collect(TurkishSentenceAggregator(), text, 1) == expected


async def test_held_ordinal_is_flushed_at_end_of_response():
    aggregator = TurkishSentenceAggregator()

    assert await collect(aggregator, "Kazanan 3. oldu", 1) == ["Kazanan 3. oldu"]
    assert await collect(aggregator, "Lütfen 1.", 1) == ["Lütfen 1."]


async def test_text_includes_held_sentence():
    aggregator = TurkishSentenceAggregator()
    async for _ in aggregator.aggregate("Lütfen 1. madde"):
        pass

    assert aggregator.text.text == "Lütfen 1. madde"


async def test_interruption_discards_held_sentence():
    aggregator = TurkishSentenceAggregator()
    async for _ in aggregator.aggregate("Lütfen 1. madde"):
        pass

    await aggregator.handle_interruption()

    assert await collect(aggregator, "Yeni cümle.", 1) == ["Yeni cümle."]


async def test_token_mode_passes_tokens_through():
    aggregator = TurkishSentenceAggregator(aggregation_type="token")

    out = []
    for token in ["Lütfen ", "1", ". ", "maddeyi"]:
        async for aggregation in aggregator.aggregate(token):
            out.append(aggregation.text)

    assert out == ["Lütfen ", "1", ". ", "maddeyi"]
    assert await aggregator.flush() is None
