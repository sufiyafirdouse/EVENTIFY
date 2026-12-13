const dateFormatter = new Intl.DateTimeFormat('en', {
  weekday: 'short',
  month: 'short',
  day: 'numeric',
})

const timeFormatter = new Intl.DateTimeFormat('en', {
  hour: 'numeric',
  minute: '2-digit',
})

export function getEventDateTime(event) {
  return new Date(`${event.date}T${event.time || '00:00:00'}`)
}

export function formatEventDate(event) {
  return dateFormatter.format(getEventDateTime(event))
}

export function formatEventTime(event) {
  return timeFormatter.format(getEventDateTime(event))
}

export function isEventUpcoming(event) {
  return getEventDateTime(event) > new Date()
}

export function formatPrice(price) {
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 2,
  }).format(Number(price))
}
