import { CalendarDays } from 'lucide-react'

function EmptyState({ title, description, action }) {
  return (
    <div className="empty-state">
      <span className="empty-state__icon"><CalendarDays size={21} /></span>
      <h3>{title}</h3>
      <p>{description}</p>
      {action}
    </div>
  )
}

export default EmptyState
