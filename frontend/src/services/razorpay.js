let scriptPromise

export function loadRazorpay() {
  if (window.Razorpay) return Promise.resolve()
  if (scriptPromise) return scriptPromise

  scriptPromise = new Promise((resolve, reject) => {
    const script = document.createElement('script')
    script.src = 'https://checkout.razorpay.com/v1/checkout.js'
    script.async = true
    script.onload = () => resolve()
    script.onerror = () => {
      scriptPromise = null
      reject(new Error('Razorpay checkout could not be loaded. Check your internet connection.'))
    }
    document.body.appendChild(script)
  })

  return scriptPromise
}
