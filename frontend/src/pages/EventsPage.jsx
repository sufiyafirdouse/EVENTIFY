import { useCallback, useEffect, useState } from 'react'
import { ArrowRight, Search, SlidersHorizontal, X } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import EmptyState from '../components/EmptyState'
import ErrorState from '../components/ErrorState'
import EventCard from '../components/EventCard'
import LoadingState from '../components/LoadingState'
import api from '../services/api'
import { getErrorMessage } from '../services/errors'

const categoryOptions = [
  'Concert',
  'Conference',
  'Sports',
  'Theatre',
  'Workshop',
  'Technology',
  'Entertainment',
]

function EventsPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [filters, setFilters] = useState({
    search: '',
    category: searchParams.get('category') || '',
    start_date: '',
    end_date: '',
    min_price: '',
    max_price: '',
  })
  const [events, setEvents] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [appliedFilters, setAppliedFilters] = useState(() => {
    const category = searchParams.get('category')
    return category ? { category } : {}
  })

  const loadEvents = useCallback(async (query = {}) => {
    try {
      const params = Object.fromEntries(
        Object.entries(query).filter(([, value]) => value !== ''),
      )
      const { data } = await api.get('events/search/', { params })
      setEvents(data)
      setError('')
    } catch (requestError) {
      setError(getErrorMessage(requestError, 'Events could not be loaded.'))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    const category = searchParams.get('category') || ''
    const params = category ? { category } : {}
    api.get('events/search/', { params })
      .then(({ data }) => {
        if (active) {
          setEvents(data)
          setError('')
        }
      })
      .catch((requestError) => {
        if (active) setError(getErrorMessage(requestError, 'Events could not be loaded.'))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [searchParams])

  function updateFilter(event) {
    setFilters((current) => ({ ...current, [event.target.name]: event.target.value }))
  }

  function submitFilters(event) {
    event.preventDefault()
    const nextFilters = Object.fromEntries(
      Object.entries(filters).filter(([, value]) => value !== ''),
    )
    setAppliedFilters(nextFilters)
    setLoading(true)
    setError('')
    loadEvents(nextFilters)
  }

  function clearFilters() {
    const empty = { search: '', category: '', start_date: '', end_date: '', min_price: '', max_price: '' }
    setFilters(empty)
    setAppliedFilters({})
    if (searchParams.has('category')) setSearchParams({}, { replace: true })
    setLoading(true)
    setError('')
    loadEvents({})
  }

  function retryLoadEvents() {
    setLoading(true)
    setError('')
    loadEvents(appliedFilters)
  }

  return (
    <section className="page-section wrap">
      <div className="page-intro page-intro--events">
        <div>
          <span className="eyebrow">THE GOOD STUFF, ALL IN ONE PLACE</span>
          <h1>Find your <span>thing.</span></h1>
          <p>Search the calendar, follow a feeling, or see where the night takes you.</p>
        </div>
        <span className="page-intro__scribble" aria-hidden="true">✳</span>
      </div>

      <form className="filter-panel" onSubmit={submitFilters}>
        <label className="search-field">
          <Search size={18} />
          <span className="sr-only">Search events or venues</span>
          <input
            name="search"
            value={filters.search}
            onChange={updateFilter}
            placeholder="Search events, venues…"
          />
        </label>
        <label>
          <span className="sr-only">Category</span>
          <select name="category" value={filters.category} onChange={updateFilter}>
            <option value="">All categories</option>
            {categoryOptions.map((category) => <option key={category}>{category}</option>)}
          </select>
        </label>
        <label>
          <span className="sr-only">From date</span>
          <input type="date" name="start_date" value={filters.start_date} onChange={updateFilter} />
        </label>
        <label>
          <span className="sr-only">To date</span>
          <input type="date" name="end_date" value={filters.end_date} onChange={updateFilter} />
        </label>
        <label className="price-input">
          <span className="price-input__currency">₹</span>
          <span className="sr-only">Minimum price</span>
          <input type="number" min="0" name="min_price" value={filters.min_price} onChange={updateFilter} placeholder="Min" />
        </label>
        <label className="price-input">
          <span className="price-input__currency">₹</span>
          <span className="sr-only">Maximum price</span>
          <input type="number" min="0" name="max_price" value={filters.max_price} onChange={updateFilter} placeholder="Max" />
        </label>
        <button className="button button--primary filter-submit" type="submit"><SlidersHorizontal size={16} /> Filter</button>
      </form>

      <div className="results-bar">
        <p><strong>{loading ? '—' : events.length}</strong> events to explore</p>
        {Object.keys(appliedFilters).length > 0 && (
          <button type="button" className="clear-filters" onClick={clearFilters}><X size={14} /> Clear filters</button>
        )}
      </div>

      {loading && <LoadingState label="Looking for your next favorite…" />}
      {error && <ErrorState message={error} onRetry={retryLoadEvents} />}
      {!loading && !error && events.length === 0 && (
        <EmptyState
          title="No events match just yet."
          description="Try widening your dates or clearing a filter. There’s always something around the corner."
          action={<button type="button" className="button button--outline" onClick={clearFilters}>Clear filters <ArrowRight size={15} /></button>}
        />
      )}
      {!loading && !error && events.length > 0 && (
        <div className="event-grid event-grid--browse">
          {events.map((event) => <EventCard event={event} key={event.id} />)}
        </div>
      )}
      <div className="page-bottom-note"><span>Good plans have a way of finding you.</span><Link to="/">Back to the beginning <ArrowRight size={14} /></Link></div>
    </section>
  )
}

export default EventsPage
