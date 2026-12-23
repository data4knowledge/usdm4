from collections.abc import Iterator
from contextlib import contextmanager
from unittest.mock import patch

from usdm4.builder.builder import Builder


@contextmanager
def create_fails(
    builder: Builder, klass: type, name: str | None = None, raises: bool = True
) -> Iterator[None]:
    """Inside this context ``builder.create`` fails for ``klass``, or only for
    the ``klass`` object called ``name``. It raises, or returns None as a real
    failure does when ``raises`` is False. Every other object is created."""
    original = builder.create

    def create(cls, params, *args, **kwargs):
        if cls is klass and name in (None, params.get("name")):
            if raises:
                raise RuntimeError("forced")
            return None
        return original(cls, params, *args, **kwargs)

    with patch.object(builder, "create", side_effect=create):
        yield
