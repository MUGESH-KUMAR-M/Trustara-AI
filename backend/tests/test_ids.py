"""M2-02: id encoding round-trips; wrong prefixes and junk are rejected."""

import time
import uuid

import pytest
from hypothesis import given, strategies as st

from app.core.ids import PREFIXES, InvalidId, decode, encode, uuid7


@given(st.uuids(), st.sampled_from(sorted(PREFIXES)))
def test_round_trip(value, prefix):
    assert decode(prefix, encode(prefix, value)) == value


@given(st.uuids())
def test_wrong_prefix_is_rejected(value):
    with pytest.raises(InvalidId):
        decode("org", encode("prj", value))


@given(st.text(max_size=60))
def test_junk_never_decodes_to_something_else(text):
    try:
        result = decode("org", text)
    except InvalidId:
        return
    assert encode("org", result) == text.lower() or encode("org", result) == text


def test_uuid7_is_version_7_and_time_ordered():
    a = uuid7()
    time.sleep(0.002)
    b = uuid7()
    assert a.version == 7 and a.variant == uuid.RFC_4122
    assert a < b
    assert abs((a.int >> 80) - time.time_ns() // 1_000_000) < 5_000
