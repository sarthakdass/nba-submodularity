"""
NBA superteams and submodularity.

Measures, for every NBA team from 2015-16 through 2025-26, how much each
rotation player is worth relative to the team's best player, two ways:
  (a) scoring: total points scored for the team
  (b) added value: team point margin per 100 possessions with the player on
      the court minus with him off the court (on/off differential), shrunk
      toward zero for players with few minutes.
Then tests submodularity (does a player add less to a better team?), fits a
geometric ratio r to the drop-off between successive players, and charts how
teams with two top-25 scorers finished.

Data: Basketball-Reference.com season pages (see data/README.md and
EXPLANATION.md). Run:  python3 nba_submodularity.py
"""
import json, os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
OUT = os.path.join(HERE, "output")
os.makedirs(OUT, exist_ok=True)

SEASONS = range(2016, 2027)       # 2015-16 ... 2025-26 (labeled by end year)
K_SHRINK = 2500                    # minutes; see EXPLANATION.md
N_ROT = 8                          # rotation size ranked per team
MIN_MP_82 = 500                    # rotation minimum, per 82-game season
N_BOOT = 4000
RNG = np.random.default_rng(7)

BLUE, ORANGE, GRAY, INK, INK2, GRID = "#257de0", "#f47230", "#b5b5b5", "#1f1f1f", "#6b6b6b", "#e6e6e6"
CHAMPS = {2016: "CLE", 2017: "GSW", 2018: "GSW", 2019: "TOR", 2020: "LAL", 2021: "MIL",
          2022: "GSW", 2023: "DEN", 2024: "BOS", 2025: "OKC", 2026: "NYK"}

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": INK2,
                     "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
                     "figure.facecolor": "white", "axes.facecolor": "white"})


def season_label(y):
    return f"{y-1}-{str(y)[2:]}"


# ---------------------------------------------------------------- load
def load():
    T, S, P = [], [], []
    for y in range(2015, 2027):
        sec, L = None, 82
        for line in open(os.path.join(DATA, f"bref_{y}.txt"), encoding="utf-8"):
            line = line.strip()
            if line.startswith("#"):
                L = int(line.split("len=")[1]); continue
            if line in ("T", "S", "P"):
                sec = line; continue
            f = line.split(",")
            if sec == "T":
                T.append(dict(season=y, team=f[0], W=int(f[1]), L=int(f[2]), mov=float(f[3]), len=L))
            elif sec == "S":
                S.append(dict(season=y, rank=int(f[0]), pid=f[1], name=",".join(f[2:-3]),
                              team=f[-3], ppg=float(f[-2]), g=int(f[-1])))
            else:
                P.append(dict(season=y, pid=f[0], team=f[1], g=int(f[2]), mp=int(f[3]),
                              pts=int(f[4]), on=float(f[5]), onoff=float(f[6])))
    return pd.DataFrame(T), pd.DataFrame(S), pd.DataFrame(P)


T, S, P = load()
P = P.merge(T[["season", "team", "W", "L", "len", "mov"]], on=["season", "team"])
P["value"] = P.mp / (P.mp + K_SHRINK) * P.onoff          # shrunk on/off (points per 100 poss)
P["minq"] = 1000 * P.len / 82

# ---------------------------------------------------------------- reliability check (why shrink)
q = P[P.mp >= P.minq]
nxt = q.merge(q.assign(season=q.season - 1), on=["pid", "season"], suffixes=("", "_n"))
yoy = {
    "all_pairs": [int(len(nxt)), float(np.corrcoef(nxt.onoff, nxt.onoff_n)[0, 1])],
    "same_team": None, "changed_team": None,
}
s_ = nxt[nxt.team == nxt.team_n]; d_ = nxt[nxt.team != nxt.team_n]
yoy["same_team"] = [int(len(s_)), float(np.corrcoef(s_.onoff, s_.onoff_n)[0, 1])]
yoy["changed_team"] = [int(len(d_)), float(np.corrcoef(d_.onoff, d_.onoff_n)[0, 1])]
hi = nxt[(nxt.mp >= 2400) & (nxt.mp_n >= 2400)]
yoy["both_seasons_2400plus_min"] = [int(len(hi)), float(np.corrcoef(hi.onoff, hi.onoff_n)[0, 1])]

