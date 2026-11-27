from memory.subject import anchor_memory_subject, has_bare_pronoun_subject, participant_label


def test_participant_label() -> None:
    assert participant_label("12345", "阿伟") == "QQ12345（阿伟）"
    assert participant_label("12345", "") == "QQ12345"


def test_self_pronoun_is_anchored() -> None:
    text, status = anchor_memory_subject(
        "我是设计师",
        speaker_qq="20001",
        speaker_name="阿伟",
    )
    assert status == "anchored"
    assert text.startswith("QQ20001（阿伟）")


def test_other_pronoun_without_evidence_is_ambiguous() -> None:
    text, status = anchor_memory_subject("他是设计师", speaker_qq="20001", speaker_name="阿伟")
    assert status == "ambiguous"
    assert text == "他是设计师"
    assert has_bare_pronoun_subject("他是设计师")


def test_quoted_pronoun_is_anchored() -> None:
    text, status = anchor_memory_subject(
        "他是设计师",
        speaker_qq="20001",
        speaker_name="阿伟",
        participants={"30001": "旧名"},
        quoted_qq="30001",
    )
    assert status == "anchored"
    assert "QQ30001" in text


def test_already_anchored_is_idempotent() -> None:
    original = "QQ20001（阿伟）是设计师"
    text, status = anchor_memory_subject(original, speaker_qq="20001", speaker_name="新名片")
    assert status == "anchored"
    assert text == original


def test_name_match_anchors_even_if_card_later_changes() -> None:
    text, status = anchor_memory_subject(
        "阿伟是设计师",
        speaker_qq="999",
        speaker_name="路人",
        participants={"20001": "阿伟"},
    )
    assert status == "anchored"
    assert text.startswith("QQ20001（阿伟）")
