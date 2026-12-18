from unplug_test.sanitize import clean_text


def test_removes_terminal_escape_sequences():
    # ESC [ 2 J would clear the screen in many terminals.
    assert "\x1b" not in clean_text("tv\x1b[2Jhacked")


def test_removes_right_to_left_override():
    # U+202E can make text display backwards and hide its real content.
    assert "\u202e" not in clean_text("plug\u202eexe.txt")


def test_newlines_become_spaces_and_length_is_bounded():
    assert clean_text("a\nb\tc") == "a b c"
    long = clean_text("x" * 500, max_length=20)
    assert len(long) == 20 and long.endswith("...")


def test_none_and_non_strings():
    assert clean_text(None) == ""
    assert clean_text(42) == "42"


def test_keeps_normal_unicode():
    assert clean_text("Küche Lampe") == "Küche Lampe"
