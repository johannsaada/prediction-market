import sqlite3

from app.analysis.bets import band, load_bets, sport
from app.database.sqlite import SCHEMA

PREDICTIONS = """
CREATE TABLE predictions (
    taken_at TEXT, model TEXT, event_slug TEXT, market_id TEXT, token_id TEXT, token_index INTEGER, label TEXT,
    market_type TEXT, line REAL, start_time TEXT, p_model REAL, p_book REAL, p_own REAL, best_ask REAL,
    best_bid REAL, cost REAL, edge REAL, bet INTEGER, p_v3 REAL, alert TEXT, p_pin REAL, p_v4 REAL,
    absents TEXT, bid_size REAL, ask_size REAL, p_v6 REAL, PRIMARY KEY (taken_at, token_id))
"""
OPENED = "2026-11-28T17:00:00+00:00"  # 19:00 in Israel, night of the 28th


def db(*bets):
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA + PREDICTIONS)
    for i, (strategy, price, status, payout, ask_size, best_ask, slug) in enumerate(bets):
        token = f"t{i}"
        contracts = 10 / price
        paid = None if payout is None else payout * contracts  # payout per contract: 1 won, 0.5 void, 0 lost
        conn.execute(
            "INSERT INTO paper_positions (strategy, group_id, opened_at, market_id, question, token_id, outcome,"
            " contracts, cost, status, payout, pnl) VALUES (?, 'g', ?, ?, 'Lakers vs. Celtics: O/U 220.5 -> Over',"
            " ?, 'YES', ?, 10, ?, ?, ?)",
            (strategy, OPENED, f"m{i}", token, contracts, status, paid, None if paid is None else paid - 10))
        conn.execute(
            "INSERT INTO predictions (taken_at, model, event_slug, market_id, token_id, market_type, start_time,"
            " p_model, p_v4, p_v6, best_ask, best_bid, cost, ask_size) VALUES (?, 'v2', ?, ?, ?, 'totals',"
            " '2026-11-29T00:30:00Z', ?, ?, ?, ?, ?, ?, ?)",
            (OPENED, slug, f"m{i}", token, price, price, price, best_ask, best_ask - 0.01, price, ask_size))
    return conn


def test_statuses_and_fields():
    conn = db(
        ("sports_v8", 0.60, "closed", 1.0, 1000.0, 0.60, "nba-lal-bos-2026-11-28"),  # won
        ("sports_v8", 0.60, "closed", 1.0, 5.0, 0.60, "nba-lal-bos-2026-11-28"),     # $10 not on sale
        ("sports_v4", 0.60, "closed", 0.5, None, 0.60, "nba-lal-bos-2026-11-28"),    # void, refunded 50/50
        ("sports_v9", 0.20, "closed", 0.0, None, 0.50, "epl-ars-che-2026-11-28"),    # ask 30c above the model
        ("sports_v97", 0.05, "open", None, 500.0, 0.05, "epl-ars-che-2026-11-28"),   # still open
        ("sports_all", 0.60, "closed", 1.0, None, 0.60, "nba-lal-bos-2026-11-28"),   # v2: not shown
    )
    bets = load_bets(conn)
    assert [b["status"] for b in bets] == ["gagné", "pas 10 $", "annulé", "carnet vide", "en cours"]
    won = bets[0]
    assert won["version"] == "v8" and won["night"] == "2026-11-28" and won["sport"] == "Basket"
    assert won["league"] == "nba" and won["league_name"] == "NBA" and won["band"] == "60-70 c"
    assert won["match"] == "Lakers vs. Celtics" and won["market"] == "O/U 220.5 -> Over"
    assert round(won["price"], 4) == 0.60 and round(won["pnl"], 2) == round(10 / 0.6 - 10, 2)
    assert won["minutes_before"] == 450 and won["full_10"] == 1
    assert bets[4]["version"] == "v9.7" and bets[4]["sport"] == "Foot" and bets[4]["band"] == "0-10 c"