# ---------------------------------------------------------------- 1) rank curves
R = P[(P.season >= 2016) & (P.mp >= MIN_MP_82 * P.len / 82)]
R = R.sort_values("mp", ascending=False).groupby(["season", "team"]).head(N_ROT)
teams = []
for (s, t), g in R.groupby(["season", "team"]):
    if len(g) < N_ROT:
        continue
    teams.append(dict(season=s, team=t,
                      pts=np.sort(g.pts.values)[::-1].astype(float),
                      val=np.sort(g.value.values)[::-1],
                      raw=np.sort(g.onoff.values)[::-1]))
n_teams = len(teams)
PTS = np.array([d["pts"] for d in teams]); VAL = np.array([d["val"] for d in teams]); RAW = np.array([d["raw"] for d in teams])


def share_curve(M):
    """mean over teams of value_k / value_1 (every team's best value is > 0 here)."""
    return (M / M[:, :1]).mean(0)


assert (VAL[:, 0] > 0).all() and (PTS[:, 0] > 0).all()
idx = RNG.integers(0, n_teams, size=(N_BOOT, n_teams))
sc_pts, sc_val, sc_raw = share_curve(PTS), share_curve(VAL), share_curve(RAW)
bt_pts = np.array([share_curve(PTS[i]) for i in idx]); bt_val = np.array([share_curve(VAL[i]) for i in idx])
ci = lambda b: np.percentile(b, [2.5, 97.5], axis=0)
ci_pts, ci_val = ci(bt_pts), ci(bt_val)
gap = sc_pts - sc_val
ci_gap = ci(bt_pts - bt_val)

# out-of-sample check: rank by this season's value, measure share with NEXT season's value (same team)
nx = P[["season", "pid", "team", "value"]].assign(season=P.season - 1).rename(columns={"value": "value_next"})
oos = []
for (s, t), g in R.groupby(["season", "team"]):
    if len(g) < N_ROT or s == 2026:
        continue
    g = g.sort_values("value", ascending=False).merge(nx, on=["season", "pid", "team"], how="left")
    oos.append(g.value_next.values)
OOS = np.array(oos, dtype=float)
oos_mean = np.nanmean(OOS, 0)
oos_share = oos_mean / oos_mean[0]
oos_n = (~np.isnan(OOS)).sum(0)

# alternative ordering: rank by scoring, read added value at each scoring rank (ratio of means)
alt = []
for (s, t), g in R.groupby(["season", "team"]):
    if len(g) < N_ROT:
        continue
    alt.append(g.sort_values("pts", ascending=False).value.values)
ALT = np.array(alt)
alt_share = ALT.mean(0) / ALT.mean(0)[0]


# ---------------------------------------------------------------- 2) geometric fit r
def fit_r(y, ks):
    """least-squares r for share_k = r^(k-1), k in ks (grid search, robust)."""
    grid = np.linspace(0.01, 0.999, 2000)
    k = np.array(ks)
    sse = [((y[k - 1] - r ** (k - 1)) ** 2).sum() for r in grid]
    return grid[int(np.argmin(sse))]


def r2(y, yhat, ks):
    k = np.array(ks) - 1
    return 1 - ((y[k] - yhat[k]) ** 2).sum() / ((y[k] - y[k].mean()) ** 2).sum()


