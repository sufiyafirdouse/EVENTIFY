import { useState } from 'react'
import { ArrowLeft, ArrowRight, Ticket } from 'lucide-react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'
import { getErrorMessage } from '../services/errors'

function LoginPage() {
  const { login } = useAuth()
  const notify = useToast()
  const navigate = useNavigate()
  const location = useLocation()
  const [form, setForm] = useState({ email: location.state?.email || '', password: '' })
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  function updateForm(event) {
    setForm((current) => ({ ...current, [event.target.name]: event.target.value }))
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setSubmitting(true)
    setError('')
    try {
      const user = await login(form.email, form.password)
      notify('Welcome back. Let’s find something worth going out for.')
      navigate(
        location.state?.from || (user.role === 'admin' ? '/admin' : '/events'),
        { replace: true },
      )
    } catch (requestError) {
      setError(getErrorMessage(requestError, 'We couldn’t sign you in. Check your details and try again.'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section className="auth-page wrap">
      <div className="auth-card">
        <Link to="/" className="back-link"><ArrowLeft size={15} /> Back home</Link>
        <span className="auth-mark"><Ticket size={20} /></span>
        <span className="eyebrow">GOOD TO HAVE YOU BACK</span>
        <h1>Come on in.</h1>
        <p className="auth-card__intro">Your next great night is one sign-in away.</p>
        <form className="form-stack" onSubmit={handleSubmit}>
          <label className="form-field">
            <span>Email address</span>
            <input autoComplete="email" name="email" type="email" value={form.email} onChange={updateForm} required />
          </label>
          <label className="form-field">
            <span>Password</span>
            <input autoComplete="current-password" name="password" type="password" value={form.password} onChange={updateForm} required />
          </label>
          {error && <div className="form-error" role="alert">{error}</div>}
          <button type="submit" className="button button--primary button--full button--large" disabled={submitting}>
            {submitting ? <span className="spinner spinner--small" /> : <>Sign in <ArrowRight size={16} /></>}
          </button>
        </form>
        <p className="auth-card__switch">New around here? <Link to="/register">Create an account <ArrowRight size={14} /></Link></p>
      </div>
      <aside className="auth-aside">
        <span className="auth-aside__star">✳</span>
        <span className="eyebrow">DISCOVER EVENTS. BOOK EXPERIENCES.</span>
        <p>Some nights become the stories you tell for years.</p>
        <span className="auth-aside__footer">Find yours with EVENTIFY.</span>
      </aside>
    </section>
  )
}

export default LoginPage
