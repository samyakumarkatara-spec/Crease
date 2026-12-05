import { useState } from 'react'
import { fmt, post } from '../api'

const EXAMPLES = [
  'How many times has Bumrah dismissed Kohli?',
  'Which bowler has the most death-over wickets?',
  'Who scored the most runs for Sunrisers Hyderabad?',
  'Which season had the most sixes?',
]

export default function Ask() {
  const [q, setQ] = useState('')
  const [res, setRes] = useState(null)
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)

  const run = async (question) => {
    setQ(question); setBusy(true); setErr(null); setRes(null)
    try { setRes(await post('/api/ask', { question })) } catch (e) { setErr(e.message) } finally { setBusy(false) }
  }

  return (
    <>
      <h1>Ask a question</h1>
      <p className="lede">Ask in plain English. Claude writes a database query, the server checks it is read-only, runs it, and shows you the query too, so you can see exactly where the answer came from.</p>

      <form className="ask" style={{ marginTop: 24 }} onSubmit={(e) => { e.preventDefault(); if (q.trim().length >= 5) run(q.trim()) }}>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Who has the best economy in the powerplay since 2020?" aria-label="Your question" maxLength={300} />
        <button className="btn" disabled={busy || q.trim().length < 5}>{busy ? 'Working it out…' : 'Ask'}</button>
      </form>
      <div className="examples">
        {EXAMPLES.map((e) => <button key={e} type="button" onClick={() => run(e)}>{e}</button>)}
      </div>

      {err && <div className="note error">{err}</div>}
      {res?.error && <div className="note error">The query failed twice, so there's no answer. Try rephrasing. Error: {res.error}</div>}
      {res && !res.sql && !res.error && <div className="note">{res.explanation || "That question can't be answered from ball-by-ball data."}</div>}

      {res?.sql && !res.error && (
        <section>
          <h2 style={{ fontSize: 24 }}>{res.question}</h2>
          {res.explanation && <p className="muted">{res.explanation}</p>}
          <div className="scroll">
            <table className="tbl">
              <thead><tr>{res.columns.map((c) => <th key={c}>{c.replace(/_/g, ' ')}</th>)}</tr></thead>
              <tbody>
                {res.rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j}>{typeof v === 'number' ? fmt(v, Number.isInteger(v) ? 0 : 2) : String(v ?? '–')}</td>)}</tr>)}
              </tbody>
            </table>
          </div>
          {res.rows.length === 0 && <p className="muted">The query ran but matched nothing.</p>}
          <details className="sql">
            <summary>Show the SQL ({res.ms} ms{res.attempts > 1 ? ', fixed after one failed try' : ''})</summary>
            <pre>{res.sql}</pre>
          </details>
        </section>
      )}
    </>
  )
}
