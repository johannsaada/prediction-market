from app.connectors.polymarket.parser import normalize_market, parse_list

RAW = {
    "id": "559651",
    "conditionId": "0xabc",
    "question": "Xi Jinping out before 2027?",
    "slug": "xi-jinping-out-before-2027",
    "active": True,
    "closed": False,
    "endDate": "2027-01-01T04:59:00Z",
    "volume": "17271789.23",
    "liquidity": "297928.24",
    "outcomes": '["Yes", "No"]',
    "outcomePrices": '["0.0165", "0.9835"]',
    "clobTokenIds": '["111", "222"]',
    "bestBid": 0.016,
    "bestAsk": 0.017,
}


def test_parse_list_handles_json_strings_lists_and_garbage():
    assert parse_list('["a", "b"]') == ["a", "b"]
    assert parse_list(["a"]) == ["a"]
    assert parse_list("not json") == []
    assert parse_list(None) == []


def test_normalize_market_maps_tokens_and_numbers():
    m = normalize_market(RAW)

    assert m["market_id"] == "559651"
    assert m["volume"] == 17271789.23
    assert m["best_ask"] == 0.017
    assert m["tokens"] == [
        {"outcome": "Yes", "token_id": "111", "price": 0.0165},
        {"outcome": "No", "token_id": "222", "price": 0.9835},
    ]


def test_normalize_market_tolerates_missing_fields():
    m = normalize_market({"id": 1, "outcomes": '["Yes", "No"]'})

    assert m["volume"] is None
    assert m["tokens"][0] == {"outcome": "Yes", "token_id": None, "price": None}