def test_band_edges_and_sports():
    assert [band(p) for p in (0.0, 0.0999, 0.10, 0.35, 0.50, 0.70, 0.899, 0.90, 0.95, 0.99)] == \
        ["0-10 c", "0-10 c", "10-20 c", "30-40 c", "50-60 c", "70-80 c", "80-90 c", "90-95 c", "95-100 c", "95-100 c"]
    assert [sport(x) for x in ("nba", "cbb", "cwbb", "nfl", "cfb", "nhl", "ucl")] == \
        ["Basket", "Basket", "Basket", "Football US", "Football US", "Hockey", "Foot"]


def test_match_title_from_any_market_of_the_game():
    conn = db(("sports_v4", 0.60, "closed", 1.0, None, 0.60, "nba-mia-cle-2026-11-29"),
              ("sports_v4", 0.60, "closed", 1.0, None, 0.60, "nba-mia-cle-2026-11-29-more-markets"))
    conn.execute("UPDATE paper_positions SET question = 'Spread: Cavaliers (-2.5) -> Heat' WHERE id = 1")
    conn.execute("UPDATE paper_positions SET question = 'Heat Team Total -> Over' WHERE id = 2")
    conn.execute("INSERT INTO markets (market_id, source, question, event_slug, collected_at)"
                 " VALUES ('x', 'polymarket', 'Heat vs. Cavaliers', 'nba-mia-cle-2026-11-29', 'now')")
    bets = load_bets(conn)
    assert [(b["match"], b["market"]) for b in bets] == [
        ("Heat vs. Cavaliers", "Spread: Cavaliers (-2.5) -> Heat"), ("Heat vs. Cavaliers", "Heat Team Total -> Over")]


def test_soccer_titles_are_unwrapped():
    conn = db(("sports_v4", 0.60, "closed", 1.0, None, 0.60, "epl-eve-liv-2026-11-29"))
    conn.execute("UPDATE paper_positions SET question = 'Will Everton FC win on 2026-11-29? -> No'")
    for q in ("Everton FC to score first vs. Liverpool FC?", "Will Everton FC vs. Liverpool FC end in a draw?"):
        conn.execute("INSERT INTO markets (market_id, source, question, event_slug, collected_at)"
                     " VALUES (?, 'polymarket', ?, 'epl-eve-liv-2026-11-29', 'now')", (q, q))
    assert load_bets(conn)[0]["match"] == "Everton FC vs. Liverpool FC"


def test_every_version_needs_the_whole_10():
    # since 2 Dec every version counts only the bets a real $10 order would have got
    conn = db(
        ("sports_v4", 0.60, "closed", 1.0, 5.0, 0.60, "nba-lal-bos-2026-11-28"),      # $10 not on sale
        ("sports_v99", 0.60, "closed", 1.0, 1000.0, 0.60, "nba-lal-bos-2026-11-28"),  # won
        ("sports_v81", 0.59, "closed", 1.0, None, 0.60, "nba-lal-bos-2026-11-28"),    # order filled for $10
        ("sports_v81", 0.59, "closed", 1.0, None, 0.60, "nba-lal-bos-2026-11-28"),    # filled for $6 only
    )
    conn.execute("UPDATE paper_positions SET cost = 6, contracts = 6 / 0.59, pnl = 6 / 0.59 - 6 WHERE id = 4")
    bets = load_bets(conn)
    assert [(b["version"], b["status"]) for b in bets] == \
        [("v4", "pas 10 $"), ("v9.9", "gagné"), ("v8.1", "gagné"), ("v8.1", "pas 10 $")]
    assert round(bets[2]["price"], 4) == 0.59


def test_v8_3_counts_like_v8_1():
    # a resting order 2 c under the ask: it counts only when real trades filled the whole $10
    conn = db(("sports_v83", 0.58, "closed", 1.0, None, 0.60, "nba-lal-bos-2026-11-28"),
              ("sports_v83", 0.58, "closed", 1.0, None, 0.60, "nba-lal-bos-2026-11-28"))
    conn.execute("UPDATE paper_positions SET cost = 4, contracts = 4 / 0.58, pnl = 4 / 0.58 - 4 WHERE id = 2")
    bets = load_bets(conn)
    assert [(b["version"], b["status"]) for b in bets] == [("v8.3", "gagné"), ("v8.3", "pas 10 $")]
    assert round(bets[0]["price"], 4) == 0.58


