import { useState } from 'react'
import { ArrowUpRight, Compass, LayoutDashboard, LogOut, Menu, Ticket, X } from 'lucide-react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'

const CURRENT_YEAR = new Date().getFullYear()

function SiteLayout() {
  const { user, logout } = useAuth()
  const notify = useToast()
  const navigate = useNavigate()
  const [menuOpen, setMenuOpen] = useState(false)

  async function handleLogout() {
    try {
      await logout()
      notify('You have been signed out.')
    } catch {
      notify('Signed out on this device. The server could not revoke the token.', 'error')
    } finally {
      setMenuOpen(false)
      navigate('/')
    }
  }

  const closeMenu = () => setMenuOpen(false)

  return (
    <div className="site-shell">
      <header className="site-header">
        <div className="site-header__inner">
          <Link className="brand" to="/" onClick={closeMenu} aria-label="Eventify home">
            <span className="brand__mark"><Ticket size={17} strokeWidth={2.6} /></span>
            <span>eventify<span className="brand__dot">.</span></span>
          </Link>
          <button
            type="button"
            className="mobile-menu-button"
            aria-label={menuOpen ? 'Close navigation' : 'Open navigation'}
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((open) => !open)}
          >
            {menuOpen ? <X size={21} /> : <Menu size={21} />}
          </button>

          <nav className={`main-nav ${menuOpen ? 'main-nav--open' : ''}`} aria-label="Main navigation">
            <NavLink to="/events" onClick={closeMenu}>Explore</NavLink>
            {user && <NavLink to="/bookings" onClick={closeMenu}>My bookings</NavLink>}
            {user?.role === 'admin' && (
              <NavLink to="/admin" onClick={closeMenu}><LayoutDashboard size={15} /> Dashboard</NavLink>
            )}
            <div className="main-nav__account">
              {user ? (
                <>
                  <span className="header-user">{user.full_name.split(' ')[0]}</span>
                  <button type="button" className="button button--quiet button--small" onClick={handleLogout}>
                    <LogOut size={15} /> Sign out
                  </button>
                </>
              ) : (
                <>
                  <NavLink to="/login" onClick={closeMenu}>Sign in</NavLink>
                  <Link className="button button--primary button--small" to="/register" onClick={closeMenu}>
                    Get started <ArrowUpRight size={15} />
                  </Link>
                </>
              )}
            </div>
          </nav>
        </div>
      </header>
      <main className="site-main"><Outlet /></main>
      <footer className="site-footer">
        <div className="site-footer__inner">
          <Link className="brand brand--footer" to="/">
            <span className="brand__mark"><Ticket size={16} /></span>
            <span>eventify<span className="brand__dot">.</span></span>
          </Link>
          <p>Discover Events. Book Experiences.</p>
          <Link to="/events" className="footer-link">Find your next thing <Compass size={15} /></Link>
          <span className="footer-copy">© {CURRENT_YEAR} Eventify</span>
        </div>
      </footer>
    </div>
  )
}

export default SiteLayout
