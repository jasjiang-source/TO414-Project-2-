"""Match closing moneylines to NCAA tournament games (2008-2021).

Source: sportsbookreviewsonline.com NCAA basketball odds archives
(odds_raw/ncaa-basketball-YYYY-YY.xlsx, seasons 2007-08 through 2020-21).

Output: tournament_odds.csv, one row per tournament game in
ncaa_mbb_2001-2025_full.csv (first 1511 rows) for 2008-2021, keyed by
row_id = the original CSV row number, which equals the rownames kept in
training_data.rds / testing_data.rds. ml.1 / ml.2 are American moneylines
for team 1 / team 2 (NA when the book had no line).

Run from the project folder:  python3 build_odds.py
"""
import glob
import os
import re

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


# our dataset's name (normalized) -> odds file's name(s) (normalized).
# Spellings in the odds files vary by season, so some teams get a list.
ALIASES = {
    "northdakotastate": ["northdakotastate", "ndakotast"],
    "southdakotastate": ["southdakotastate", "southdakotast"],
    "stephenfaustin": ["stephenfaustin", "stephenaustin"],
    "utarlington": ["utarlington", "texasarlington"],
    "samhoustonstate": ["samhoustonst", "samhouston"],
    "arkansaspinebluff": "arkpinebluff", "bostonuniversity": "bostonu",
    "calpoly": "calpolyslo", "calstatebakersfield": "csbakersfield",
    "calstatefullerton": "csfullerton", "calstatenorthridge": "csnorthridge",
    "chattanooga": "tennesseechat", "collegeofcharleston": "collcharleston",
    "detroitmercy": "detroitu", "easternwashington": "ewashington",
    "etsu": "etennesseest", "fairleighdickinson": "fairdickinson",
    "floridagulfcoast": "flagulfcoast", "georgewashington": "geowashington",
    "greenbay": "wiscgreenbay", "houston": "houstonu", "indiana": "indianau",
    "jacksonvillestate": "jacksonvillest", "littlerock": "arkansaslr",
    "liu": "longisland", "louisiana": "ullafayette", "loyolail": "loyolachicago",
    "loyolamd": "loyolamaryland", "memphis": "memphisu", "miamifl": "miamiflorida",
    "middletennessee": "middletennst", "milwaukee": "wiscmilwaukee",
    "minnesota": "minnesotau", "mississippistate": "mississippist",
    "mississippivalleystate": "missvalleyst", "norfolkstate": "norfolkst",
    "northcarolinaat": "ncarolinaat", "northcarolinacentral": "nccentral",
    "northerncolorado": "nocolorado", "northwesternstate": "northwesternst",
    "olemiss": "mississippi", "penn": "pennsylvania", "pitt": "pittsburgh",
    "saintmarys": "saintmarysca",
    "stjohnsny": "stjohns", "ucf": "centralflorida", "ucirvine": "calirvine",
    "uconn": "connecticut", "ucsb": "calsantabarb", "umass": "massachusetts",
    "umbc": "mdbaltimoreco", "unc": "northcarolina", "uncasheville": "ncasheville",
    "uncgreensboro": "ncgreensboro", "uncwilmington": "ncwilmington",
    "utah": "utahu", "utsa": "texsanantonio", "vcu": "vacommonwealth",
    "washington": "washingtonu",
}


def names(team):
    n = norm(team)
    a = ALIASES.get(n, n)
    return a if isinstance(a, list) else [a]


def to_ml(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None  # 'NL', blank, etc.
    return v if abs(v) >= 100 else None


def load_odds_games():
    games = []
    for f in sorted(glob.glob(os.path.join(HERE, "odds_raw", "ncaa-basketball-*.xlsx"))):
        year = 2000 + int(os.path.basename(f)[-7:-5])  # season 2018-19 -> 2019 tournament
        df = pd.read_excel(f)
        for i in range(0, len(df) - 1, 2):
            a, b = df.iloc[i], df.iloc[i + 1]
            if not (314 <= int(a.Date) <= 410):  # mid-March through early April
                continue
            games.append(dict(year=year, date=int(a.Date),
                              ta=norm(a.Team), tb=norm(b.Team),
                              sa=a.Final, sb=b.Final,
                              mla=to_ml(a.ML), mlb=to_ml(b.ML)))
    return pd.DataFrame(games)


def main():
    odds = load_odds_games()
    raw = pd.read_csv(os.path.join(HERE, "ncaa_mbb_2001-2025_full.csv")).iloc[:1511].copy()
    raw["row_id"] = raw.index + 1
    raw = raw[(raw.year >= 2008) & (raw.year <= 2021)]

    out, unmatched = [], []
    for _, r in raw.iterrows():
        n1, n2 = names(r["name.1"]), names(r["name.2"])
        cand = odds[(odds.year == r.year) &
                    ((odds.ta.isin(n1) & odds.tb.isin(n2)) | (odds.ta.isin(n2) & odds.tb.isin(n1)))]
        oriented = []
        for _, g in cand.iterrows():
            # orient the odds game as team1 vs team2
            s1, s2, m1, m2 = (g.sa, g.sb, g.mla, g.mlb) if g.ta in n1 else (g.sb, g.sa, g.mlb, g.mla)
            oriented.append((s1 - s2, m1, m2, g.date))
        # prefer the exact margin; the archive has a few wrong final scores,
        # so otherwise accept a game with the same winner
        exact = [o for o in oriented if o[0] == r.point_diff]
        same_winner = [o for o in oriented if (o[0] > 0) == (r.point_diff > 0)]
        pick = exact or same_winner
        hit = pick[-1][1:] if pick else None
        if hit is None:
            unmatched.append(f'{r.year} {r["name.1"]} vs {r["name.2"]}')
            hit = (None, None, None)
        out.append({"row_id": r.row_id, "year": r.year, "round": r["round"],
                    "name.1": r["name.1"], "seed.1": r["seed.1"],
                    "name.2": r["name.2"], "seed.2": r["seed.2"],
                    "winner": 1 if r.winner == "team1" else 0,
                    "odds_date": hit[2], "ml.1": hit[0], "ml.2": hit[1]})

    res = pd.DataFrame(out)
    res.to_csv(os.path.join(HERE, "tournament_odds.csv"), index=False)
    both = res["ml.1"].notna() & res["ml.2"].notna()
    print(f"{len(res)} tournament games 2008-2021")
    print(f"  matched to an odds game: {len(res) - len(unmatched)}")
    print(f"  with both moneylines:    {both.sum()}")
    if unmatched:
        print("  unmatched:", *unmatched, sep="\n    ")


if __name__ == "__main__":
    main()
