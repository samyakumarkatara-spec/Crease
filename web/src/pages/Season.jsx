import { Link, useNavigate, useParams } from 'react-router-dom'
import Table from '../components/Table'
import { playerUrl } from '../api'
import { useApi } from '../hooks'

export default function Season() {
  const { year } = useParams()
  const nav = useNavigate()
  const { data: meta } = useApi('/api/meta')
  const y = year || meta?.last_season
  const { data: s, error } = useApi(y ? `/api/seasons/${y}` : null)
  const f = s?.final

  return (
    <>
      <div className="filters" style={{ justifyContent: 'space-between' }}>
        <h1>IPL {y}</h1>
        <label>Season
          <select value={y || ''} onChange={(e) => nav(`/season/${e.target.value}`)}>
            {meta?.seasons.map((x) => <option key={x} value={x}>{x}</option>)}
          </select>
        </label>
      </div>
      {error && <div className="note error">{error.message}</div>}

      {f && (
        <p className="lede">
          {f.winner} won the final against {f.winner === f.team1 ? f.team2 : f.team1} at {f.venue},
          {f.win_by_runs ? ` by ${f.win_by_runs} runs` : f.win_by_wickets ? ` by ${f.win_by_wickets} wickets` : ''}.
          {f.player_of_match && <> Player of the match: <Link to={playerUrl(f.player_of_match)}>{f.player_of_match}</Link>.</>}
        </p>
      )}

      {s && (
        <>
          <div className="cols">
            <section>
              <h2>Top run scorers</h2>
              <Table rows={s.top_run_scorers} cols={[
                { key: 'player', label: 'Batter', link: 'player' }, { key: 'runs', label: 'Runs' },
                { key: 'strike_rate', label: 'SR', digits: 1 }]} />
            </section>
            <section>
              <h2>Top wicket takers</h2>
              <Table rows={s.top_wicket_takers} cols={[
                { key: 'player', label: 'Bowler', link: 'player' }, { key: 'wickets', label: 'Wkts' },
                { key: 'economy', label: 'Econ', digits: 2 }]} />
            </section>
          </div>
          <h2>League table</h2>
          <p className="muted small">{s.note}</p>
          <Table rows={s.table} cols={[
            { key: 'team', label: 'Team' }, { key: 'played', label: 'P' }, { key: 'won', label: 'W' },
            { key: 'lost', label: 'L' }, { key: 'no_result', label: 'NR' }, { key: 'points', label: 'Pts' }]} />
        </>
      )}
    </>
  )
}
