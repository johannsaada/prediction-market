from scripts.sports_predict import match

EVENT = {"startTime": "2026-12-27T12:30:00Z",
         "teams": [{"name": "RSC Anderlecht", "abbreviation": "rsc"}, {"name": "St. Truidense VV", "abbreviation": "stt"}]}
GAME = {"start": "2026-12-27T12:30Z", "home": {"name": "Anderlecht", "abbr": "AND"}, "away": {"name": "Sint-Truidense", "abbr": "STV"}}


def test_both_names_needed_by_default():
    assert match(EVENT, [GAME]) is None


def test_loose_one_name_and_the_same_kick_off():
    assert match(EVENT, [GAME], loose=True) == (GAME, True)
    swapped = {**GAME, "home": GAME["away"], "away": GAME["home"]}
    assert match(EVENT, [swapped], loose=True) == (swapped, False)


def test_loose_not_with_another_kick_off():
    assert match(EVENT, [{**GAME, "start": "2026-12-27T15:00Z"}], loose=True) is None
