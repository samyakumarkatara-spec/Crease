export default function SeasonBars({ data, field, color, label }) {
  if (!data?.length) return null
  // Fill seasons the player missed with zero so gaps show on the axis.
  const by = Object.fromEntries(data.map((d) => [d.season, d]))
  const first = data[0].season, last = data[data.length - 1].season
  data = Array.from({ length: last - first + 1 }, (_, i) => by[first + i] || { season: first + i, [field]: 0 })
  const max = Math.max(...data.map((d) => d[field] || 0), 1)
  return (
    <div aria-label={`${label} by season`}>
      <div className="bars">
        {data.map((d) => (
          <div key={d.season} className="bar" data-tip={`${d.season}: ${d[field]} ${label.toLowerCase()}`}
            style={{ height: `${Math.max(2, (100 * (d[field] || 0)) / max)}%`, background: color }} />
        ))}
      </div>
      <div className="bars-x">
        {data.map((d) => <span key={d.season}>{String(d.season).slice(2)}</span>)}
      </div>
    </div>
  )
}
