import pytest

from unplug_test.models import Answer, Device, PhaseResult, Verdict
from unplug_test.scoring import assess, score

W, R, B, U, S = Answer.WORKS, Answer.REDUCED, Answer.BROKEN, Answer.UNSURE, Answer.SKIPPED


def make(base, off, reachable=True, excluded=False):
    return Device(
        id="x",
        excluded=excluded,
        baseline=PhaseResult(reachable=True, answer=base),
        offline=PhaseResult(reachable=reachable, answer=off),
    )


@pytest.mark.parametrize(
    "base, off, expected",
    [
        (W, W, Verdict.SURVIVES),
        (W, R, Verdict.PARTIAL),
        (W, B, Verdict.FAILS),
        (W, U, Verdict.UNKNOWN),
        (W, S, Verdict.UNKNOWN),
        (W, None, Verdict.UNKNOWN),
        (R, W, Verdict.SURVIVES),  # as good offline as it was online
        (R, R, Verdict.PARTIAL),
        (R, B, Verdict.FAILS),
        # Already broken or unclear in the baseline: never FAILS, always UNKNOWN.
        (B, B, Verdict.UNKNOWN),
        (B, W, Verdict.UNKNOWN),
        (U, B, Verdict.UNKNOWN),
        (None, W, Verdict.UNKNOWN),
        (S, W, Verdict.UNKNOWN),
    ],
)
def test_verdict_rules(base, off, expected):
    assert assess(make(base, off)).verdict is expected


def test_reachable_alone_never_survives():
    # Reachable in both phases, but the user never confirmed the main function.
    device = make(None, None, reachable=True)
    assert assess(device).verdict is Verdict.UNKNOWN
    device = make(W, None, reachable=True)
    assert assess(device).verdict is Verdict.UNKNOWN


def test_reachable_but_broken_is_fails_and_explains_why():
    result = assess(make(W, B, reachable=True))
    assert result.verdict is Verdict.FAILS
    assert "reachable" in result.reason


def test_user_confirmation_wins_over_unreachable_check():
    result = assess(make(W, W, reachable=False))
    assert result.verdict is Verdict.SURVIVES
    assert "could not reach" in result.reason


def test_score_leaves_unknown_and_excluded_out_of_total():
    devices = [
        make(W, W), make(W, W),  # 2 survives
        make(W, R),  # 1 partial
        make(W, B),  # 1 fails
        make(B, B), make(W, U),  # 2 unknown
        make(None, None, excluded=True),  # 1 excluded
    ]
    s = score(devices)
    assert (s.survives, s.partial, s.fails, s.unknown, s.excluded) == (2, 1, 1, 2, 1)
    assert s.tested == 4
    assert s.headline == "2 of 4 tested devices survived this test"


def test_score_with_nothing_tested():
    s = score([make(None, None), make(None, None, excluded=True)])
    assert s.tested == 0
    assert "No devices" in s.headline


def test_singular_headline():
    assert score([make(W, W)]).headline == "1 of 1 tested device survived this test"


def test_headline_never_promises_forever():
    s = score([make(W, W)])
    assert "forever" not in s.headline and "safe" not in s.headline.lower()