ks_all = list(range(2, N_ROT + 1))
ks_pos = [2, 3, 4]          # added value stays positive through rank 4 only
kk = np.arange(1, N_ROT + 1)
fits = {}
for name, y, bt in (("scoring", sc_pts, bt_pts), ("added_value", sc_val, bt_val)):
    for lab, ks in (("ranks_2_to_8", ks_all), ("ranks_2_to_4", ks_pos)):
        r = fit_r(y, ks)
        rb = np.array([fit_r(b, ks) for b in bt[:800]])
        lo, hi_ = np.percentile(rb, [2.5, 97.5])
        yhat = r ** (kk - 1)
        # straight-line alternative share = 1 - a(k-1)
        a = np.linalg.lstsq((np.array(ks) - 1)[:, None], 1 - y[np.array(ks) - 1], rcond=None)[0][0]
        lin = 1 - a * (kk - 1)
        fits[f"{name}_{lab}"] = dict(
            r=round(float(r), 3), r_95ci=[round(float(lo), 3), round(float(hi_), 3)],
            ceiling_1_over_1_minus_r=round(float(1 / (1 - r)), 2),
            ceiling_95ci=[round(float(1 / (1 - lo)), 2), round(float(1 / (1 - hi_)), 2)],
            r_squared_geometric=round(float(r2(y, yhat, ks)), 3),
            straight_line_drop_per_rank=round(float(a), 3),
            r_squared_straight_line=round(float(r2(y, lin, ks)), 3),
            successive_ratios_observed=[round(float(y[k] / y[k - 1]), 3) if (y[k - 1] > 0 and y[k] > 0) else None for k in range(1, N_ROT)])

# ---------------------------------------------------------------- 3) submodularity tests
star = S[["season", "pid", "team", "name"]].rename(columns={"team": "steam"})
nstar = S.groupby(["season", "team"]).size().rename("nstar").reset_index()
Q = P[(P.mp >= P.minq) & (P.season >= 2016)].merge(star.assign(is_star=1), on=["season", "pid"], how="left")
Q = Q.merge(nstar, on=["season", "team"], how="left").fillna({"is_star": 0, "nstar": 0})
Q["costars"] = Q.nstar - ((Q.is_star == 1) & (Q.steam == Q.team)).astype(int)

# (a) same star, with vs without another top-25 scorer on his team
A = Q[(Q.is_star == 1) & (Q.steam == Q.team)].copy()
A["with_costar"] = (A.costars >= 1).astype(int)
A["ppg"] = A.pts / A.g
rng_ = A.groupby("pid").with_costar.agg(["min", "max"])
both = rng_[(rng_["min"] == 0) & (rng_["max"] == 1)].index
AB = A[A.pid.isin(both)]
mv = AB.groupby(["pid", "with_costar"]).value.mean().unstack()
mp_ = AB.groupby(["pid", "with_costar"]).ppg.mean().unstack()
pl = mv.index.values
bs = [mv.loc[RNG.choice(pl, len(pl))] for _ in range(N_BOOT)]
ratio_b = np.array([b[1].mean() / b[0].mean() for b in bs])
diff_b = np.array([(b[1] - b[0]).mean() for b in bs])
star_test = dict(
    players_seen_both_ways=int(len(mv)),
    player_seasons=int(len(AB)),
    mean_added_value_alone=round(float(mv[0].mean()), 2),
    mean_added_value_with_costar=round(float(mv[1].mean()), 2),
    difference=round(float((mv[1] - mv[0]).mean()), 2),
    difference_95ci=[round(float(x), 2) for x in np.percentile(diff_b, [2.5, 97.5])],
    ratio_with_over_alone=round(float(mv[1].mean() / mv[0].mean()), 3),
    ratio_95ci=[round(float(x), 3) for x in np.percentile(ratio_b, [2.5, 97.5])],
    ppg_alone=round(float(mp_[0].mean()), 2), ppg_with_costar=round(float(mp_[1].mean()), 2),
)

# (b) team point margin by number of top-25 scorers (team level "V(S)")
TT = T[T.season >= 2016].merge(nstar, on=["season", "team"], how="left").fillna({"nstar": 0})
TT["nst"] = TT.nstar.clip(upper=2).astype(int)      # 3-star teams (5 cases) grouped with 2
mm = TT.groupby("nst").mov.mean()


def team_r(df):
    m = df.groupby("nst").mov.mean()
    return (m[2] - m[1]) / (m[1] - m[0]), m[1] - m[0], m[2] - m[1]


