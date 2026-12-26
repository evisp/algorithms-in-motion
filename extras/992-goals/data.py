"""Download the open data and build data/goals.csv: one row per career goal.

    python data.py        # about 100 MB of downloads, once

The downloads and goals.csv stay on your machine (data/ is in .gitignore): the shot data
belongs to its providers, so this folder ships the recipe, not the data.

Columns: no, date, team, opponent, minute, kind, side, dist, mouth_x, mouth_z
  side, dist        where the shot was taken, in metres: right of the goal's centre,
                    and out from the goal line (empty when no position is known)
  mouth_x, mouth_z  where the ball crossed the line, in metres: right of centre, and height
"""
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment

DATA = Path(__file__).resolve().parent / "data"
GOAL_LIST = ("https://raw.githubusercontent.com/JunayedParves/ronaldo-career-intelligence/"
             "main/data/csv/goal_statistics.csv")
OPTA = "https://github.com/peteowen1/pannadata/releases/download/opta-latest/"

# Goals 986-992, scored after the goal list was last updated (cr7counter.com, 25 Dec 2026)
LATEST = [("2026-11-20", "NAS", "Al-Ahli", 14, "Open play"),
          ("2026-11-24", "NAS", "Al-Sadd", 13, "Penalty"),
          ("2026-12-04", "NAS", "Al-Qadsiah", 61, "Open play"),
          ("2026-12-12", "NAS", "Al-Shabab", 58, "Open play"),
          ("2026-12-16", "NAS", "Al-Fayha", 66, "Open play"),
          ("2026-12-16", "NAS", "Al-Fayha", 82, "Open play"),
          ("2026-12-23", "NAS", "Al-Ahli", 72, "Penalty")]

# Three goals the Opta file lacks: date, minute, side, dist, mouth_x, mouth_z
EXTRA = [("2011-04-16", 81, 0.0, 11.0, 2.93, 0.82),            # StatsBomb open data
         ("2020-06-22", 22, 0.0, 11.0, np.nan, np.nan),        # Understat
         ("2021-04-07", 12, 2.74, 9.75, np.nan, np.nan)]       # Understat

COMPETITION = {"La_Liga": "LAL", "UCL": "UCL", "Copa_del_Rey": "CDR"}   # Opta name -> goal list code


def fetch(url: str) -> Path:
    DATA.mkdir(exist_ok=True)
    path = DATA / url.rsplit("/", 1)[1]
    if not path.exists():
        print("  downloading", path.name)
        urllib.request.urlretrieve(url, path)
    return path


def to_metres(x, y):
    """Opta's 0-100 pitch -> metres, scaled piece by piece so the boxes land where they belong."""
    dist = np.interp(100 - x, [0, 5.8, 11.5, 17, 50], [0, 5.5, 11, 16.5, 52.5])
    off = 50 - y                                    # Opta's y grows to the attacker's left
    side = np.sign(off) * np.interp(abs(off), [0, 4.8, 13.2, 28.9, 50], [0, 3.66, 9.16, 20.16, 34])
    return side, dist


def goal_list() -> pd.DataFrame:
    """All 992 goals: when, for whom, against whom."""
    g = pd.read_csv(fetch(GOAL_LIST))
    g = g.rename(columns={"match_date": "date", "team_id": "team", "minute_num": "min"})
    late = pd.DataFrame(LATEST, columns=["date", "team", "opponent", "min", "situation"])
    late["season_id"], late["competition_id"] = "2026-27", ""
    g = pd.concat([g, late], ignore_index=True)
    g["no"], g["date"] = range(1, len(g) + 1), pd.to_datetime(g.date)
    g["kind"] = np.select([g.situation == "Penalty", g.situation.str.contains("free kick")],
                          ["penalty", "free kick"], "play")
    return g


