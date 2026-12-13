import { useCallback, useEffect, useState } from 'react'
import { ArrowLeft, ArrowUpRight, CalendarDays, Clock3, MapPin, Minus, Plus, TicketCheck } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import ErrorState from '../components/ErrorState'
import LoadingState from '../components/LoadingState'
import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'
import api from '../services/api'
import { getErrorMessage } from '../services/errors'
import { loadRazorpay } from '../services/razorpay'
import { formatEventDate, formatEventTime, formatPrice } from '../utils/events'

function EventDetailsPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { user } = useAuth()
  const notify = useToast()
  const [event, setEvent] = useState(null)
  const [quantity, setQuantity] = useState(1)
  const [loading, setLoading] = useState(true)
  const [booking, setBooking] = useState(false)
  const [error, setError] = useState('')

  const [loadedEventId, setLoadedEventId] = useState(null)

  const loadEvent = useCallback(async () => {
    try {
      const { data } = await api.get(`events/${id}/`)
      setEvent(data)
      setLoadedEventId(id)
      setError('')
    } catch (requestError) {
      setError(getErrorMessage(requestError, 'This event could not be found.'))
    } finally {
      setLoading(false)
    }
  }, [id])

  useEffect(() => {
    let active = true
    api.get(`events/${id}/`)
      .then(({ data }) => {
        if (active) {
          setEvent(data)
          setLoadedEventId(id)
          setError('')
        }
      })
      .catch((requestError) => {
        if (active) setError(getErrorMessage(requestError, 'This event could not be found.'))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [id])

  function retryLoadEvent() {
    setLoading(true)
    setError('')
    loadEvent()
  }

  async function handleBooking() {
    if (!user) {
      notify('Sign in to reserve your tickets.', 'error')
      navigate('/login', { state: { from: `/events/${id}` } })
      return
    }

    setBooking(true)
    let order
    try {
      const { data } = await api.post(`events/${id}/book/`, { tickets: quantity })
      order = data
      await loadRazorpay()
      const checkout = new window.Razorpay({
        key: order.key_id,
        amount: order.amount,
        currency: order.currency,
        name: order.name,
        description: order.description,
        order_id: order.order_id,
        prefill: {
          name: user.full_name,
          email: user.email,
        },
        handler: async (payment) => {
          try {
            const { data: bookingData } = await api.post('bookings/payments/verify/', {
              booking_id: order.booking_id,
              razorpay_order_id: payment.razorpay_order_id,
              razorpay_payment_id: payment.razorpay_payment_id,
              razorpay_signature: payment.razorpay_signature,
            })
            if (bookingData.payment_status === 'paid') {
              notify('Payment successful. Your tickets are confirmed.')
            } else {
              notify('Payment received. Your booking confirmation is processing.')
            }
            navigate('/bookings')
          } catch (requestError) {
            notify(getErrorMessage(requestError, 'Payment confirmation is pending. Check My bookings shortly.'), 'error')
            navigate('/bookings')
          }
        },
        modal: {
          ondismiss: async () => {
            try {
              await api.post(`bookings/payments/${order.booking_id}/cancel/`)
            } catch (requestError) {
              if (requestError.response?.status !== 409) {
                notify(getErrorMessage(requestError, 'Checkout closed, but the ticket reservation could not be released.'), 'error')
              }
            }
          },
        },
        theme: { color: '#ff6848' },
      })
      checkout.on('payment.failed', ({ error: paymentError }) => {
        notify(
          paymentError.description || 'Payment attempt failed. You can retry or close checkout.',
          'error',
        )
      })
      checkout.open()
    } catch (requestError) {
      if (order) {
        try {
          await api.post(`bookings/payments/${order.booking_id}/cancel/`)
        } catch (cancelError) {
          if (cancelError.response?.status !== 409) {
            notify(getErrorMessage(cancelError, 'The payment reservation could not be released.'), 'error')
          }
        }
      }
      notify(getErrorMessage(requestError, 'Online payment could not be started.'), 'error')
    } finally {
      setBooking(false)
    }
  }

  if (loading || loadedEventId !== id) return <div className="wrap page-section"><LoadingState label="Loading event details…" /></div>
  if (error || !event) {
    return (
      <section className="wrap page-section detail-error">
        <ErrorState message={error || 'This event is no longer available.'} onRetry={retryLoadEvent} />
        <Link to="/events" className="text-link"><ArrowLeft size={15} /> Back to events</Link>
      </section>
    )
  }

  const subtotal = Number(event.ticket_price) * quantity

  return (
    <section className="wrap page-section">
      <Link to="/events" className="back-link"><ArrowLeft size={15} /> All events</Link>
      <div className="detail-layout">
        <div className="detail-main">
          <div className="detail-art">
            {event.image_url ? (
              <img src={event.image_url} alt={event.name} />
            ) : (
              <div className="event-art event-art--detail" aria-hidden="true">
                <span className="event-art__ring event-art__ring--one" />
                <span className="event-art__ring event-art__ring--two" />
                <span className="event-art__label">{event.category} / EVENTIFY</span>
                <span className="event-art__word">{event.category.toUpperCase()}</span>
              </div>
            )}
            <span className="detail-art__pill">{event.category}</span>
          </div>
          <div className="detail-title">
            <div><span className="eyebrow">THE ONE YOU CAME FOR</span><h1>{event.name}</h1></div>
            <span className="detail-code">#{event.event_code}</span>
          </div>
          <div className="detail-facts">
            <div><span className="detail-facts__icon"><CalendarDays size={18} /></span><span><small>DATE</small><strong>{formatEventDate(event)}</strong></span></div>
            <div><span className="detail-facts__icon"><Clock3 size={18} /></span><span><small>DOORS / START</small><strong>{formatEventTime(event)}</strong></span></div>
            <div><span className="detail-facts__icon"><MapPin size={18} /></span><span><small>LOCATION</small><strong>{event.venue}</strong></span></div>
          </div>
          <div className="detail-description">
            <span className="eyebrow">THE DETAILS</span>
            <p>{event.description}</p>
          </div>
        </div>
        <aside className="booking-card">
          <span className="eyebrow">YOUR NIGHT STARTS HERE</span>
          <h2>Make it happen.</h2>
          <div className="booking-card__price">{formatPrice(event.ticket_price)} <small>/ ticket</small></div>
          <div className="booking-card__availability">
            <span className={event.available_seats < 10 ? 'availability-dot availability-dot--low' : 'availability-dot'} />
            {event.available_seats > 0 ? `${event.available_seats} seats left` : 'Sold out'}
          </div>
          <div className="quantity-control">
            <span>Tickets</span>
            <div>
              <button
                type="button"
                aria-label="Remove one ticket"
                disabled={quantity <= 1}
                onClick={() => setQuantity((value) => Math.max(1, value - 1))}
              ><Minus size={15} /></button>
              <output aria-live="polite">{quantity}</output>
              <button
                type="button"
                aria-label="Add one ticket"
                disabled={quantity >= event.available_seats}
                onClick={() => setQuantity((value) => Math.min(event.available_seats, value + 1))}
              ><Plus size={15} /></button>
            </div>
          </div>
          <div className="booking-card__total"><span>Total</span><strong>{formatPrice(subtotal)}</strong></div>
          <button
            type="button"
            className="button button--primary button--full button--large"
            onClick={handleBooking}
            disabled={booking || event.available_seats < 1}
          >
            {booking ? <span className="spinner spinner--small" /> : <><TicketCheck size={17} /> {user ? `Pay ${formatPrice(subtotal)}` : 'Sign in to book'}</>}
          </button>
          <p className="booking-card__fine">Secure online payment in INR via Razorpay. Tickets confirm after payment succeeds.</p>
          <div className="booking-card__secure"><span>✳</span> A real plan. A real good time. <ArrowUpRight size={14} /></div>
        </aside>
      </div>
    </section>
  )
}

export default EventDetailsPage
