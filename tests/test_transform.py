import pytest
from loguru import logger
from normalizer_tr import NormalizationError, Normalizer

from pipecat_normalizer_tr import NormalizationReport, TurkishTextNormalizer


async def test_turkish_amount_with_grouping_period_is_read_in_turkish():
    # In Turkish the period groups thousands: 2.500 is two thousand five hundred.
    normalizer = TurkishTextNormalizer()

    assert await normalizer("Bakiye 2.500 TL.", "sentence") == (
        "Bakiye iki bin beş yüz Türk lirası."
    )


@pytest.mark.parametrize("policy", ["preserve", "fallback"])
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("5 km yürüyün.", "beş kilometre yürüyün."),
        ("%50 indirim var.", "yüzde elli indirim var."),
        ("Fiyat 12,50 €.", "Fiyat on iki avro elli sent."),
        ("Toplam 1.250,75 TL.", "Toplam bin iki yüz elli Türk lirası yetmiş beş kuruş."),
    ],
)
async def test_unambiguous_expressions_are_normalized_with_both_policies(policy, text, expected):
    normalizer = TurkishTextNormalizer(policy=policy)

    assert await normalizer(text, "sentence") == expected


async def test_preserve_keeps_ambiguous_expression_and_reports_it():
    reports: list[NormalizationReport] = []
    normalizer = TurkishTextNormalizer(on_report=reports.append)

    out = await normalizer("Son ödeme 05.03.2026.", "sentence")

    assert out == "Son ödeme 05.03.2026."
    (report,) = reports
    assert not report.complete
    assert report.policy == "preserve"
    assert report.text_type == "sentence"
    assert [report.span_text(i.start_byte, i.end_byte) for i in report.issues] == ["05.03.2026"]
    assert report.describe()[0].startswith("ambiguous '05.03.2026'")


async def test_fallback_reads_ambiguous_expression_and_reports_assumption():
    reports: list[NormalizationReport] = []
    normalizer = TurkishTextNormalizer(policy="fallback", on_report=reports.append)

    out = await normalizer("Son ödeme 05.03.2026.", "sentence")

    assert out == "Son ödeme beş Mart iki bin yirmi altı."
    (report,) = reports
    assert report.complete
    assert report.changed
    assert [report.span_text(f.start_byte, f.end_byte) for f in report.fallbacks] == ["05.03.2026"]


async def test_policy_can_change_at_runtime():
    normalizer = TurkishTextNormalizer()
    assert await normalizer("Son ödeme 05.03.2026.", "sentence") == "Son ödeme 05.03.2026."

    normalizer.policy = "fallback"

    assert normalizer.policy == "fallback"
    assert await normalizer("Son ödeme 05.03.2026.", "sentence") == (
        "Son ödeme beş Mart iki bin yirmi altı."
    )


def test_invalid_policy_is_rejected():
    with pytest.raises(ValueError):
        TurkishTextNormalizer(policy="strict")  # type: ignore[arg-type]
    normalizer = TurkishTextNormalizer()
    with pytest.raises(ValueError):
        normalizer.policy = "guess"  # type: ignore[assignment]


async def test_reject_sends_ambiguous_sentence_unchanged_and_reports_the_error():
    reports: list[NormalizationReport] = []
    normalizer = TurkishTextNormalizer(policy="reject", on_report=reports.append)
    text = "Son ödeme 05.03.2026."

    assert await normalizer(text, "sentence") == text
    (report,) = reports
    assert report.policy == "reject"
    assert not report.complete
    assert report.error is not None
    with pytest.raises(NormalizationError) as expected:
        Normalizer().normalize(text, ambiguity_policy="reject")
    assert report.error.code == expected.value.code == "unresolved"
    assert [report.span_text(i.start_byte, i.end_byte) for i in report.issues] == ["05.03.2026"]


