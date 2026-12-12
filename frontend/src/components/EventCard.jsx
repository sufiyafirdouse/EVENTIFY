import { ArrowUpRight, CalendarDays, MapPin } from 'lucide-react'
import { Link } from 'react-router-dom'
import { formatEventDate, formatPrice } from '../utils/events'

function EventCard({ event }) {
  return (
    <article className="event-card">
      <Link to={`/events/${event.id}`} className="event-card__image" aria-label={`View ${event.name}`}>
        {event.image_url ? (
          <img src={event.image_url} alt="" loading="lazy" />
        ) : (
          <div className="event-art" aria-hidden="true">
            <span className="event-art__ring event-art__ring--one" />
            <span className="event-art__ring event-art__ring--two" />
            <span className="event-art__label">{event.category}</span>
            <span className="event-art__word">{event.category.slice(0, 3).toUpperCase()}</span>
          </div>
        )}
        <span className="event-card__category">{event.category}</span>
        <span className="event-card__arrow"><ArrowUpRight size={17} /></span>
      </Link>
      <div className="event-card__body">
        <h3><Link to={`/events/${event.id}`}>{event.name}</Link></h3>
        <div className="event-card__meta">
          <span><CalendarDays size={14} /> {formatEventDate(event)}</span>
          <span><MapPin size={14} /> {event.venue}</span>
        </div>
        <div className="event-card__bottom">
          <span className="event-card__price">{formatPrice(event.ticket_price)} <small> / ticket</small></span>
          <span className="event-card__seats">{event.available_seats} seats left</span>
        </div>
      </div>
    </article>
  )
}

export default EventCard
