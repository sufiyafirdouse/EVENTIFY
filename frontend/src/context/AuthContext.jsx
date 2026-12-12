import { useEffect, useMemo, useState } from 'react'
import { AuthContext } from '../contexts/AuthContext'
import api, {
  clearTokens,
  getAccessToken,
  getRefreshToken,
  storeTokens,
} from '../services/api'

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(
    () => Boolean(getAccessToken() || getRefreshToken()),
  )

  useEffect(() => {
    let active = true
    if (!getAccessToken() && !getRefreshToken()) {
      return () => {
        active = false
      }
    }

    api
      .get('auth/me/')
      .then(({ data }) => {
        if (active) setUser(data)
      })
      .catch(() => {
        clearTokens()
        if (active) setUser(null)
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [])

  async function login(email, password) {
    const { data: tokens } = await api.post('auth/token/', { email, password })
    storeTokens(tokens)
    try {
      const { data: profile } = await api.get('auth/me/')
      setUser(profile)
      return profile
    } catch (error) {
      clearTokens()
      throw error
    }
  }

  async function register({ full_name, email, password, confirm_password }) {
    return api.post('auth/register/', {
      full_name,
      email,
      password,
      confirm_password,
    })
  }

  async function logout() {
    const refresh = getRefreshToken()
    try {
      if (refresh) await api.post('auth/logout/', { refresh })
    } finally {
      clearTokens()
      setUser(null)
    }
  }

  const value = useMemo(
    () => ({ user, loading, login, register, logout }),
    [user, loading],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
