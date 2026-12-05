import { useSearchParams } from 'react-router-dom'
import Table from '../components/Table'
import { useApi } from '../hooks'

const STATS = {
  runs: { label: 'Most runs', kind: 'bat' },
  strike_rate: { label: 'Best strike rate', kind: 'bat' },
  sixes: { label: 'Most sixes', kind: 'bat' },
  wickets: { label: 'Most wickets', kind: 'bowl' },
  economy: { label: 'Best economy', kind: 'bowl' },
  dot_pct: { label: 'Most dot balls', kind: 'bowl' },
}

const BAT_COLS = [
  { key: 'player', label: 'Batter', link: 'player' }, { key: 'matches', label: 'Mat' }, { key: 'runs', label: 'Runs' },
  { key: 'balls', label: 'Balls' }, { key: 'strike_rate', label: 'SR', digits: 1 }, { key: 'fours', label: '4s' },
  { key: 'sixes', label: '6s' }, { key: 'dot_pct', label: 'Dot %', digits: 1 }]
const BOWL_COLS = [
  { key: 'player', label: 'Bowler', link: 'player' }, { key: 'matches', label: 'Mat' }, { key: 'wickets', label: 'Wkts' },
  { key: 'balls', label: 'Balls' }, { key: 'runs_conceded', label: 'Runs' }, { key: 'economy', label: 'Econ', digits: 2 },
  { key: 'dot_pct', label: 'Dot %', digits: 1 }]

export default function Leaders() {
  const [params, setParams] = useSearchParams()
  const stat = STATS[params.get('stat')] ? params.get('stat') : 'runs'
  const season = params.get('season') || ''
  const phase = params.get('phase') || ''
  const team = params.get('team') || ''
  const { data: meta } = useApi('/api/meta')

  const set = (k, v) => { const n = new URLSearchParams(params); v ? n.set(k, v) : n.delete(k); setParams(n, { replace: true }) }
  const qs = new URLSearchParams({ limit: '25', ...(season && { season }), ...(phase && { phase }), ...(team && { team }) })
  const { data, loading, error } = useApi(`/api/leaderboard/${stat}?${qs}`)
  const rate = ['strike_rate', 'economy', 'dot_pct'].includes(stat)

  return (
    <>
      <h1>Leaderboards</h1>
      <p className="lede">Filter any list by season, phase of the innings, or team.</p>

      <div className="tabs" style={{ marginTop: 24 }}>
        {Object.entries(STATS).map(([k, s]) => (
          <button key={k} aria-pressed={k === stat} onClick={() => set('stat', k)}>{s.label}</button>
        ))}
      </div>

      <div className="filters">
        <label>Season
          <select value={season} onChange={(e) => set('season', e.target.value)}>
            <option value="">All seasons</option>
            {meta?.seasons.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </label>
        <label>Phase
          <select value={phase} onChange={(e) => set('phase', e.target.value)}>
            <option value="">Whole innings</option>
            <option value="powerplay">Powerplay (1–6)</option>
            <option value="middle">Middle (7–15)</option>
            <option value="death">Death (16–20)</option>
          </select>
        </label>
        <label>{STATS[stat].kind === 'bat' ? 'Batting for' : 'Bowling for'}
          <select value={team} onChange={(e) => set('team', e.target.value)}>
            <option value="">Any team</option>
            {meta?.teams.map((t) => <option key={t} value={t}>{t}</option>)}
          </select>
        </label>
      </div>

      {rate && <p className="muted small">Rate stats need a minimum number of balls, which scales down for a single season or phase.</p>}
      {error && <div className="note error">{error.message}</div>}
      {loading && !data ? <p className="muted">Loading…</p> : (
        <Table rows={data} cols={STATS[stat].kind === 'bat' ? BAT_COLS : BOWL_COLS} empty="No players match these filters." />
      )}
    </>
  )
}
