import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, NavLink, Route, Routes, Link } from 'react-router-dom'
import './index.css'
import Home from './pages/Home'
import Player from './pages/Player'
import Matchup from './pages/Matchup'
import Leaders from './pages/Leaders'
import Season from './pages/Season'
import Ask from './pages/Ask'

function Layout({ children }) {
  return (
    <>
      <header className="top">
        <div className="wrap">
          <Link to="/" className="brand">Crease</Link>
          <nav className="nav" aria-label="Main">
            <NavLink to="/leaders">Leaders</NavLink>
            <NavLink to="/matchup">Matchups</NavLink>
            <NavLink to="/season">Seasons</NavLink>
            <NavLink to="/ask">Ask</NavLink>
          </nav>
        </div>
      </header>
      <main><div className="wrap">{children}</div></main>
      <footer>
        <div className="wrap">
          Ball-by-ball data from <a href="https://cricsheet.org">Cricsheet</a>, covering every IPL match since 2008.
          Super overs are left out of career numbers. Not affiliated with the IPL or BCCI.
        </div>
      </footer>
    </>
  )
}

function NotFound() {
  return (
    <>
      <h1>Page not found</h1>
      <p className="lede">That address doesn't match anything here. <Link to="/">Search for a player</Link> instead.</p>
    </>
  )
}

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/player/:name" element={<Player />} />
          <Route path="/matchup" element={<Matchup />} />
          <Route path="/leaders" element={<Leaders />} />
          <Route path="/season" element={<Season />} />
          <Route path="/season/:year" element={<Season />} />
          <Route path="/ask" element={<Ask />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  </StrictMode>,
)