tb = np.array([team_r(TT.iloc[RNG.integers(0, len(TT), len(TT))]) for _ in range(N_BOOT)])
r_team, g1, g2 = team_r(TT)
team_test = dict(
    team_seasons_by_star_count={str(k): int(v) for k, v in TT.groupby("nst").size().items()},
    note="2 = two or more top-25 scorers (5 team-seasons had three)",
    mean_point_margin={str(k): round(float(v), 2) for k, v in mm.items()},
    gain_first_star=round(float(g1), 2), gain_first_star_95ci=[round(float(x), 2) for x in np.percentile(tb[:, 1], [2.5, 97.5])],
    gain_second_star=round(float(g2), 2), gain_second_star_95ci=[round(float(x), 2) for x in np.percentile(tb[:, 2], [2.5, 97.5])],
)
team_est = dict(
    r_second_over_first=round(float(r_team), 3), r_95ci=[round(float(x), 3) for x in np.percentile(tb[:, 0], [2.5, 97.5])],
    implied_ceiling_if_geometric=round(float(1 / (1 - r_team)), 2),
    implied_ceiling_95ci=[round(float(1 / (1 - x)), 2) for x in np.percentile(tb[:, 0], [2.5, 97.5])],
)

# (c) same player on better vs worse surroundings: teammates' previous-season value (fixed effects)
prev = (P.groupby(["season", "pid"]).apply(lambda d: np.average(d.value, weights=d.mp), include_groups=False)
        .rename("vprev").reset_index())
prev["season"] += 1
P2 = P.merge(prev, on=["season", "pid"], how="left")
P2["vprev0"] = P2.vprev.fillna(0.0)
tm = []
for _, d in P2.groupby(["season", "team"]):
    tot, mpt = (d.vprev0 * d.mp).sum(), d.mp.sum()
    tm.append(pd.Series((tot - d.vprev0 * d.mp) / (mpt - d.mp), index=d.index))
P2["teammates_prev"] = pd.concat(tm)
FB = P2[(P2.mp >= P2.minq) & (P2.season >= 2016)]
FB = FB[FB.groupby("pid").pid.transform("size") >= 2]


def fe_slope(df):
    y = df.value - df.groupby("pid").value.transform("mean")
    x = df.teammates_prev - df.groupby("pid").teammates_prev.transform("mean")
    return (x * y).sum() / (x * x).sum()


pids = FB.pid.unique(); grp = {p: g for p, g in FB.groupby("pid")}
fe = fe_slope(FB)
fe_b = []
for _ in range(1000):
    pk = RNG.choice(pids, len(pids))
    dd = pd.concat([grp[p].assign(pid=f"{p}_{i}") for i, p in enumerate(pk)])
    fe_b.append(fe_slope(dd))
sd_q = float(FB.teammates_prev.std())
fe_test = dict(
    player_seasons=int(len(FB)), players=int(FB.pid.nunique()),
    slope=round(float(fe), 3), slope_95ci=[round(float(x), 3) for x in np.percentile(fe_b, [2.5, 97.5])],
    teammate_quality_sd=round(sd_q, 2),
    effect_of_1sd_better_teammates=round(float(fe * sd_q), 2),
    reading="negative slope = adds less on better teams (submodular); positive = adds more (complementary)",
)

# (d) new arrivals: destination team's previous-season margin, controlling for own previous value
pt = P[["season", "pid", "team"]].assign(season=P.season + 1, was=1)
D = Q.merge(pt, on=["season", "pid", "team"], how="left")
D = D[D.was.isna()].merge(prev, on=["season", "pid"]).merge(
    T[["season", "team", "mov"]].assign(season=T.season + 1).rename(columns={"mov": "dest_prev_mov"}), on=["season", "team"])
X = np.column_stack([np.ones(len(D)), D.vprev, D.dest_prev_mov])
co = np.linalg.lstsq(X, D.value, rcond=None)[0]
cb = []
for _ in range(N_BOOT):
    i = RNG.integers(0, len(D), len(D)); cb.append(np.linalg.lstsq(X[i], D.value.values[i], rcond=None)[0][2])
arrivals = dict(player_seasons=int(len(D)), coef_destination_prev_margin=round(float(co[2]), 3),
                coef_95ci=[round(float(x), 3) for x in np.percentile(cb, [2.5, 97.5])],
                coef_own_prev_value=round(float(co[1]), 3))

