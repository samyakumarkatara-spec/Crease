import { fmt } from '../api'

// Blend from dark turf to bright boundary-blue: brighter means more runs.
const LOW = [33, 74, 60]
const HIGH = [110, 170, 255]
const mix = (t) => `rgb(${LOW.map((l, i) => Math.round(l + (HIGH[i] - l) * t)).join(',')})`

/**
 * One cell per over, coloured by scoring rate. For a batter the rate is
 * strike rate; for a bowler it is economy, so a bright cell is an expensive over.
 */
export default function OverStrip({ data, mode }) {
  const byOver = Object.fromEntries((data || []).map((r) => [r.over, r]))
  const value = (r) => (mode === 'bat' ? r.strike_rate : r.economy)
  const [lo, hi] = mode === 'bat' ? [90, 210] : [6, 11]
  const minBalls = mode === 'bat' ? 15 : 24

  return (
    <div className="strip-wrap">
      <div className="strip" role="list" aria-label={mode === 'bat' ? 'Strike rate by over' : 'Economy by over'}>
        {Array.from({ length: 20 }, (_, i) => i + 1).map((over) => {
          const r = byOver[over]
          if (!r || !r.balls) return <div key={over} className="cell empty" role="listitem" aria-label={`Over ${over}: no balls`}><span>{over}</span></div>
          const v = value(r)
          const t = Math.max(0, Math.min(1, (v - lo) / (hi - lo)))
          const thin = r.balls < minBalls
          const tip = mode === 'bat'
            ? `Over ${over}\n${fmt(r.runs)} runs off ${fmt(r.balls)} balls\nStrike rate ${fmt(v, 1)}`
            : `Over ${over}\n${fmt(r.wickets)} wickets in ${fmt(r.balls)} balls\nEconomy ${fmt(v, 2)}`
          return (
            <div key={over} className="cell" role="listitem" tabIndex={0} data-tip={tip} aria-label={tip.replace(/\n/g, ', ')}
              style={{ background: mix(t), opacity: thin ? 0.45 : 1 }}>
              <span>{over}</span>
            </div>
          )
        })}
      </div>
      <div className="strip-phases"><div>Powerplay, overs 1–6</div><div>Middle, 7–15</div><div>Death, 16–20</div></div>
      <div className="legend">
        <span>{mode === 'bat' ? `Strike rate ${lo}` : `Economy ${lo}`}</span>
        <i style={{ background: `linear-gradient(90deg, ${mix(0)}, ${mix(1)})` }} />
        <span>{hi}+</span>
        <span>Faded overs have under {minBalls} balls, so read them with care.</span>
      </div>
    </div>
  )
}
