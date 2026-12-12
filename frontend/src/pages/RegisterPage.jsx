import { useState } from 'react'
import { ArrowLeft, ArrowRight, Ticket } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'
import { getErrorMessage } from '../services/errors'

function RegisterPage() {
  const { register } = useAuth()
  const notify = useToast()
  const navigate = useNavigate()
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    password: '',
    confirm_password: '',
  })
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  function updateForm(event) {
    setForm((current) => ({ ...current, [event.target.name]: event.target.value }))
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    if (form.password !== form.confirm_password) {
      setError('Those passwords don’t match yet.')
      return
    }

    setSubmitting(true)
    try {
      await register(form)
      notify('Your account is ready. Sign in and start exploring.')
      navigate('/login', { replace: true, state: { email: form.email } })
    } catch (requestError) {
      setError(getErrorMessage(requestError, 'We couldn’t create your account. Please try again.'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section className="auth-page wrap">
      <div className="auth-card">
        <Link to="/" className="back-link"><ArrowLeft size={15} /> Back home</Link>
        <span className="auth-mark"><Ticket size={20} /></span>
        <span className="eyebrow">YOUR NEXT CHAPTER STARTS HERE</span>
        <h1>Get in on it.</h1>
        <p className="auth-card__intro">Create an account and find your people, places, and plans.</p>
        <form className="form-stack" onSubmit={handleSubmit}>
          <label className="form-field">
            <span>Full name</span>
            <input autoComplete="name" name="full_name" value={form.full_name} onChange={updateForm} required maxLength={255} />
          </label>
          <label className="form-field">
            <span>Email address</span>
            <input autoComplete="email" name="email" type="email" value={form.email} onChange={updateForm} required />
          </label>
          <div className="form-grid">
            <label className="form-field">
              <span>Password</span>
              <input autoComplete="new-password" name="password" type="password" value={form.password} onChange={updateForm} minLength={8} required />
            </label>
            <label className="form-field">
              <span>Confirm password</span>
              <input autoComplete="new-password" name="confirm_password" type="password" value={form.confirm_password} onChange={updateForm} minLength={8} required />
            </label>
          </div>
          {error && <div className="form-error" role="alert">{error}</div>}
          <button type="submit" className="button button--primary button--full button--large" disabled={submitting}>
            {submitting ? <span className="spinner spinner--small" /> : <>Create account <ArrowRight size={16} /></>}
          </button>
          <p className="form-hint">Your account is created as a customer. Admin access is managed separately.</p>
        </form>
        <p className="auth-card__switch">Already have an account? <Link to="/login">Sign in <ArrowRight size={14} /></Link></p>
      </div>
      <aside className="auth-aside auth-aside--register">
        <span className="auth-aside__star">✳</span>
        <span className="eyebrow">MAKE THE MOST OF YOUR OFF-TIME</span>
        <p>Less scrolling through “what should we do?” More moments you’ll remember.</p>
        <span className="auth-aside__footer">That’s the EVENTIFY way.</span>
      </aside>
    </section>
  )
}

export default RegisterPage
