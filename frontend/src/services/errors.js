export function getErrorMessage(error, fallback = 'Something went wrong. Please try again.') {
  const data = error?.response?.data
  if (typeof data?.detail === 'string') return data.detail
  if (typeof data === 'string') return data

  if (data && typeof data === 'object') {
    const firstError = Object.values(data).flat(Infinity).find((value) => typeof value === 'string')
    if (firstError) return firstError
  }

  return error?.message || fallback
}
