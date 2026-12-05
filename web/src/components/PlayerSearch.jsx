import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { get, fmt } from '../api'
import { useDebounced } from '../hooks'

/** Type-ahead player search. Calls onPick(name) if given, else opens the player page. */
export default function PlayerSearch({ placeholder = 'Search a player, e.g. Bumrah', onPick, compact, autoFocus, initial = '', label = 'Search players' }) {
  const [q, setQ] = useState(initial)
  const [results, setResults] = useState([])
  const [active, setActive] = useState(0)
  const [open, setOpen] = useState(false)
  const nav = useNavigate()
  const dq = useDebounced(q)

  useEffect(() => {
    if (dq.trim().length < 2) return setResults([])
    let live = true
    get(`/api/players?q=${encodeURIComponent(dq.trim())}&limit=8`).then((r) => live && (setResults(r), setActive(0))).catch(() => {})
    return () => { live = false }
  }, [dq])

  const pick = (name) => {
    setOpen(false)
    setQ(onPick ? name : '')
    onPick ? onPick(name) : nav(`/player/${encodeURIComponent(name)}`)
  }

  const onKey = (e) => {
    if (!results.length) return
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive((a) => Math.min(a + 1, results.length - 1)) }
    if (e.key === 'ArrowUp') { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)) }
    if (e.key === 'Enter') { e.preventDefault(); pick(results[active].player) }
    if (e.key === 'Escape') setOpen(false)
  }

  const showList = open && q.trim().length >= 2
  return (
    <div className={`search ${compact ? 'compact' : ''}`}>
      <input value={q} placeholder={placeholder} aria-label={label} autoFocus={autoFocus}
        role="combobox" aria-expanded={showList} aria-autocomplete="list"
        onChange={(e) => { setQ(e.target.value); setOpen(true) }} onFocus={() => setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 150)} onKeyDown={onKey} />
      {showList && (
        <ul role="listbox">
          {results.length === 0 && <li><span className="muted">No IPL player matches “{q}”. Try a surname.</span></li>}
          {results.map((r, i) => (
            <li key={r.player} role="option" aria-selected={i === active}>
              <a href="#" className={i === active ? 'on' : ''} onMouseDown={(e) => { e.preventDefault(); pick(r.player) }}>
                <span>{r.player}</span>
                <span className="muted small num">
                  {r.runs > 0 && `${fmt(r.runs)} runs`}{r.runs > 0 && r.wickets > 0 && ', '}{r.wickets > 0 && `${r.wickets} wkts`}
                  {` (last played ${r.last_season})`}
                </span>
              </a>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
