import { useCallback, useEffect, useState } from 'react'
import { ArrowRight, CalendarDays, CircleDollarSign, Clock3, MapPin, TicketCheck } from 'lucide-react'
import { Link } from 'react-router-dom'
import EmptyState from '../components/EmptyState'
import ErrorState from '../components/ErrorState'
import LoadingState from '../components/LoadingState'
import { useToast } from '../hooks/useToast'
import api from '../services/api'
import { getErrorMessage } from '../services/errors'
import { formatEventTime, formatPrice, getEventDateTime } from '../utils/events'

function BookingsPage() {
  const notify = useToast()
  const [bookings, setBookings] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [cancellingId, setCancellingId] = useState(null)

  const loadBookings = useCallback(async () => {
    try {
      const { data } = await api.get('bookings/')
      setBookings(data)
      setError('')
    } catch (requestError) {
      setError(getErrorMessage(requestError, 'Your bookings could not be loaded.'))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    api.get('bookings/')
      .then(({ data }) => {
        if (active) {
          setBookings(data)
          setError('')
        }
      })
      .catch((requestError) => {
        if (active) setError(getErrorMessage(requestError, 'Your bookings could not be loaded.'))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  function retryLoadBookings() {
    setLoading(true)
    setError('')
    loadBookings()
  }

  async function cancelBooking(bookingId) {
    setCancellingId(bookingId)
    try {
      const { data } = await api.post(`bookings/${bookingId}/cancel/`)
      setBookings((current) => current.map((booking) => booking.id === bookingId ? data : booking))
      notify('Booking cancelled. Your seats have been returned.')
    } catch (requestError) {
      notify(getErrorMessage(requestError, 'This booking could not be cancelled.'), 'error')
    } finally {
      setCancellingId(null)
    }
  }

  return (
    <section className="wrap page-section">
      <div className="page-intro page-intro--simple">
        <div><span className="eyebrow">YOUR GOOD TIMES, ALL IN ONE PLACE</span><h1>My <span>bookings.</span></h1><p>Every plan you’ve made with us, ready when you are.</p></div>
        <Link className="button button--outline" to="/events">Find another event <ArrowRight size={15} /></Link>
      </div>

      {loading && <LoadingState label="Gathering your plans…" />}
      {error && <ErrorState message={error} onRetry={retryLoadBookings} />}
      {!loading && !error && bookings.length === 0 && (
        <EmptyState
          title="Nothing on the calendar yet."
          description="Your next great night is out there. Find an event and make it yours."
          action={<Link className="button button--primary" to="/events">Explore events <ArrowRight size={15} /></Link>}
        />
      )}
      {!loading && !error && bookings.length > 0 && (
        <div className="booking-list">
          {bookings.map((booking) => {
            const event = booking.event
            const canCancel = booking.status === 'confirmed' && getEventDateTime(event) > new Date()
            const eventDate = getEventDateTime(event)
            return (
              <article className="booking-row" key={booking.id}>
                <div className="booking-row__date">
                  <strong>{eventDate.toLocaleDateString('en', { day: '2-digit' })}</strong>
                  <span>{eventDate.toLocaleDateString('en', { month: 'short' })}</span>
                </div>
                <div className="booking-row__main">
                  <div className="booking-row__heading">
                    <div><span className="eyebrow">{event.category} · #{event.event_code}</span><h2>{event.name}</h2></div>
                    <span className={`status-pill status-pill--${booking.status}`}>{booking.status}</span>
                  </div>
                  <div className="booking-row__details">
                    <span><MapPin size={14} /> {event.venue}</span>
                    <span><Clock3 size={14} /> {formatEventTime(event)}</span>
                    <span><TicketCheck size={14} /> {booking.tickets} {booking.tickets === 1 ? 'ticket' : 'tickets'}</span>
                    <span><CircleDollarSign size={14} /> {booking.payment_status === 'paid' ? 'Paid online' : booking.payment_status === 'pending' ? 'Payment pending' : booking.payment_status === 'refund_pending' ? 'Refund processing' : booking.payment_status === 'refunded' ? 'Refunded' : booking.payment_method === 'offline' ? 'Pay at venue' : 'Payment failed'}</span>
                    <span><CalendarDays size={14} /> Booked {new Date(booking.booked_at).toLocaleDateString()}</span>
                  </div>
                  <div className="booking-row__bottom">
                    <span className="booking-row__total">Total <strong>{formatPrice(booking.total_price)}</strong></span>
                    <div>
                      <Link className="text-link" to={`/events/${event.id}`}>Event details <ArrowRight size={14} /></Link>
                      {canCancel && (
                        <button
                          type="button"
                          className="button button--danger-quiet button--small"
                          onClick={() => cancelBooking(booking.id)}
                          disabled={cancellingId === booking.id}
                        >
                          {cancellingId === booking.id ? <span className="spinner spinner--small" /> : 'Cancel booking'}
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}

export default BookingsPage