# ---------------------------------------------------------------- 4) two-star teams
TS = T[T.season >= 2016].merge(nstar, on=["season", "team"], how="left").fillna({"nstar": 0})
TS["winpct"] = TS.W / (TS.W + TS.L)
TS["w82"] = TS.winpct * 82
BUCKETS = ["Losing record", "41-44 wins", "45-49 wins", "50-56 wins", "57+ wins"]


def bucket(r):
    if r.winpct < 0.5:
        return BUCKETS[0]
    w = int(np.floor(r.w82 + 0.5))
    return BUCKETS[1] if w <= 44 else BUCKETS[2] if w <= 49 else BUCKETS[3] if w <= 56 else BUCKETS[4]


TS["bucket"] = TS.apply(bucket, axis=1)
TS["champion"] = TS.apply(lambda r: CHAMPS[r.season] == r.team, axis=1)
two = TS[TS.nstar >= 2]
dist2 = two.bucket.value_counts().reindex(BUCKETS).fillna(0).astype(int)
dist_all = TS.bucket.value_counts().reindex(BUCKETS).fillna(0).astype(int)
names = S.groupby(["season", "team"]).name.apply(lambda x: " + ".join(x)).rename("stars")
two_list = two.merge(names, on=["season", "team"]).sort_values(["season", "team"])
titles_by_stars = TS.assign(nst=TS.nstar.clip(upper=2).astype(int)).groupby("nst").agg(
    team_seasons=("team", "size"), titles=("champion", "sum"))

# ---------------------------------------------------------------- charts
def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)


# Chart 1
fig, ax = plt.subplots(figsize=(10, 6.4))
x = kk
clip = lambda v: np.clip(v, 0, None)
ax.fill_between(x, clip(sc_val), sc_pts, color=GRAY, alpha=0.18, lw=0, label="Gap (percentage points, scoring minus added value)")
for y, c_, cc, lab in ((sc_pts, BLUE, ci_pts, "What he scores (points)"),
                       (sc_val, ORANGE, ci_val, "What he adds to the team's margin (on/off, adjusted)")):
    ax.plot(x, clip(y), color=c_, lw=2.2, zorder=3)
    ax.errorbar(x, clip(y), yerr=[clip(y) - clip(cc[0]), clip(cc[1]) - clip(y)], fmt="none", ecolor=c_, elinewidth=1.2, capsize=3, zorder=3)
    ax.scatter(x, clip(y), s=60, color=c_, edgecolor="white", lw=1.5, zorder=4, label=lab)
for k in range(N_ROT):
    ax.annotate(f"{sc_pts[k]*100:.0f}%", (x[k], sc_pts[k]), textcoords="offset points", xytext=(0, 9), ha="center", fontsize=9, color=INK)
    if sc_val[k] >= 0:
        if k:
            ax.annotate(f"{sc_val[k]*100:.0f}%", (x[k], sc_val[k]), textcoords="offset points",
                        xytext=(-14, 8) if sc_val[k] < 0.1 else (0, -16), ha="center", fontsize=9, color=INK)
    else:
        ax.annotate(f"{sc_val[k]*100:.0f}%\n(below zero)", (x[k], 0), textcoords="offset points", xytext=(0, 10), ha="center", fontsize=8.5, color=INK2)
for k in range(1, N_ROT):
    mid = (sc_pts[k] + max(sc_val[k], 0)) / 2
    ax.text(x[k] + 0.08, mid, f"gap\n{gap[k]*100:.0f}", fontsize=8, color=INK2, va="center")
ax.set_xlim(0.6, N_ROT + 0.6); ax.set_ylim(0, 1.08)
ax.set_xticks(x, ["Best\n(1st)", "2nd", "3rd", "4th", "5th", "6th", "7th", "8th"])
ax.set_yticks(np.linspace(0, 1, 6), [f"{v:.0%}" for v in np.linspace(0, 1, 6)])
ax.set_xlabel("nth best player on his team (ranked separately by each measure)")
ax.set_ylabel("Share of the best player")
ax.set_title("Scoring falls off slowly down a roster; added value falls off much faster",
             loc="left", fontsize=13, color=INK, pad=24)
