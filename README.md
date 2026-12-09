# Do superteams really work? An NBA test of submodularity

## The question

A team's value V is *submodular* if adding a player helps a weaker group at least as much as it helps a stronger one:

V(S + x) - V(S) >= V(T + x) - V(T) whenever S is a subset of T.

In plain terms, each extra good player is worth a bit less than the one before. If that is strong enough, stacking stars runs into a ceiling. If each star is worth a fixed fraction r of the one before, the total can never exceed 1 + r + r^2 + ... = 1 / (1 - r) times the best player.

This project measures two things for every NBA rotation from 2015-16 through 2025-26:

1. **What a player scores**, which is his total points.
2. **What a player actually adds**, which is how much better his team's point margin is with him on the court than with him off it.

Both are expressed as a share of the team's best player on that same measure, so the best player is always 100%.

## Data

- **Source:** Basketball-Reference season pages for 2014-15 through 2025-26. These are the team standings and margins, per-game scoring leaders, player totals, and play-by-play on/off numbers. The 2014-15 season is used only as the "previous season" for 2015-16.
- **Collection:** The pages were read in a browser and saved to `data/bref_YYYY.txt`. Each file was checked against a hash of the browser copy, and all 12 seasons matched. In a later re-check against the live pages, every team record and margin and every top-25 scorer list matched for all 12 seasons, and every player row matched for 2015-16, 2019-20, 2022-23 and 2025-26.
- **Coverage:** 330 team-seasons from 11 seasons (2015-16 to 2025-26).
- **Champions:** CLE 2016, GSW 2017, GSW 2018, TOR 2019, LAL 2020, MIL 2021, GSW 2022, DEN 2023, BOS 2024, OKC 2025, NYK 2026.

## Definitions

- **Rotation:** A team's top 8 players by minutes, each with at least 500 minutes. The 500-minute bar is scaled down for the shortened 2019-20 and 2020-21 seasons. Only a player's minutes for that team count. Every team-season had at least 8 such players.
- **Player-level tests:** The same-star comparison and the two extra checks in Chart 4 use players with at least 1,000 minutes for the team (also scaled down for the short seasons).
- **Added value:** On/off net rating, meaning points per 100 possessions with him on court minus with him off. On/off is noisy for players with few minutes, so it is shrunk toward zero by minutes: `value = minutes / (minutes + 2500) x on/off`. Results using raw on/off are nearly identical.
- **Ranking:** Players are ranked 1 to 8 on each measure separately, then averaged across teams.
- **Top-25 scorer:** One of the 25 highest scorers in points per game among players who appeared in at least half the schedule. A player who was traded counts for the team he played the most games for.
- **Record buckets:** A team is "losing" if its win percentage is below .500. Otherwise its wins are scaled to 82 games and rounded, then placed in 41-44, 45-49, 50-56 or 57+. A team at exactly .500 goes in 41-44.

## Measured vs. estimated

- **Measured** means a direct average or count from the data. The 95% intervals come from bootstrap resampling: team-seasons for the team-level numbers and players for the player-level tests.
- **Estimated** means a number that depends on a model, such as a fitted r, a ceiling 1/(1-r), or a regression slope.

Every number in `output/results.json` is filed under `measured` or `estimated`.

## Results

### Chart 1: Share of the best player, by rank (measured)

| Rank | Scoring share | Added-value share | Gap (percentage points) |
|---|---|---|---|
| 1st | 100% | 100% | 0 |
| 2nd | 78% | 67% | 11 |
| 3rd | 65% | 43% | 21 |
| 4th | 55% | 23% | 32 |
| 5th | 47% | 1% | 46 |
| 6th | 40% | -23% | 64 |
| 7th | 33% | -48% | 81 |
| 8th | 26% | -83% | 109 |

Scoring falls off slowly down the roster. Added value falls off much faster, and the gap widens at every rank. By about the 5th player, the average rotation player adds nothing to the margin, and players below that are net negatives. This is relative to whoever replaces them, which is usually other rotation players.

Part of this pattern is a statistical artifact. Ranking players by a noisy number pushes the top ranks up and the bottom ranks down. To check, I ranked players in one season and measured their added value the next season on the same team. The shares were 100%, 65%, 42%, 27%, 18%, -3%, 7% and -14%. The fall-off is still steep through the 5th player, so it is real, but the deep negative tail is mostly noise.

### Chart 2: Teams with two top-25 scorers (measured)

