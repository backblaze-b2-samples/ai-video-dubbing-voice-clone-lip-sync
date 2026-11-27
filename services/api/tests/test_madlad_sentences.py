"""MADLAD is sentence-level: segments are split into sentences before translation."""

from app.repo.translate_madlad import join_sentences, split_sentences


def test_segment_with_sentence_end_and_fragment_is_split():
    seg = "you see it too because it's pretty common. But like a lot of kids, I often stood by"
    assert split_sentences(seg) == [
        "you see it too because it's pretty common.",
        "But like a lot of kids, I often stood by",
    ]


def test_single_fragment_and_cjk_punctuation():
    assert split_sentences("Growing up I saw a lot") == ["Growing up I saw a lot"]
    assert split_sentences("你好\u3002 再见\uff01") == ["你好\u3002", "再见\uff01"]
    assert split_sentences("   ") == ["   "]


def test_join_uses_no_space_for_chinese_and_japanese():
    assert join_sentences(["Hola.", "Adiós"], "es") == "Hola. Adiós"
    assert join_sentences(["你好。", "再见"], "zh") == "你好。再见"