ax.text(0, 1.015, f"All {n_teams} NBA team-seasons, 2015-16 to 2025-26, top {N_ROT} players by minutes. Mean of each team's ratio; bars = 95% bootstrap interval. Measured.",
        transform=ax.transAxes, fontsize=9, color=INK2)
style(ax); ax.legend(loc="upper right", frameon=False, fontsize=9.5)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "chart1_share_of_best_player.png"), dpi=200); plt.close(fig)

# Chart 2
fig, ax = plt.subplots(figsize=(10, 6.2))
xb = np.arange(len(BUCKETS)); w = 0.38
p2 = dist2 / dist2.sum(); pa = dist_all / dist_all.sum()
ax.bar(xb - w / 2 - 0.01, p2, w, color=BLUE, label=f"Teams with two or more top-25 scorers (n = {dist2.sum()})")
ax.bar(xb + w / 2 + 0.01, pa, w, color=GRAY, label=f"All NBA team-seasons (n = {dist_all.sum()})")
for i in range(len(BUCKETS)):
    ax.text(xb[i] - w / 2 - 0.01, p2.iloc[i] + 0.008, f"{p2.iloc[i]:.0%}", ha="center", fontsize=12, fontweight="bold", color=INK)
    t2 = int(two[two.bucket == BUCKETS[i]].champion.sum())
    ax.text(xb[i] - w / 2 - 0.01, (p2.iloc[i] / 2 + (0.02 if t2 else 0)) if p2.iloc[i] > 0.05 else p2.iloc[i] + 0.04, f"{dist2.iloc[i]} teams", ha="center", fontsize=8.5,
            color="white" if p2.iloc[i] > 0.05 else INK2)
    ax.text(xb[i] + w / 2 + 0.01, pa.iloc[i] + 0.008, f"{pa.iloc[i]:.0%}", ha="center", fontsize=9.5, color=INK2)
    if t2:
        ax.text(xb[i] - w / 2 - 0.01, p2.iloc[i] / 2 - 0.015, f"incl. {t2}\ntitles", ha="center", va="top", fontsize=8, color="white")
ax.set_xticks(xb, ["Losing record\n(under .500)", "41-44 wins\n(.500 to 44)", "45-49 wins", "50-56 wins", "57+ wins"])
ax.set_ylim(0, max(p2.max(), pa.max()) + 0.08)
ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
ax.set_ylabel("Share of team-seasons")
ax.set_title("Where teams with two top-25 scorers finished, 2015-16 to 2025-26", loc="left", fontsize=13, color=INK, pad=24)
ax.text(0, 1.015, "Top 25 = points per game, min. half the season's games. Wins scaled to 82 games for 2019-20 and 2020-21. Measured.",
        transform=ax.transAxes, fontsize=9, color=INK2)
style(ax); ax.legend(loc="upper left", frameon=False, fontsize=9.5)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "chart2_two_star_teams_by_record.png"), dpi=200); plt.close(fig)

# Chart 3: how well a geometric decay fits
fig, axs = plt.subplots(1, 2, figsize=(12, 5.2), sharey=True)
for ax, y, ci_, c_, key, title in ((axs[0], sc_pts, ci_pts, BLUE, "scoring", "What he scores"),
                                   (axs[1], sc_val, ci_val, ORANGE, "added_value", "What he adds (on/off, adjusted)")):
    f8, f4 = fits[f"{key}_ranks_2_to_8"], fits[f"{key}_ranks_2_to_4"]
    ax.axhline(0, color=INK2, lw=0.8)
    ax.errorbar(kk, y, yerr=[y - ci_[0], ci_[1] - y], fmt="o", color=c_, ms=7, capsize=3, label="Measured mean share", zorder=3)
    ax.plot(kk, f8["r"] ** (kk - 1), color=INK, lw=1.5, ls="--",
            label=f"Geometric fit, ranks 1-8: r = {f8['r']:.2f} (R² {f8['r_squared_geometric']:.2f})")
    if key == "added_value":
        ax.plot(kk, f4["r"] ** (kk - 1), color=INK2, lw=1.5, ls=":",
                label=f"Geometric fit, ranks 1-4: r = {f4['r']:.2f}")
        ax.plot(kk, 1 - f8["straight_line_drop_per_rank"] * (kk - 1), color=c_, lw=1, alpha=0.6,
                label=f"Straight line: -{f8['straight_line_drop_per_rank']*100:.0f} points per rank (R² {f8['r_squared_straight_line']:.2f})")
    ax.set_title(title, loc="left", fontsize=12, color=INK)
    ax.set_xticks(kk); ax.set_xlabel("nth best player")
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    style(ax); ax.legend(frameon=False, fontsize=8.5, loc="upper right")
axs[0].set_ylabel("Share of the best player")
fig.suptitle("Does each player keep a fixed fraction r of the one above him?", x=0.01, ha="left", fontsize=13, color=INK)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "chart3_geometric_fit.png"), dpi=200); plt.close(fig)

