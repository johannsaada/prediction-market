import json

from scripts.games_history import files, parse

MAIN_CSV = """Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,FTR,HTHG,HTAG,HTR,Referee,HS,AS,HST,AST,HF,AF,HC,AC,HY,AY,HR,AR,B365H,B365D,B365A,PSH,PSD,PSA,PSCH,PSCD,PSCA,P>2.5,P<2.5,PC>2.5,PC<2.5,AHh,PAHH,PAHA,AHCh,PCAHH,PCAHA
E0,16/08/2024,20:00,Man United,Fulham,1,0,H,0,0,D,R Jones,14,10,5,2,12,10,7,8,2,3,0,0,1.6,4.2,5.25,1.62,4.3,5.4,1.65,4.2,5.2,1.8,2.1,1.85,2.05,-1,2.05,1.86,-1,2.1,1.82
,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,
"""

OLD_CSV = """Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR,BbAvH,BbAvD,BbAvA,BbAv>2.5,BbAv<2.5,BbAHh,BbAvAHH,BbAvAHA
E0,13/08/05,Aston Villa,Bolton,2,2,D,2.3,3.2,3.0,1.9,1.9,-0.25,1.95,1.9
"""

OTHER_CSV = """Country,League,Season,Date,Time,Home,Away,HG,AG,Res,PSCH,PSCD,PSCA,MaxCH,MaxCD,MaxCA,AvgCH,AvgCD,AvgCA
Brazil,Serie A,2024,13/04/2024,19:00,Internacional,Bahia,2,1,H,1.9,3.5,4.3,1.95,3.6,4.5,1.85,3.4,4.1
"""


def test_main_file():
    games, odds = parse(MAIN_CSV, "E0", "2024-25")
    assert len(games) == 1  # the empty line is skipped
    g = games[0]
    assert g[0] == "E0:2024-08-16:Man United:Fulham"
    assert g[4:13] == ("2024-25", "2024-08-16", "20:00", "Man United", "Fulham", 1, 0, 0, 0)
    assert g[13] == "R Jones" and json.loads(g[14])["HST"] == 5
    got = {(b, m, t): (ln, o1, ox, o2) for _, b, m, t, ln, o1, ox, o2 in odds}
    assert got[("pinnacle", "1x2", "close")] == (None, 1.65, 4.2, 5.2)
    assert got[("pinnacle", "ou", "pre")] == (2.5, 1.8, None, 2.1)
    assert got[("pinnacle", "ah", "close")] == (-1.0, 2.1, None, 1.82)
    assert ("avg", "1x2", "pre") not in got


def test_old_names_and_two_digit_year():
    games, odds = parse(OLD_CSV, "E0", "2005-06")
    assert games[0][5] == "2005-08-13" and games[0][9:11] == (2, 2)
    got = {(b, m, t): (ln, o1, o2) for _, b, m, t, ln, o1, _, o2 in odds}
    assert got[("avg", "1x2", "pre")] == (None, 2.3, 3.0)
    assert got[("avg", "ah", "pre")] == (-0.25, 1.95, 1.9)


def test_other_league_takes_season_column():
    games, odds = parse(OTHER_CSV, "BRA")
    assert games[0][3:6] == ("Brésil D1", "2024", "2024-04-13") and games[0][9:11] == (2, 1)
    assert {(b, t) for _, b, m, t, *_ in odds} == {("pinnacle", "close"), ("max", "close"), ("avg", "close")}


def test_files():
    f = files()
    assert ("mmz4281/0506/E0.csv", "E0", "2005-06") in f and ("mmz4281/2526/E0.csv", "E0", "2025-26") in f
    assert ("mmz4281/2627/E0.csv", "E0", "2026-27") in f  # tests run from Dec 2026
    assert ("new/BRA.csv", "BRA", None) in f
