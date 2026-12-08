import pytest
from loguru import logger

from pipecat_normalizer_tr import NormalizationReport, TurkishTextNormalizer


async def test_issue_7265_amount_is_read_in_turkish():
    # pipecat-ai/pipecat#7265: VoiceFormatter(expand_numbers=True) reads this as
    # "Bakiye two point five zero zero T L."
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
        TurkishTextNormalizer(policy="reject")  # type: ignore[arg-type]
    normalizer = TurkishTextNormalizer()
    with pytest.raises(ValueError):
        normalizer.policy = "guess"  # type: ignore[assignment]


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


@pytest.mark.parametrize("policy", ["preserve", "fallback"])
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Lütfen 3. taksiti ödeyin.", "Lütfen üçüncü taksiti ödeyin."),
        ("1. sınıf ve 21. yüzyıl.", "birinci sınıf ve yirmi birinci yüzyıl."),
        ("Bakiye 2.500 TL. Sonra öde.", "Bakiye iki bin beş yüz Türk lirası. Sonra öde."),
    ],
)
async def test_hint_ordinals_reads_ordinals(policy, text, expected):
    normalizer = TurkishTextNormalizer(policy=policy, hint_ordinals=True)

    assert await normalizer(text, "sentence") == expected


@pytest.mark.parametrize(
    "text",
    [
        "Son ödeme 05.03.2026. sonra",  # a date, not an ordinal
        "Toplam 2.500. madde",  # a grouped number
        "Maddeler 1-3. bölümde",  # a range
        "Sıra 2. Peki?",  # an uppercase word follows
    ],
)
def test_hint_ordinals_does_not_hint_non_ordinals(text):
    report = TurkishTextNormalizer(hint_ordinals=True).normalize(text)

    assert report.hints == ()


def test_hint_ordinals_records_hint_spans():
    report = TurkishTextNormalizer(hint_ordinals=True).normalize("Çağrı 3. sırada.")

    assert [report.span_text(h.start_byte, h.end_byte) for h in report.hints] == ["3."]


def test_hint_rejected_by_normalizer_tr_is_dropped_alone():
    # normalizer-tr rejects an ordinal hint on "%3."; the other hint still applies.
    report = TurkishTextNormalizer(hint_ordinals=True).normalize("Faiz %3. dilimde, 1. taksit.")

    assert report.error is None
    assert [report.span_text(h.start_byte, h.end_byte) for h in report.hints] == ["1."]
    assert "birinci taksit" in report.output_text