# Chart 4: submodularity tests
fig, axs = plt.subplots(1, 2, figsize=(12, 5.2))
ax = axs[0]
labs = ["No top-25\nscorer", "One", "Two or more"]
vals = [mm[0], mm[1], mm[2]]
ax.bar(range(3), vals, color=[GRAY, BLUE, BLUE], width=0.6)
ax.axhline(0, color=INK2, lw=0.8)
for i, v in enumerate(vals):
    ax.text(i, v + (0.15 if v >= 0 else -0.35), f"{v:+.1f}", ha="center", fontsize=10, color=INK)
ax.text(0.5, 2.0, f"1st star\nadds +{g1:.1f}", ha="center", fontsize=9.5, color=INK)
ax.text(1.5, 3.4, f"2nd star\nadds +{g2:.1f}", ha="center", fontsize=9.5, color=INK)
ax.set_ylim(-3.8, 4.3)
ax.set_xticks(range(3), labs); ax.set_ylabel("Average team point margin per game")
ax.set_title(f"Team level: 2nd star adds {r_team:.2f} times what the 1st adds", loc="left", fontsize=11.5, color=INK)
ax.text(0, -0.2, f"Team-seasons: {', '.join(str(v) for v in TT.groupby('nst').size().tolist())}. Margins measured; ratio estimated, 95% interval {team_est['r_95ci'][0]:.2f} to {team_est['r_95ci'][1]:.2f}.",
        transform=ax.transAxes, fontsize=8.5, color=INK2)
style(ax)
ax = axs[1]
a0, a1 = mv[0].values, mv[1].values
for u, v_ in zip(a0, a1):
    ax.plot([0, 1], [u, v_], color=GRID, lw=1, zorder=1)
ax.scatter(np.zeros(len(a0)), a0, color=GRAY, s=18, zorder=2)
ax.scatter(np.ones(len(a1)), a1, color=GRAY, s=18, zorder=2)
ax.plot([0, 1], [a0.mean(), a1.mean()], color=ORANGE, lw=2.5, marker="o", ms=9, zorder=3, label="Average")
ax.text(-0.08, a0.mean(), f"{a0.mean():.1f}", ha="right", va="center", fontsize=10, color=INK)
ax.text(1.08, a1.mean(), f"{a1.mean():.1f}", ha="left", va="center", fontsize=10, color=INK)
ax.axhline(0, color=INK2, lw=0.8)
ax.set_xticks([0, 1], ["No other top-25\nscorer on team", "With another\ntop-25 scorer"]); ax.set_xlim(-0.4, 1.4)
ax.set_ylabel("Star's added value (on/off, adjusted, per 100 poss.)")
ax.set_title(f"Same {len(mv)} stars seen both ways: added value {star_test['difference']:+.1f}", loc="left", fontsize=11.5, color=INK)
ax.text(0, -0.2, f"95% interval of the change {star_test['difference_95ci'][0]:+.1f} to {star_test['difference_95ci'][1]:+.1f}. Measured.",
        transform=ax.transAxes, fontsize=8.5, color=INK2)
style(ax)
fig.suptitle("Testing submodularity two ways", x=0.01, ha="left", fontsize=13, color=INK)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "chart4_submodularity_tests.png"), dpi=200); plt.close(fig)

