from utils import format_name, is_empty


def test_format_name():
    assert format_name("  ruth ") == "Ruth"


# TODO: להוסיף בדיקות ל-parse_int
def test_is_empty():
    assert is_empty("   ")
