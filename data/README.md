# Data files

`bref_YYYY.txt` holds one NBA season ending in year YYYY (for example, 2026 = 2025-26), taken from Basketball-Reference. The 2015 file is used only as the previous season for 2015-16.

Each file starts with a header line, `#S{year} len={games in season}`, followed by three sections:

- **T** (teams): `team,W,L,mov`, where mov is the average point margin per game.
- **S** (scorers): `rank,pid,name,team,ppg,games` for the top 25 in points per game among players who appeared in at least half the schedule. A traded player is listed under the team he played the most games for.
- **P** (players): `pid,team,g,mp,pts,on,onoff` for each team's top 10 players by minutes, counting only games with that team.
  - `on` is the team's net rating per 100 possessions while he played.
  - `onoff` is on minus off, also per 100 possessions.
