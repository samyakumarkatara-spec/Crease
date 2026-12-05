import { Link } from 'react-router-dom'
import PlayerSearch from '../components/PlayerSearch'
import Table from '../components/Table'
import { fmt } from '../api'
import { useApi } from '../hooks'

export default function Home() {
  const { data: meta } = useApi('/api/meta')
  const latest = meta?.last_season
  const { data: runs } = useApi(latest ? `/api/leaderboard/runs?season=${latest}&limit=5` : null)
  const { data: wkts } = useApi(latest ? `/api/leaderboard/wickets?season=${latest}&limit=5` : null)
  const { data: death } = useApi('/api/leaderboard/strike_rate?phase=death&limit=5')

  return (
    <>
      <section className="hero">
        <div className="wrap">
          <h1>Every ball of the IPL, searchable.</h1>
          <p className="lede">
            {meta ? `${fmt(meta.deliveries)} deliveries from ${fmt(meta.matches)} matches, ${meta.first_season} to ${meta.last_season}. ` : ''}
            Look up how a player scores over by over, who gets them out, and how any batter fares against any bowler.
          </p>
          <PlayerSearch autoFocus />
        </div>
      </section>

      {latest && (
        <div className="cols">
          <section>
            <h2>Most runs in {latest}</h2>
            <Table rows={runs} cols={[
              { key: 'player', label: 'Batter', link: 'player' }, { key: 'runs', label: 'Runs' },
              { key: 'balls', label: 'Balls' }, { key: 'strike_rate', label: 'SR', digits: 1 }]} />
          </section>
          <section>
            <h2>Most wickets in {latest}</h2>
            <Table rows={wkts} cols={[
              { key: 'player', label: 'Bowler', link: 'player' }, { key: 'wickets', label: 'Wkts' },
              { key: 'economy', label: 'Econ', digits: 2 }, { key: 'dot_pct', label: 'Dot %', digits: 1 }]} />
          </section>
        </div>
      )}

      <h2>Fastest scorers at the death</h2>
      <p className="muted">Career strike rate in overs 16–20, minimum 125 balls faced in those overs.</p>
      <Table rows={death} cols={[
        { key: 'player', label: 'Batter', link: 'player' }, { key: 'strike_rate', label: 'SR', digits: 1 },
        { key: 'runs', label: 'Runs' }, { key: 'balls', label: 'Balls' }, { key: 'sixes', label: '6s' }]} />
      <p><Link to="/leaders">See all leaderboards</Link></p>
    </>
  )
}
