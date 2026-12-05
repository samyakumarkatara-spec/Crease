Tables (DuckDB):

matches(match_id, season INT, date DATE, city, venue, team1, team2, toss_winner,
        toss_decision 'bat'|'field', winner, result 'win'|'tie'|'no result',
        eliminator, win_by_runs, win_by_wickets, method, stage, player_of_match)
  stage is 'league', 'Qualifier 1', 'Eliminator', 'Qualifier 2', 'Final', 'Semi Final',
  'Elimination Final' or '3rd Place Play-Off'.

match_players(match_id, season, team, player, player_id)   -- playing XIs

balls  -- one row per delivery, super overs excluded. USE THIS for most questions.
  (match_id, season, innings, batting_team, bowling_team, over INT 1-20, ball_seq,
   phase 'powerplay'(overs 1-6)|'middle'(7-15)|'death'(16-20),
   batter, bowler, non_striker, runs_batter, runs_extras, runs_total,
   wides, noballs, byes, legbyes, is_legal BOOL, faced BOOL, is_four BOOL, is_six BOOL,
   is_wicket BOOL, wicket_kind, player_out, bowler_wicket BOOL, fielder)

batting_innings(match_id, season, innings, batting_team, bowling_team, batter, runs, balls, fours, sixes)
dismissals(match_id, season, innings, batter, wicket_kind, bowler, bowler_wicket)
batting_career(player, innings, runs, balls, outs, average, strike_rate, high_score, fifties, hundreds, fours, sixes)
bowling_career(player, matches, balls, runs_conceded, wickets, economy, average, strike_rate, dot_pct)

Teams use current franchise names: 'Chennai Super Kings', 'Mumbai Indians',
'Royal Challengers Bengaluru', 'Kolkata Knight Riders', 'Delhi Capitals', 'Punjab Kings',
'Rajasthan Royals', 'Sunrisers Hyderabad', 'Gujarat Titans', 'Lucknow Super Giants',
plus defunct 'Deccan Chargers', 'Pune Warriors', 'Gujarat Lions', 'Rising Pune Supergiant',
'Kochi Tuskers Kerala'.
