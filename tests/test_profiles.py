from __future__ import annotations

import pytest

from radici.transcribe.profiles import list_profiles, load_profile

NEW = ["civil-birth-it-kingdom", "civil-marriage-two-sicilies", "register-index-it", "printed-list"]
EVENT_TYPES = {"birth", "baptism", "marriage", "death", "burial", "census", "migration", "other"}


def test_bundled_profile_count():
    names = list_profiles()
    assert len(names) == 13
    assert set(NEW) <= set(names)


@pytest.mark.parametrize("name", list_profiles())
def test_every_profile_is_well_formed(name):
    profile = load_profile(name)
    assert profile["name"] == name
    assert isinstance(profile["required_fields"], list)
    if name != "generic":
        assert "surname" in profile["required_fields"]
    assert profile["event_type"] in EVENT_TYPES
    text = open(profile["path"], encoding="utf-8").read()
    for heading in ("## Fields to Extract", "## Reading Traps"):
        assert heading in text, f"{name}: missing {heading}"
