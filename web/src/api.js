const BASE = import.meta.env.VITE_API_BASE || ''

const cache = new Map()

export async function get(path) {
  if (cache.has(path)) return cache.get(path)
  const p = fetch(BASE + path).then(async (r) => {
    if (!r.ok) {
      const body = await r.json().catch(() => ({}))
      throw new Error(body.detail || `Request failed (${r.status})`)
    }
    return r.json()
  })
  cache.set(path, p)
  p.catch(() => cache.delete(path))
  return p
}

export async function post(path, body) {
  const r = await fetch(BASE + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  const data = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(data.detail || `Request failed (${r.status})`)
  return data
}

export const playerUrl = (name) => `/player/${encodeURIComponent(name)}`
export const fmt = (n, d = 0) =>
  n === null || n === undefined ? '–' : Number(n).toLocaleString('en-IN', { maximumFractionDigits: d, minimumFractionDigits: d })