# ---------------------------------------------------------------- results
res = dict(
    data=dict(source="Basketball-Reference.com league pages: _ratings (team W, L, margin), _totals and _per_game (points, games, top-25 scorers), _play-by-play (on-court and on/off +/- per 100 possessions)",
              seasons="2015-16 to 2025-26 for all results; 2014-15 used only as the 'previous season' for lagged measures",
              team_seasons=int(len(TS)), rotation_team_seasons=n_teams,
              players_per_team=N_ROT, rotation_minimum_minutes_per_82_games=MIN_MP_82),
    method=dict(scoring_value="player's total points for that team",
                added_value="on/off net rating (team margin per 100 possessions on minus off) x minutes/(minutes + %d)" % K_SHRINK,
                why_shrink="raw on/off is noisy; year-to-year correlation listed below",
                onoff_year_to_year_correlation={k: dict(pairs=v[0], r=round(v[1], 3)) for k, v in yoy.items()}),
    measured=dict(
        rank_share_curve=dict(
            rank=list(range(1, N_ROT + 1)),
            scoring_share=[round(float(v), 3) for v in sc_pts], scoring_95ci=[[round(float(a), 3), round(float(b), 3)] for a, b in ci_pts.T],
            added_value_share=[round(float(v), 3) for v in sc_val], added_value_95ci=[[round(float(a), 3), round(float(b), 3)] for a, b in ci_val.T],
            raw_onoff_share_unadjusted=[round(float(v), 3) for v in sc_raw],
            gap_scoring_minus_added=[round(float(v), 3) for v in gap], gap_95ci=[[round(float(a), 3), round(float(b), 3)] for a, b in ci_gap.T],
            mean_added_value_points_per_100=[round(float(v), 2) for v in VAL.mean(0)],
            mean_points_scored=[round(float(v), 0) for v in PTS.mean(0)],
        ),
        robustness=dict(
            next_season_share_when_ranked_this_season=[round(float(v), 3) for v in oos_share],
            next_season_n_players=[int(v) for v in oos_n],
            added_value_share_when_ranked_by_scoring=[round(float(v), 3) for v in alt_share],
        ),
        submodularity_same_star_with_vs_without_costar=star_test,
        team_margin_by_number_of_top25_scorers=team_test,
        two_star_teams=dict(
            definition="team-season with 2+ players in that season's top 25 in points per game (min. games = half the schedule), player assigned to the team he played the most games for",
            buckets=BUCKETS, two_star_counts=dist2.tolist(), two_star_share=[round(float(v), 3) for v in p2],
            all_team_counts=dist_all.tolist(), all_team_share=[round(float(v), 3) for v in pa],
            titles_by_number_of_top25_scorers={str(k): dict(team_seasons=int(r.team_seasons), titles=int(r.titles)) for k, r in titles_by_stars.iterrows()},
            two_star_champions=[f"{season_label(r.season)} {r.team}" for _, r in two[two.champion].iterrows()],
            teams=[dict(season=season_label(r.season), team=r.team, W=int(r.W), L=int(r.L), wins_per_82=round(float(r.w82), 1), bucket=r.bucket,
                        stars=r.stars, champion=bool(r.champion)) for _, r in two_list.iterrows()],
        ),
    ),
    estimated=dict(geometric_fits=fits,
                   team_second_star_over_first_star=team_est,
                   submodularity_teammate_quality_fixed_effects=fe_test,
                   submodularity_new_arrivals=arrivals,
                   note="r and the ceiling 1/(1-r) are model estimates fitted to the measured curves (the ceiling is in units of the best player's value); the team ratio and the two regression slopes are also model-based"),
)
json.dump(res, open(os.path.join(OUT, "results.json"), "w"), indent=2)
print(json.dumps(dict(curve=res["measured"]["rank_share_curve"], fits=fits, star=star_test, team=team_test, team_est=team_est, fe=fe_test,
                      arrivals=arrivals, two=dict(counts=dist2.tolist(), all=dist_all.tolist()),
                      titles=res["measured"]["two_star_teams"]["titles_by_number_of_top25_scorers"],
                      robust=res["measured"]["robustness"], yoy=yoy), indent=1))
