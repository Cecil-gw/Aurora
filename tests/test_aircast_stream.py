import io
import pytest
from core.aircast import Receiver


def test_fragmented_frame():
    class Fragments(io.BytesIO):
        def read(self, size):
            return super().read(min(2, size))
    source = Fragments(b"abcdef")
    assert Receiver.read_exact(source, 6) == b"abcdef"
    with pytest.raises(EOFError):
        Receiver.read_exact(source, 1)
