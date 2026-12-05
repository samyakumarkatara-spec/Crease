import { Link } from 'react-router-dom'
import { fmt, playerUrl } from '../api'

/**
 * cols: [{ key, label, digits?, link?: 'player' | (row) => url }]
 * Seasons print as plain years and phase names are capitalised.
 */
export default function Table({ rows, cols, empty = 'Nothing to show yet.' }) {
  if (!rows?.length) return <p className="muted">{empty}</p>
  return (
    <div className="scroll">
      <table className="tbl">
        <thead><tr>{cols.map((c) => <th key={c.key} scope="col">{c.label}</th>)}</tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {cols.map((c) => {
                const v = r[c.key]
                const text = c.key === 'season' ? v
                  : typeof v === 'number' ? fmt(v, c.digits ?? 0)
                  : c.key === 'phase' && v ? v[0].toUpperCase() + v.slice(1) : v ?? '–'
                const href = c.link === 'player' ? playerUrl(v) : typeof c.link === 'function' ? c.link(r) : null
                return <td key={c.key}>{href ? <Link to={href}>{text}</Link> : text}</td>
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