@pytest.mark.parametrize(
    "text", ["Bakiye 2.500 TL.", "Lütfen 3. taksiti ödeyin.", "Saat 14:30'da 5 km koşu."]
)
async def test_reject_reads_unambiguous_sentence_like_preserve(text):
    rejecting = TurkishTextNormalizer(policy="reject")
    preserving = TurkishTextNormalizer(policy="preserve")

    assert await rejecting(text, "sentence") == await preserving(text, "sentence")
    assert rejecting.normalize(text).error is None


async def test_policy_can_be_set_to_reject_at_runtime():
    normalizer = TurkishTextNormalizer()

    normalizer.policy = "reject"

    assert normalizer.policy == "reject"
    assert normalizer.normalize("Son ödeme 05.03.2026.").error is not None


async def test_tokens_pass_through_with_a_single_warning():
    messages: list[str] = []
    sink = logger.add(messages.append, level="WARNING")
    try:
        normalizer = TurkishTextNormalizer()
        assert await normalizer("2", "token") == "2"
        assert await normalizer(".500 TL", "token") == ".500 TL"
    finally:
        logger.remove(sink)

    assert len(messages) == 1
    assert "token" in messages[0]


async def test_tokens_are_normalized_when_enabled():
    normalizer = TurkishTextNormalizer(normalize_tokens=True)

    assert await normalizer("500 TL", "token") == "beş yüz Türk lirası"


@pytest.mark.parametrize("text", ["", " ", "\n", "\r\n"])
async def test_whitespace_passes_through(text):
    reports = []
    normalizer = TurkishTextNormalizer(on_report=reports.append)

    assert await normalizer(text, "sentence") == text
    assert reports == []


async def test_disabled_transform_passes_text_through():
    normalizer = TurkishTextNormalizer(enabled=False)
    assert await normalizer("Bakiye 2.500 TL.", "sentence") == "Bakiye 2.500 TL."

    normalizer.enabled = True

    assert await normalizer("Bakiye 2.500 TL.", "sentence") != "Bakiye 2.500 TL."


async def test_normalizer_error_sends_text_unchanged_and_reports_it():
    # A control character is rejected by normalizer-tr in every policy. Raising
    # from a Pipecat text transform would drop the turn's audio.
    reports: list[NormalizationReport] = []
    normalizer = TurkishTextNormalizer(on_report=reports.append)
    text = "Bakiye\x07 2.500 TL."

    assert await normalizer(text, "sentence") == text
    (report,) = reports
    assert report.error is not None
    assert report.error.code == "invalid_input"
    assert not report.changed


async def test_async_report_callback_is_awaited():
    seen = []

    async def on_report(report):
        seen.append(report.output_text)

    normalizer = TurkishTextNormalizer(on_report=on_report)
    await normalizer("5 km.", "sentence")

    assert seen == ["beş kilometre."]


async def test_failing_report_callback_does_not_break_speech():
    def on_report(report):
        raise RuntimeError("boom")

    normalizer = TurkishTextNormalizer(on_report=on_report)

    assert await normalizer("5 km.", "sentence") == "beş kilometre."


def test_normalize_returns_report_without_gating():
    normalizer = TurkishTextNormalizer(enabled=False)

    report = normalizer.normalize("500 TL", "token")

    assert report.output_text == "beş yüz Türk lirası"
    assert report.text_type == "token"
    assert normalizer.normalizer_id.startswith("normalizer-tr/")


@pytest.mark.parametrize("policy", ["preserve", "fallback", "reject"])
@pytest.mark.parametrize(
    "text",
    [
        "Lütfen 3. taksiti ödeyin.",
        "TC kimlik 12345678901.",
        "Bugün 15 Mart 2026, saat 14:30.",
        "XIV. yüzyılda yazıldı.",
    ],
)
async def test_output_is_exactly_what_normalizer_tr_returns(policy, text):
    # The adapter adds no readings or hints of its own: what the TTS gets is
    # normalizer-tr's output for the same text and policy.
    expected = Normalizer().normalize(text, ambiguity_policy=policy).normalized_text

    assert await TurkishTextNormalizer(policy=policy)(text, "sentence") == expected