def shots() -> pd.DataFrame:
    """Every Ronaldo goal in the Opta file, in metres, without penalty shootouts."""
    who = [("player_name", "==", "Cristiano Ronaldo")]
    s = pd.read_parquet(fetch(OPTA + "opta_shot_events.parquet"), filters=who)
    f = pd.read_parquet(fetch(OPTA + "opta_fixtures.parquet"), columns=["match_id", "match_date"])
    s = s[(s.is_goal == True) & (s.is_own_goal != True)]                          # noqa: E712
    s = s.merge(f.drop_duplicates("match_id"), on="match_id", how="left")
    s["date"] = pd.to_datetime(s.match_date.astype(str).str[:10], errors="coerce")
    final_2014 = s.date == "2014-05-24"             # a real penalty, in extra time
    s = s[~((s.minute >= 120) & (s.situation == "Penalty") & ~final_2014)]
    s["side"], s["dist"] = to_metres(s.x, s.y)
    s["mouth_x"] = (50 - s.goalmouth_y) / 4.8 * 3.66
    s["mouth_z"] = s.goalmouth_z / 38 * 2.44
    return s.reset_index(drop=True)


def attach(goals: pd.DataFrame, s: pd.DataFrame) -> pd.DataFrame:
    """Pair each shot with its goal number by date and minute. Shots without a date
    (2010-13) are paired inside their season and competition, whole matches at a time."""
    cols = ["side", "dist", "mouth_x", "mouth_z"]
    goals[cols] = np.nan

    def pair(rows, cand):
        """Best one-to-one match by minute; returns (total minutes apart, pairs)."""
        cost = np.abs(rows.minute.values[:, None] + 1 - cand["min"].values[None, :])
        cost = cost + 5 * np.not_equal.outer(np.array(rows.situation == "Penalty", bool),
                                       np.array(cand.kind == "penalty", bool))
        i, j = linear_sum_assignment(cost)
        return cost[i, j].sum(), list(zip(rows.index[i], cand.index[j]))

    def write(pairs):
        for a, b in pairs:
            goals.loc[b, cols] = s.loc[a, cols].values

    for _, m in s[s.date.notna()].groupby("match_id"):
        near = goals[((goals.date - m.date.iloc[0]).abs() <= pd.Timedelta(days=1)) & goals.dist.isna()]
        cost, pairs = pair(m, near)
        if len(pairs) < len(m) or cost > 6 * len(m):
            print("  check:", m.date.iloc[0].date(), "cost", cost, "for", len(m), "goals")
        write(pairs)

    for (comp, season), block in s[s.date.isna()].groupby(["competition", "season"]):
        pool = goals[(goals.competition_id == COMPETITION[comp])
                     & (goals.season_id == season[:5] + season[-2:])]
        days = [d for _, d in pool.groupby("date")]
        matches = [m for _, m in block.groupby("match_id")]
        cost = np.array([[pair(m, d)[0] if len(m) == len(d) else 999 for d in days] for m in matches])
        for a, b in zip(*linear_sum_assignment(cost)):
            if cost[a, b] > 3 * len(matches[a]):
                print("  check:", comp, season, "cost", cost[a, b])
            write(pair(matches[a], days[b])[1])

    for date, minute, *xy in EXTRA:
        near = goals[((goals.date - pd.Timestamp(date)).abs() <= pd.Timedelta(days=1)) & goals.dist.isna()]
        goals.loc[(near["min"] - minute).abs().idxmin(), cols] = xy
    return goals


def main():
    g = attach(goal_list(), shots())
    g.loc[(g.kind == "penalty") & g.dist.notna(), ["side", "dist"]] = [0.0, 11.0]
    g = g.drop(columns="minute", errors="ignore").rename(columns={"min": "minute"}).assign(date=g.date.dt.date)
    g = g[["no", "date", "team", "opponent", "minute", "kind", "side", "dist", "mouth_x", "mouth_z"]]
    g.round(2).to_csv(DATA / "goals.csv", index=False)
    print(f"  {len(g)} goals, {g.dist.notna().sum()} with a shot position, "
          f"{g.mouth_x.notna().sum()} with the spot where the ball crossed the line")


if __name__ == "__main__":
    main()