def test_v8_4_is_a_resting_order():
    conn = db(("sports_v84", 0.57, "closed", 1.0, None, 0.60, "nba-lal-bos-2026-11-28"))
    assert [(b["version"], b["status"], b["full_10"]) for b in load_bets(conn)] == [("v8.4", "gagné", 1)]


def test_v8_3_1_is_a_resting_order():
    conn = db(("sports_v831", 0.58, "closed", 1.0, None, 0.60, "por-ben-spo-2026-12-28"))
    assert [(b["version"], b["status"], b["full_10"]) for b in load_bets(conn)] == [("v8.3.1", "gagné", 1)]


def test_v8_3_2_tennis_and_e_sport():
    conn = db(("sports_v832", 0.58, "closed", 1.0, None, 0.60, "itf-zucker1-khan1-2026-12-27"),
              ("sports_v832", 0.58, "closed", 1.0, None, 0.60, "cs2-eac-invict1-2026-12-27"))
    assert [(b["version"], b["sport"]) for b in load_bets(conn)] == [("v8.3.2", "Tennis"), ("v8.3.2", "E-sport")]


def test_v11_at_the_ask_and_v11_1_resting():
    conn = db(("sports_v11", 0.60, "closed", 1.0, 20, 0.60, "cs2-eac-invict1-2026-12-28"),
              ("sports_v111", 0.59, "closed", 1.0, None, 0.60, "dota2-pandil-trolld-2026-12-28"))
    assert [(b["version"], b["sport"], b["status"]) for b in load_bets(conn)] == \
        [("v11", "E-sport", "gagné"), ("v11.1", "E-sport", "gagné")]


def test_v7_2_and_v9_9_1_are_resting_orders():
    conn = db(("sports_v72", 0.59, "closed", 1.0, None, 0.60, "nba-lal-bos-2026-11-28"),
              ("sports_v991", 0.59, "closed", 0.0, None, 0.60, "nba-lal-bos-2026-11-28"))
    bets = load_bets(conn)
    assert [(b["version"], b["status"], b["full_10"]) for b in bets] == [("v7.2", "gagné", 1), ("v9.9.1", "perdu", 1)]


def test_v10_takes_the_nugget_bets_once():
    # v7 and v8 pick the same Over: v10 keeps one; v4 picks a market no nugget of v4 holds
    conn = db(
        ("sports_v7", 0.75, "closed", 1.0, 1000.0, 0.75, "nfl-buf-kc-2026-12-11"),   # v7 · spreads · 70 c et plus
        ("sports_v8", 0.75, "closed", 1.0, 1000.0, 0.75, "nfl-buf-kc-2026-12-11"),   # same side of the same market
        ("sports_v4", 0.75, "closed", 1.0, 1000.0, 0.75, "nfl-buf-kc-2026-12-11"),   # v4 spreads: no nugget
        ("sports_v7", 0.75, "closed", 1.0, 1000.0, 0.75, "nfl-buf-kc-2026-11-28"),   # before 11 Dec
    )
    conn.execute("UPDATE predictions SET market_type = 'spreads', start_time = '2026-12-12T01:00:00Z'")
    conn.execute("UPDATE paper_positions SET opened_at = '2026-12-11T19:00:00+00:00', market_id = 'm0' WHERE id < 4")
    conn.execute("UPDATE predictions SET taken_at = '2026-12-11T19:00:00+00:00', market_id = 'm0' WHERE token_id != 't3'")
    conn.execute("UPDATE paper_positions SET token_id = 't0' WHERE id < 4")
    conn.execute("DELETE FROM predictions WHERE token_id IN ('t1', 't2')")
    bets = load_bets(conn)
    v10 = [b for b in bets if b["version"] == "v10"]
    assert len(v10) == 1 and len(bets) == 7  # 4 bets of the versions + 1 of v10, v10.1 and v10.2
    assert v10[0]["pepite"] == "v8 · NFL · spreads" and v10[0]["id"] == 100_000_002  # more reliable than v7's
    assert v10[0]["status"] == "gagné" and v10[0]["night"] == "2026-12-11"
    assert all(b["pepite"] is None for b in bets if not b["version"].startswith("v10"))


