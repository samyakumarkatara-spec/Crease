import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import OverStrip from '../components/OverStrip'
import SeasonBars from '../components/SeasonBars'
import Table from '../components/Table'
import PlayerSearch from '../components/PlayerSearch'
import { fmt } from '../api'
import { useApi } from '../hooks'

const matchupLink = (batter, bowler) => `/matchup?batter=${encodeURIComponent(batter)}&bowler=${encodeURIComponent(bowler)}`

export default function Player() {
  const { name } = useParams()
  const { data: p, error, loading } = useApi(`/api/players/${encodeURIComponent(name)}`)
  const [view, setView] = useState(null)

  if (loading) return <p className="muted">Loading {name}…</p>
  if (error) return (
    <>
      <h1>{name}</h1>
      <div className="note error">{error.message}. Names use Cricsheet's style, like “V Kohli” or “JJ Bumrah”. Search below.</div>
      <PlayerSearch />
    </>
  )

  const bat = p.batting, bowl = p.bowling
  // Show whichever discipline the player is known for first.
  const mode = view || (bowl && (!bat || bowl.wickets * 25 > bat.runs) ? 'bowl' : 'bat')

  return (
    <>
      <h1>{p.player}</h1>
      <p className="lede">
        {fmt(p.matches)} IPL matches, {p.first_season === p.last_season ? p.first_season : `${p.first_season} to ${p.last_season}`}.
        {' '}Played for {p.teams.join(', ')}.
      </p>

      {bat && bowl && (
        <div className="tabs" style={{ marginTop: 20 }}>
          <button aria-pressed={mode === 'bat'} onClick={() => setView('bat')}>Batting</button>
          <button aria-pressed={mode === 'bowl'} onClick={() => setView('bowl')}>Bowling</button>
        </div>
      )}

      {mode === 'bat' && bat && <Batting p={p} />}
      {mode === 'bowl' && bowl && <Bowling p={p} />}
    </>
  )
}

function Batting({ p }) {
  const b = p.batting
  return (
    <>
      <div className="board">
        <div className="runs"><b>{fmt(b.runs)}</b><span>runs</span></div>
        <div><b>{fmt(b.innings)}</b><span>innings</span></div>
        <div><b>{fmt(b.average, 1)}</b><span>average</span></div>
        <div><b>{fmt(b.strike_rate, 1)}</b><span>strike rate</span></div>
        <div><b>{b.hundreds}/{b.fifties}</b><span>100s / 50s</span></div>
        <div><b>{fmt(b.high_score)}</b><span>highest score</span></div>
        <div><b>{fmt(b.sixes)}</b><span>sixes</span></div>
      </div>

      <h2>How {p.player} scores through an innings</h2>
      <p className="muted">Career strike rate in each of the 20 overs. Hover or tab through the overs for the numbers.</p>
      <OverStrip data={p.batting_by_over} mode="bat" />

      <Table rows={p.batting_by_phase} cols={[
        { key: 'phase', label: 'Phase' }, { key: 'runs', label: 'Runs' }, { key: 'balls', label: 'Balls' },
        { key: 'strike_rate', label: 'SR', digits: 1 }, { key: 'outs', label: 'Outs' },
        { key: 'dot_pct', label: 'Dot %', digits: 1 }, { key: 'fours', label: '4s' }, { key: 'sixes', label: '6s' }]} />

      <h2>Runs by season</h2>
      <SeasonBars data={p.batting_by_season} field="runs" color="var(--runs)" label="Runs" />

      <div className="cols">
        <section>
          <h2>Bowlers who get him out</h2>
          <p className="muted small">At least three dismissals. Open a row for the full matchup.</p>
          <Table rows={p.nemeses} empty="No bowler has dismissed him three or more times."
            cols={[{ key: 'bowler', label: 'Bowler', link: (r) => matchupLink(p.player, r.bowler) },
              { key: 'outs', label: 'Outs' }, { key: 'runs', label: 'Runs' }, { key: 'balls', label: 'Balls' },
              { key: 'strike_rate', label: 'SR', digits: 1 }]} />
        </section>
        <section>
          <h2>How he gets out</h2>
          <Table rows={p.dismissal_kinds} cols={[{ key: 'kind', label: 'Dismissal' }, { key: 'n', label: 'Times' }]} />
        </section>
      </div>

      <h2>Against each team</h2>
      <Table rows={p.batting_vs_teams} cols={[
        { key: 'team', label: 'Opponent' }, { key: 'innings', label: 'Inns' }, { key: 'runs', label: 'Runs' },
        { key: 'balls', label: 'Balls' }, { key: 'strike_rate', label: 'SR', digits: 1 }, { key: 'sixes', label: '6s' }]} />
    </>
  )
}

function Bowling({ p }) {
  const b = p.bowling
  return (
    <>
      <div className="board">
        <div className="wkt"><b>{fmt(b.wickets)}</b><span>wickets</span></div>
        <div><b>{fmt(b.matches)}</b><span>matches bowled in</span></div>
        <div><b>{fmt(b.economy, 2)}</b><span>economy</span></div>
        <div><b>{fmt(b.average, 1)}</b><span>average</span></div>
        <div><b>{fmt(b.strike_rate, 1)}</b><span>balls per wicket</span></div>
        <div><b>{fmt(b.dot_pct, 1)}%</b><span>dot balls</span></div>
      </div>

      <h2>Where {p.player} bowls, and what it costs</h2>
      <p className="muted">Career economy in each over. Brighter means more runs conceded.</p>
      <OverStrip data={p.bowling_by_over} mode="bowl" />

      <Table rows={p.bowling_by_phase} cols={[
        { key: 'phase', label: 'Phase' }, { key: 'balls', label: 'Balls' }, { key: 'wickets', label: 'Wkts' },
        { key: 'runs_conceded', label: 'Runs' }, { key: 'economy', label: 'Econ', digits: 2 },
        { key: 'dot_pct', label: 'Dot %', digits: 1 }]} />

      <h2>Wickets by season</h2>
      <SeasonBars data={p.bowling_by_season} field="wickets" color="var(--wkt)" label="Wickets" />

      <h2>Batters he dismisses most</h2>
      <Table rows={p.bunnies} empty="He hasn't dismissed any batter three or more times."
        cols={[{ key: 'batter', label: 'Batter', link: (r) => matchupLink(r.batter, p.player) },
          { key: 'wickets', label: 'Wkts' }, { key: 'runs_conceded', label: 'Runs' },
          { key: 'balls', label: 'Balls' }, { key: 'strike_rate', label: 'Batter SR', digits: 1 }]} />

      <p style={{ marginTop: 28 }}><Link to={`/matchup?bowler=${encodeURIComponent(p.player)}`}>Compare him with a specific batter</Link></p>
    </>
  )
}