| Finish | Two-star teams (54) | All teams (330) |
|---|---|---|
| Losing record | 15% (8) | 43% |
| 41-44 wins | 15% (8) | 13% |
| 45-49 wins | 26% (14) | 18% |
| 50-56 wins | 28% (15) | 17% |
| 57+ wins | 17% (9) | 8% |

Teams with two or more top-25 scorers were only 16% of team-seasons, but they won 5 of the 11 titles: CLE 2016, GSW 2017, GSW 2018, LAL 2020 and BOS 2024. All five came from the 57+ bucket. One-star teams won 6 of 163 seasons, and teams with no top-25 scorer won 0 of 113.

**Why the buckets stop at 57+ wins.** The 11 champions in this sample averaged about 57 wins (57.2; 58.5 if the two shortened seasons are scaled to 82 games). That is the level a team has to reach to look like a champion, so it is where the top bucket starts. Having two stars does not make a team an instant contender: only 17% of two-star team-seasons (9 of 54) reached 57+ wins. There is a modest improvement over all teams, of which 8% reached that mark, but no guarantee of a title, since two-star teams won only 5 of the 11.

### Chart 3: Does a fixed ratio r fit? (estimated)

- **Scoring:** A geometric curve fits very well, with r = 0.82 (95% interval 0.82 to 0.83) and R² of 0.98. The implied ceiling is about 5.7 times the best scorer, but this is a ceiling on scoring share, not on winning.
- **Added value:** A geometric curve fits poorly over all 8 ranks (r = 0.53, R² of 0.34). A straight line fits almost perfectly, dropping about 25 points of share per rank with R² of 0.99. Over just the top 4, a geometric curve does fit (r = 0.64, interval 0.62 to 0.66), which implies a ceiling of about 2.8 times the best player.

Added value does not decay toward zero the way a geometric series does. It falls straight through zero and turns negative.

### Chart 4: Two direct tests of submodularity

**Team level (margins measured, ratio estimated).** The average point margin was -2.9 with no top-25 scorer (113 team-seasons), +1.1 with one (163), and +2.8 with two or more (54). The first star adds about +4.0 points per game and the second adds about +1.7, so the second is worth about 0.44 times the first. The 95% interval is wide, from 0.10 to 0.91. The "no star" group includes many rebuilding and tanking teams, which inflates the first star's apparent gain.

**Same star, with vs. without a co-star (measured).** I took 35 stars who were seen both on a team with another top-25 scorer and on one without. Their added value was 2.0 alone and 2.6 with a co-star, a change of +0.6 (interval -0.1 to +1.5). Their scoring barely moved, at 25.4 points per game either way.

**Two more checks (estimated, not charted):**
- Across 2,643 player-seasons with player fixed effects, a player's added value does not fall when his current teammates had higher added value the season before. The slope is +0.10, with an interval of -0.02 to +0.22.
- In 554 player-seasons where a player had just joined a new team, joining a stronger team (by its previous-season margin) did not lower his added value, after controlling for his own previous-season value. The coefficient was -0.01, with an interval of -0.05 to +0.03.

## Conclusions about the evidence

**It supports diminishing value at the team level.** Value drops off much faster than scoring as you go down a roster. A team's second star adds less to its margin than its first (about 0.44 times as much, though that estimate is uncertain).

**It does not support diminishing value for the star himself.** The same star adds just as much or more when paired with another star. Players do not lose value when they join better teams or play with better teammates. Within the precision of on/off data, an individual star's contribution looks roughly additive, not submodular.

**It does not support "stars clash" either.** Stars score the same with a co-star as without one, and their added value does not fall.

**Superteams mostly do not fail in this period, but they hardly guarantee a championship.** Two-star teams finished at .500 or better 85% of the time (46 of 54), but also fail to reach 50 wins 56% of the time. These teams also only won 5 of 11 titles. However, it is also possible that the team-level shortfall for the second star is better explained by things around the stars: thinner benches, salary limits, and the fact that a team's margin can only rise so far once it is already good.

## Files

- `nba_submodularity.py` reads `data/` and writes everything in `output/`. It runs in about 2 minutes and needs numpy, pandas, scipy and matplotlib.
- `output/chart1_share_of_best_player.png`, `chart2_two_star_teams_by_record.png`, `chart3_geometric_fit.png`, `chart4_submodularity_tests.png`
- `output/results.json` contains every number above, split into `measured` and `estimated`.
- `data/bref_YYYY.txt` holds the raw season data. See `data/README.md` for the format.