def test_v10_1_keeps_the_nuggets_of_more_than_100_bets():
    from app.analysis.bets import V10_RULES, nugget
    base = {"sport": "Foot", "league_name": "MLS", "minutes_before": 30}
    big = {**base, "version": "v7", "market_type": "spreads", "price": 0.75}
    small = {**base, "version": "v7", "market_type": "both_teams_to_score", "price": 0.6}
    assert nugget(big, 101) == nugget(big) == "v7 · spreads · 70 c et plus"
    assert nugget(small) == "v7 · both_teams_to_score · moins d'1 h" and nugget(small, 101) is None
    assert sum(n > 100 for *_, n in V10_RULES) == 26


def test_v10_2_keeps_the_nuggets_of_more_than_500_bets():
    from app.analysis.bets import DERIVED, V10_RULES
    assert DERIVED["v10.2"][1] == 501 and sum(n > 500 for *_, n in V10_RULES) == 7


def test_v10_3_leaves_out_the_v9_family_from_14_dec():
    # a v9 bet of the Brésil D1 nugget and a v8 NFL spreads bet: v10 takes both, v10.3 only the v8 one, and only from 14 Dec
    conn = db(
        ("sports_v9", 0.40, "closed", 1.0, 1000.0, 0.40, "bra-fla-pal-2026-12-14"),
        ("sports_v8", 0.75, "closed", 1.0, 1000.0, 0.75, "nfl-buf-kc-2026-12-14"),
        ("sports_v8", 0.75, "closed", 1.0, 1000.0, 0.75, "nfl-buf-kc-2026-12-13"),
    )
    conn.execute("UPDATE predictions SET market_type = 'spreads'")
    for i, night in enumerate(("14", "14", "13")):
        stamp = f"2026-12-{night}T19:00:00+00:00"
        conn.execute("UPDATE paper_positions SET opened_at = ? WHERE token_id = ?", (stamp, f"t{i}"))
        conn.execute("UPDATE predictions SET taken_at = ?, start_time = ? WHERE token_id = ?",
                     (stamp, f"2026-12-{int(night) + 1}T01:00:00Z", f"t{i}"))
    bets = load_bets(conn)
    pick = lambda v: [(b["night"], b["pepite"]) for b in bets if b["version"] == v]  # noqa: E731
    assert pick("v10") == [("2026-12-14", "v9 · Brésil D1"), ("2026-12-14", "v8 · NFL · spreads"),
                           ("2026-12-13", "v8 · NFL · spreads")]
    assert pick("v10.3") == [("2026-12-14", "v8 · NFL · spreads")]


def test_v10_takes_one_side_per_market():
    # v9.6 Liga spreads (8th nugget) on Sevilla -1.5, v7 spreads 70 c et plus (19th) on Elche: v10 keeps Sevilla
    conn = db(
        ("sports_v96", 0.27, "closed", 0.0, 1000.0, 0.27, "lal-elc-sev-2026-12-12"),
        ("sports_v7", 0.76, "closed", 1.0, 1000.0, 0.76, "lal-elc-sev-2026-12-12"),
    )
    conn.execute("UPDATE predictions SET market_type = 'spreads', market_id = 'm0', taken_at = '2026-12-12T15:00:00+00:00',"
                 " start_time = '2026-12-12T20:00:00Z'")
    conn.execute("UPDATE paper_positions SET market_id = 'm0', opened_at = '2026-12-12T15:00:00+00:00'")
    conn.execute("UPDATE paper_positions SET outcome = 'NO' WHERE id = 2")
    v10 = [b for b in load_bets(conn) if b["version"] == "v10"]
    assert [(b["pepite"], b["outcome"]) for b in v10] == [("v9.6 · Espagne D1 (Liga) · spreads", "YES")]
