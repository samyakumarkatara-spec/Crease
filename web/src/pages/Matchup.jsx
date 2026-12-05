import { Link, useSearchParams } from 'react-router-dom'
import PlayerSearch from '../components/PlayerSearch'
import Table from '../components/Table'
import { fmt, playerUrl } from '../api'
import { useApi } from '../hooks'

export default function Matchup() {
  const [params, setParams] = useSearchParams()
  const batter = params.get('batter')
  const bowler = params.get('bowler')
  const set = (k, v) => { const n = new URLSearchParams(params); n.set(k, v); setParams(n) }
  const path = batter && bowler ? `/api/matchup?batter=${encodeURIComponent(batter)}&bowler=${encodeURIComponent(bowler)}` : null
  const { data, loading } = useApi(path)
  const t = data?.total

  return (
    <>
      <h1>Batter against bowler</h1>
      <p className="lede">Pick any two players to see every ball one has faced from the other.</p>

      <div className="filters" style={{ gap: 16 }}>
        <div style={{ flex: 1, minWidth: 220 }}>
          <span className="muted small">Batter</span>
          <PlayerSearch compact key={'bat' + batter} initial={batter || ''} label="Batter" placeholder="Search a batter" onPick={(n) => set('batter', n)} />
        </div>
        <span className="vs">v</span>
        <div style={{ flex: 1, minWidth: 220 }}>
          <span className="muted small">Bowler</span>
          <PlayerSearch compact key={'bowl' + bowler} initial={bowler || ''} label="Bowler" placeholder="Search a bowler" onPick={(n) => set('bowler', n)} />
        </div>
      </div>

      {!path && <div className="note">Choose a batter and a bowler. Try <Link to="/matchup?batter=V%20Kohli&bowler=JJ%20Bumrah">Kohli v Bumrah</Link>.</div>}
      {loading && <p className="muted">Loading…</p>}

      {t && (t.balls ? (
        <>
          <h2><Link to={playerUrl(batter)}>{batter}</Link> v <Link to={playerUrl(bowler)}>{bowler}</Link></h2>
          <div className="board">
            <div className="runs"><b>{fmt(t.runs)}</b><span>runs</span></div>
            <div><b>{fmt(t.balls)}</b><span>balls</span></div>
            <div className="wkt"><b>{fmt(t.outs)}</b><span>times out</span></div>
            <div><b>{fmt(t.strike_rate, 1)}</b><span>strike rate</span></div>
            <div><b>{t.outs ? fmt(t.runs / t.outs, 1) : '–'}</b><span>runs per dismissal</span></div>
            <div><b>{fmt(t.dot_pct, 1)}%</b><span>dot balls</span></div>
            <div><b>{t.fours}/{t.sixes}</b><span>4s / 6s</span></div>
          </div>
          {data.how_out.length > 0 && (
            <p className="muted" style={{ marginTop: 14 }}>
              Dismissals: {data.how_out.map((h) => `${h.kind} ${h.n}`).join(', ')}.
            </p>
          )}
          <h2>Season by season</h2>
          <Table rows={data.by_season} cols={[
            { key: 'season', label: 'Season' }, { key: 'runs', label: 'Runs' }, { key: 'balls', label: 'Balls' },
            { key: 'outs', label: 'Outs' }, { key: 'strike_rate', label: 'SR', digits: 1 },
            { key: 'fours', label: '4s' }, { key: 'sixes', label: '6s' }]} />
        </>
      ) : (
        <div className="note">{batter} has never faced {bowler} in the IPL.</div>
      ))}
    </>
  )
}
