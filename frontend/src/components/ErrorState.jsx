import { AlertCircle, RefreshCw } from 'lucide-react'

function ErrorState({ message, onRetry }) {
  return (
    <div className="state-card state-card--error" role="alert">
      <span className="state-card__icon"><AlertCircle size={20} /></span>
      <div>
        <strong>We couldn’t load this right now</strong>
        <p>{message}</p>
        {onRetry && (
          <button type="button" className="button button--outline button--small" onClick={onRetry}>
            <RefreshCw size={14} /> Try again
          </button>
        )}
      </div>
    </div>
  )
}

export default ErrorState
