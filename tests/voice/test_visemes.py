"""Formato de boca por fonema da Piper (linha de voz do rosto)."""

from dataclasses import dataclass

import pytest

from jarbas.voice.visemes import (
    CLOSED,
    NARROW,
    OPEN,
    REST,
    ROUND,
    TEETH,
    WIDE,
    VisemeSpan,
    timeline,
    viseme_at,
    viseme_for,
)


@dataclass
class _Align:
    phoneme: str
    num_samples: int


@pytest.mark.parametrize(
    ("phoneme", "expected"),
    [
        ("a", OPEN),
        ("ɐ", OPEN),
        ("e", WIDE),
        ("i", WIDE),
        ("o", ROUND),
        ("u", ROUND),
        ("m", CLOSED),
        ("p", CLOSED),
        ("f", TEETH),
        ("s", NARROW),
        ("ɾ", NARROW),
        (" ", REST),
        ("_", REST),
        ("ˈ", None),
        ("̃", None),
    ],
)
def test_each_phoneme_has_a_mouth_shape(phoneme: str, expected: str | None) -> None:
    assert viseme_for(phoneme) == expected


def test_timeline_follows_the_audio_and_marks_keep_the_previous_shape() -> None:
    # "^" (início), "b", "ˈ" (tônica), "o", "~" (nasal), "m", "$" (fim)
    spans = timeline(
        [
            _Align("^", 100),
            _Align("b", 200),
            _Align("ˈ", 50),
            _Align("o", 300),
            _Align("̃", 50),
            _Align("m", 200),
            _Align("$", 100),
        ]
    )

    assert spans == [
        VisemeSpan(100, REST),
        VisemeSpan(350, CLOSED),
        VisemeSpan(700, ROUND),
        VisemeSpan(900, CLOSED),
        VisemeSpan(1000, REST),
    ]
    assert viseme_at(spans, 0) == REST
    assert viseme_at(spans, 400) == ROUND
    assert viseme_at(spans, 5000) == REST
