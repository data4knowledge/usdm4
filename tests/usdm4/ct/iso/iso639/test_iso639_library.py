import os
import pathlib
import pytest
from usdm4.ct.iso.iso639.library import Library


def root_path():
    base = pathlib.Path(__file__).parent.parent.parent.parent.parent.parent.resolve()
    return os.path.join(base, "src/usdm4")


@pytest.fixture(scope="module")
def library():
    library = Library(root_path())
    library.load()
    return library


def test_init(library):
    """Test that the Library class initializes with the expected attributes."""
    assert library.system == "ISO 639-1"
    assert library.version == "2007"


def test_decode_en(library):
    """Test that the decode method returns 'English' for the code 'en'."""
    result = library.decode("en")
    assert result == ("en", "English")


def test_decode_other(library):
    """Test that the decode method finds the other languages."""
    assert library.decode("fr") == ("fr", "French")
    assert library.decode(" ES ") == ("es", "Spanish; Castilian")


def test_decode_unknown(library):
    """Test that the decode method returns None for an unknown code."""
    assert library.decode("xx") == (None, None)


def test_decode_empty(library):
    """Test that the decode method returns None for an empty string."""
    result = library.decode("")
    assert result == (None, None)


def test_all_languages_loaded(library):
    """Test that every ISO 639-1 language has a two-letter code."""
    assert len(library._by_code) == 183
    assert all(len(code) == 2 for code in library._by_code)


def test_code_english(library):
    """Test that the code method returns 'en' for 'English'."""
    result = library.code("English")
    assert result == ("en", "English")


def test_code_english_lowercase(library):
    """Test that the code method is case-insensitive."""
    result = library.code("english")
    assert result == ("en", "English")


def test_code_unknown(library):
    """Test that the code method returns None for unknown languages."""
    result = library.code("Klingon")
    assert result == (None, None)


@pytest.mark.parametrize("name", ["Spanish", "castilian", "Spanish; Castilian"])
def test_code_any_of_several_names(library, name):
    """Test that each of a language's names finds it."""
    assert library.code(name) == ("es", "Spanish; Castilian")


def test_code_or_decode_with_code(library):
    """Test code_or_decode with a valid code ('en')."""
    result = library.code_or_decode("en")
    assert result == ("en", "English")


def test_code_or_decode_with_decode(library):
    """Test code_or_decode with a valid decode ('English')."""
    result = library.code_or_decode("English")
    assert result == ("en", "English")


def test_code_or_decode_unknown(library):
    """Test code_or_decode with unknown text."""
    result = library.code_or_decode("unknown")
    assert result == (None, None)
