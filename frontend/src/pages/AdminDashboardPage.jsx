import { useCallback, useEffect, useState } from 'react'
import { ArrowUpRight, CalendarDays, CircleDollarSign, Clock3, Pencil, Plus, TicketCheck, Trash2, Users } from 'lucide-react'
import EmptyState from '../components/EmptyState'
import ErrorState from '../components/ErrorState'
import LoadingState from '../components/LoadingState'
import { useToast } from '../hooks/useToast'
import api from '../services/api'
import { getErrorMessage } from '../services/errors'
import { formatEventDate, formatPrice } from '../utils/events'

const categories = ['Concert', 'Conference', 'Sports', 'Theatre', 'Workshop', 'Technology', 'Entertainment']

const emptyForm = {
  event_code: '',
  name: '',
  description: '',
  venue: '',
  category: 'Concert',
  date: '',
  time: '',
  ticket_price: '',
  available_seats: '',
  image_url: '',
}

function AdminDashboardPage() {
  const notify = useToast()
  const [events, setEvents] = useState([])
  const [bookings, setBookings] = useState([])
  const [form, setForm] = useState(emptyForm)
  const [editingId, setEditingId] = useState(null)
  const [seatEventId, setSeatEventId] = useState(null)
  const [seatCount, setSeatCount] = useState('10')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const loadDashboard = useCallback(async () => {
    try {
      const [eventResponse, bookingResponse] = await Promise.all([
        api.get('events/', { params: { include_past: 'true' } }),
        api.get('bookings/'),
      ])
      setEvents(eventResponse.data)
      setBookings(bookingResponse.data)
      setError('')
    } catch (requestError) {
      setError(getErrorMessage(requestError, 'Dashboard data could not be loaded.'))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    Promise.all([
      api.get('events/', { params: { include_past: 'true' } }),
      api.get('bookings/'),
    ])
      .then(([eventResponse, bookingResponse]) => {
        if (active) {
          setEvents(eventResponse.data)
          setBookings(bookingResponse.data)
          setError('')
        }
      })
      .catch((requestError) => {
        if (active) setError(getErrorMessage(requestError, 'Dashboard data could not be loaded.'))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  function retryLoadDashboard() {
    setLoading(true)
    setError('')
    loadDashboard()
  }

  function updateForm(event) {
    setForm((current) => ({ ...current, [event.target.name]: event.target.value }))
  }

  function startEditing(event) {
    setEditingId(event.id)
    setForm({
      event_code: event.event_code,
      name: event.name,
      description: event.description,
      venue: event.venue,
      category: event.category,
      date: event.date,
      time: event.time.slice(0, 5),
      ticket_price: event.ticket_price,
      available_seats: event.available_seats,
      image_url: event.image_url || '',
    })
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  function resetForm() {
    setEditingId(null)
    setForm(emptyForm)
  }

  async function saveEvent(event) {
    event.preventDefault()
    setSaving(true)
    try {
      const payload = {
        ...form,
        ticket_price: Number(form.ticket_price).toFixed(2),
        available_seats: Number(form.available_seats),
        time: form.time.length === 5 ? `${form.time}:00` : form.time,
      }
      if (editingId) {
        await api.put(`events/${editingId}/`, payload)
        notify('Event details updated.')
      } else {
        await api.post('events/', payload)
        notify('Your event is live.')
      }
      resetForm()
      await loadDashboard()
    } catch (requestError) {
      notify(getErrorMessage(requestError, 'The event could not be saved.'), 'error')
    } finally {
      setSaving(false)
    }
  }

  async function deleteEvent(eventId) {
    if (!window.confirm('Delete this event? This can’t be undone.')) return
    try {
      await api.delete(`events/${eventId}/`)
      notify('Event deleted.')
      await loadDashboard()
    } catch (requestError) {
      notify(getErrorMessage(requestError, 'The event could not be deleted.'), 'error')
    }
  }

  async function addSeats(eventId) {
    const seats = Number(seatCount)
    if (!Number.isInteger(seats) || seats < 1) {
      notify('Enter a whole number greater than zero.', 'error')
      return
    }
    try {
      await api.post(`events/${eventId}/add-seats/`, { seats })
      notify(`${seats} seats added.`)
      setSeatEventId(null)
      setSeatCount('10')
      await loadDashboard()
    } catch (requestError) {
      notify(getErrorMessage(requestError, 'Seats could not be added.'), 'error')
    }
  }

  const confirmedBookings = bookings.filter((booking) => booking.status === 'confirmed')
  const ticketsSold = confirmedBookings.reduce((sum, booking) => sum + booking.tickets, 0)
  const grossSales = confirmedBookings
    .filter((booking) => booking.payment_status === 'paid')
    .reduce((sum, booking) => sum + Number(booking.total_price), 0)

  return (
    <section className="wrap page-section admin-page">
      <div className="page-intro page-intro--simple">
        <div><span className="eyebrow">THE PEOPLE BEHIND THE PLANS</span><h1>Admin <span>studio.</span></h1><p>Keep the calendar fresh and the good times coming.</p></div>
        <span className="admin-badge"><span /> ADMIN ACCESS</span>
      </div>

      {loading && <LoadingState label="Gathering your event data…" />}
      {error && <ErrorState message={error} onRetry={retryLoadDashboard} />}
      {!loading && !error && (
        <>
          <div className="stats-grid">
            <article className="stat-card"><span className="stat-card__icon stat-card__icon--orange"><CalendarDays size={19} /></span><span className="stat-card__label">Total events</span><strong>{events.length}</strong><small>Across your calendar</small></article>
            <article className="stat-card"><span className="stat-card__icon"><Users size={19} /></span><span className="stat-card__label">Total bookings</span><strong>{bookings.length}</strong><small>Including past plans</small></article>
            <article className="stat-card"><span className="stat-card__icon"><TicketCheck size={19} /></span><span className="stat-card__label">Tickets sold</span><strong>{ticketsSold}</strong><small>Confirmed reservations</small></article>
            <article className="stat-card"><span className="stat-card__icon"><CircleDollarSign size={19} /></span><span className="stat-card__label">Gross sales</span><strong>{formatPrice(grossSales)}</strong><small>Before any fees</small></article>
          </div>

          <section className="admin-section">
            <div className="section-heading section-heading--admin">
              <div><span className="eyebrow">BUILD THE CALENDAR</span><h2>{editingId ? 'Edit event.' : 'Add something good.'}</h2></div>
              {editingId && <button className="button button--outline button--small" type="button" onClick={resetForm}>Cancel edit</button>}
            </div>
            <form className="admin-form" onSubmit={saveEvent}>
              <label className="form-field"><span>Event name</span><input name="name" value={form.name} onChange={updateForm} required maxLength={200} /></label>
              <label className="form-field"><span>Event code</span><input name="event_code" value={form.event_code} onChange={updateForm} required maxLength={32} /></label>
              <label className="form-field"><span>Category</span><select name="category" value={form.category} onChange={updateForm}>{categories.map((category) => <option key={category}>{category}</option>)}</select></label>
              <label className="form-field"><span>Venue</span><input name="venue" value={form.venue} onChange={updateForm} required maxLength={255} /></label>
              <label className="form-field"><span>Date</span><input type="date" name="date" value={form.date} onChange={updateForm} required /></label>
              <label className="form-field"><span>Start time</span><input type="time" name="time" value={form.time} onChange={updateForm} required /></label>
              <label className="form-field"><span>Ticket price</span><input type="number" min="0" step="0.01" name="ticket_price" value={form.ticket_price} onChange={updateForm} required /></label>
              <label className="form-field"><span>Available seats</span><input type="number" min="0" step="1" name="available_seats" value={form.available_seats} onChange={updateForm} required /></label>
              <label className="form-field admin-form__wide"><span>Image URL <small>(optional)</small></span><input type="url" name="image_url" value={form.image_url} onChange={updateForm} /></label>
              <label className="form-field admin-form__wide"><span>Description</span><textarea name="description" rows="3" value={form.description} onChange={updateForm} required /></label>
              <div className="admin-form__actions">
                <button className="button button--primary" type="submit" disabled={saving}>
                  {saving ? <span className="spinner spinner--small" /> : <>{editingId ? 'Save changes' : <><Plus size={16} /> Create event</>}</>}
                </button>
                <span>Event code must be unique. Seat additions are tracked separately.</span>
              </div>
            </form>
          </section>

          <section className="admin-section">
            <div className="section-heading section-heading--admin">
              <div><span className="eyebrow">YOUR LIVE LINEUP</span><h2>Manage events.</h2></div>
              <span className="table-count">{events.length} {events.length === 1 ? 'event' : 'events'}</span>
            </div>
            {events.length === 0 ? (
              <EmptyState title="A blank canvas." description="Create your first event above and it’ll show up here." />
            ) : (
              <div className="table-wrap">
                <table className="data-table">
                  <thead><tr><th>Event</th><th>Date</th><th>Price</th><th>Seats</th><th>Actions</th></tr></thead>
                  <tbody>
                    {events.map((event) => (
                      <tr key={event.id}>
                        <td><span className="table-event-name">{event.name}</span><small>{event.event_code} · {event.category}</small></td>
                        <td>{formatEventDate(event)}</td>
                        <td>{formatPrice(event.ticket_price)}</td>
                        <td><span className="seat-count">{event.available_seats}</span></td>
                        <td>
                          <div className="table-actions">
                            <button type="button" className="icon-button" aria-label={`Edit ${event.name}`} onClick={() => startEditing(event)}><Pencil size={15} /></button>
                            <button type="button" className="icon-button" aria-label={`Add seats to ${event.name}`} onClick={() => setSeatEventId(seatEventId === event.id ? null : event.id)}><Plus size={16} /></button>
                            <button type="button" className="icon-button icon-button--danger" aria-label={`Delete ${event.name}`} onClick={() => deleteEvent(event.id)}><Trash2 size={15} /></button>
                          </div>
                          {seatEventId === event.id && (
                            <div className="add-seats-control">
                              <label><span className="sr-only">Seats to add</span><input type="number" min="1" step="1" value={seatCount} onChange={(inputEvent) => setSeatCount(inputEvent.target.value)} /></label>
                              <button type="button" className="button button--primary button--small" onClick={() => addSeats(event.id)}>Add</button>
                            </div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="admin-section">
            <div className="section-heading section-heading--admin">
              <div><span className="eyebrow">WHO’S COMING</span><h2>Booking overview.</h2></div>
              <span className="table-count">{bookings.length} {bookings.length === 1 ? 'booking' : 'bookings'}</span>
            </div>
            {bookings.length === 0 ? (
              <EmptyState title="No bookings yet." description="As guests find your events, their reservations will appear here." />
            ) : (
              <div className="table-wrap">
                <table className="data-table">
                  <thead><tr><th>Guest & event</th><th>Booked</th><th>Tickets</th><th>Total</th><th>Payment</th><th>Status</th></tr></thead>
                  <tbody>
                    {bookings.map((booking) => (
                      <tr key={booking.id}>
                        <td>
                          <span className="table-event-name">{booking.event.name}</span>
                          <small>{booking.user_full_name} · {booking.user_email}</small>
                          <small>Booking #{booking.id}</small>
                        </td>
                        <td><Clock3 size={13} className="inline-icon" /> {new Date(booking.booked_at).toLocaleDateString()}</td>
                        <td>{booking.tickets}</td>
                        <td>{formatPrice(booking.total_price)}</td>
                        <td>{booking.payment_status === 'paid' ? 'Razorpay · paid' : booking.payment_status === 'pending' ? 'Payment pending' : booking.payment_status === 'refund_pending' ? 'Refund processing' : booking.payment_status === 'refunded' ? 'Refunded' : booking.payment_method === 'offline' ? 'Pay at venue' : 'Payment failed'}</td>
                        <td><span className={`status-pill status-pill--${booking.status}`}>{booking.status}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
          <p className="admin-footnote"><ArrowUpRight size={14} /> Keep your event details up to date. Changes appear immediately in Explore.</p>
        </>
      )}
    </section>
  )
}

export default AdminDashboardPage
