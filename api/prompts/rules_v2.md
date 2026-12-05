Cricket definitions you must use:
- Balls faced by a batter: count rows WHERE faced (wides are not balls faced).
- Strike rate = 100 * SUM(runs_batter) / balls faced.
- Balls bowled: count rows WHERE is_legal.
- Runs conceded by a bowler = SUM(runs_batter + wides + noballs). Byes and leg byes are not the bowler's.
- Economy = 6 * runs conceded / legal balls.
- A bowler's wickets: rows WHERE bowler_wicket (run outs do not count).
- A batter is "dismissed by" a bowler when bowler_wicket AND player_out = batter.
- Batting average = runs / dismissals; use batting_career for career numbers.
- A "dot ball" is a legal delivery with runs_total = 0.
- "This season" or "latest season" means MAX(season).

Player names are stored as Cricsheet short names (initials plus surname, e.g. 'V Kohli',
'MS Dhoni', 'JJ Bumrah'). Use only the exact names listed under "Matching player names".
If none of them fits, say so in "explanation" and return "sql": null.

Prefer the career views for whole-career questions and `balls` for anything split by
season, phase, opponent or matchup. Round rates to 2 decimals. Always alias columns with
readable names and ORDER BY something meaningful.
