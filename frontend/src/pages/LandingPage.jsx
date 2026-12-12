import { useCallback, useEffect, useState } from 'react'
import { ArrowRight, ArrowUpRight, BriefcaseBusiness, Music2, Sparkles, Trophy, WandSparkles } from 'lucide-react'
import { Link } from 'react-router-dom'
import EventCard from '../components/EventCard'
import ErrorState from '../components/ErrorState'
import LoadingState from '../components/LoadingState'
import api from '../services/api'
import { getErrorMessage } from '../services/errors'

const categories = [
  { name: 'Music', icon: Music2, category: 'Concert' },
  { name: 'Ideas', icon: BriefcaseBusiness, category: 'Conference' },
  { name: 'Live sport', icon: Trophy, category: 'Sports' },
  { name: 'Just because', icon: WandSparkles, category: 'Entertainment' },
]

function LandingPage() {
  const [events, setEvents] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadEvents = useCallback(async () => {
    try {
      const { data } = await api.get('events/')
      setEvents(data.slice(0, 3))
      setError('')
    } catch (requestError) {
      setError(getErrorMessage(requestError, 'Featured events are temporarily unavailable.'))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    api.get('events/')
      .then(({ data }) => {
        if (active) {
          setEvents(data.slice(0, 3))
          setError('')
        }
      })
      .catch((requestError) => {
        if (active) setError(getErrorMessage(requestError, 'Featured events are temporarily unavailable.'))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  function retryLoadEvents() {
    setLoading(true)
    setError('')
    loadEvents()
  }

  return (
    <>
      <section className="hero wrap">
        <div className="hero__copy">
          <span className="eyebrow"><Sparkles size={14} /> FIND YOUR NEXT FAVORITE MOMENT</span>
          <h1>Make room<br />for <span>something</span><br />unforgettable.</h1>
          <p>From front-row nights to little-known gems, find the events worth leaving home for.</p>
          <div className="hero__actions">
            <Link to="/events" className="button button--primary button--large">
              Explore events <ArrowRight size={17} />
            </Link>
            <span className="hero__note">Good plans start here.</span>
          </div>
          <div className="hero__proof">
            <div className="avatar-stack" aria-hidden="true"><i>E</i><i>V</i><i>!</i></div>
            <span><strong>One great night</strong><br />can change your whole week.</span>
          </div>
        </div>
        <div className="hero__visual" aria-label="Abstract event poster artwork">
          <div className="hero-art">
            <div className="hero-art__top"><span>EVENTIFY ORIGINAL</span><span>NO. 001</span></div>
            <div className="hero-art__sun" />
            <div className="hero-art__orbit hero-art__orbit--one" />
            <div className="hero-art__orbit hero-art__orbit--two" />
            <div className="hero-art__beam" />
            <div className="hero-art__bottom">
              <span>THE NIGHT IS<br />WIDE OPEN</span>
              <span className="hero-art__spark">✳</span>
            </div>
          </div>
          <div className="hero-sticker"><span>Make it<br />a story.</span><ArrowUpRight size={20} /></div>
          <div className="hero-float"><span className="hero-float__dot" /> PLANS, MADE BETTER</div>
        </div>
      </section>

      <section className="category-strip">
        <div className="wrap">
          <div className="section-heading section-heading--compact">
            <div><span className="eyebrow">A LITTLE BIT OF EVERYTHING</span><h2>Pick your kind of night.</h2></div>
            <Link className="text-link" to="/events">All categories <ArrowRight size={15} /></Link>
          </div>
          <div className="category-grid">
            {categories.map(({ name, icon: Icon, category }, index) => (
              <Link
                className={`category-tile category-tile--${index + 1}`}
                key={category}
                to={`/events?category=${encodeURIComponent(category)}`}
              >
                <span className="category-tile__icon"><Icon size={20} /></span>
                <span><small>DISCOVER</small><strong>{name}</strong></span>
                <ArrowUpRight className="category-tile__arrow" size={17} />
              </Link>
            ))}
          </div>
        </div>
      </section>

      <section className="featured-section wrap">
        <div className="section-heading">
          <div><span className="eyebrow">CURATED FOR YOUR CALENDAR</span><h2>Worth stepping out for.</h2></div>
          <Link className="button button--outline" to="/events">Explore all <ArrowRight size={16} /></Link>
        </div>
        {loading ? <LoadingState label="Finding the good stuff…" /> : null}
        {error ? <ErrorState message={error} onRetry={retryLoadEvents} /> : null}
        {!loading && !error && events.length === 0 && (
          <div className="feature-empty">
            <div className="feature-empty__mark"><Sparkles size={21} /></div>
            <div><strong>The calendar is yours to fill.</strong><p>New events are on their way. Check back soon or explore what’s coming up.</p></div>
            <Link className="text-link" to="/events">Browse events <ArrowRight size={15} /></Link>
          </div>
        )}
        {!loading && !error && events.length > 0 && (
          <div className="event-grid">{events.map((event) => <EventCard event={event} key={event.id} />)}</div>
        )}
      </section>

      <section className="closing-band">
        <div className="wrap closing-band__inner">
          <div><span className="eyebrow">YOUR NEXT GREAT STORY</span><h2>It’s out there.<br /><span>Go find it.</span></h2></div>
          <Link to="/events" className="button button--light button--large">Find an event <ArrowUpRight size={17} /></Link>
          <div className="closing-band__shape" aria-hidden="true">✳</div>
        </div>
      </section>
    </>
  )
}

export default LandingPage
