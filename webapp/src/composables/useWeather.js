import { ref } from 'vue'
import { apiClient } from '../api/client'

// Retry utility with exponential backoff
const retryWithBackoff = async (fn, retries = 3, delay = 1000) => {
  try {
    return await fn()
  } catch (err) {
    if (retries === 0) throw err
    // Wait before retry with exponential backoff
    await new Promise(resolve => setTimeout(resolve, delay))
    return retryWithBackoff(fn, retries - 1, delay * 2)
  }
}

export function useWeather() {
  const loading = ref(false)
  const error = ref(null)

  // Get user data
  const getUser = async () => {
    try {
      loading.value = true
      error.value = null
      const response = await retryWithBackoff(() => apiClient.get('/user'), 3, 1000)
      return response.data
    } catch (err) {
      console.error('User fetch error:', err.response?.status, err.response?.data)
      error.value = err.response?.data?.detail || 'Failed to fetch user data'
      throw err
    } finally {
      loading.value = false
    }
  }

  // Get weather forecast
  const getWeather = async (type = 'today') => {
    try {
      loading.value = true
      error.value = null
      const response = await retryWithBackoff(() => apiClient.get('/weather', {
        params: { forecast_type: type }
      }), 3, 1000)
      return response.data
    } catch (err) {
      error.value = err.response?.data?.detail || 'Failed to fetch weather'
      throw err
    } finally {
      loading.value = false
    }
  }

  // Search cities
  const searchCities = async (query) => {
    try {
      const response = await apiClient.get('/cities', {
        params: { q: query }
      })
      return response.data
    } catch (err) {
      error.value = err.response?.data?.detail || 'Failed to search cities'
      throw err
    }
  }

  // Set location
  const setLocation = async (location) => {
    try {
      loading.value = true
      error.value = null
      const response = await apiClient.post('/location', location)
      return response.data
    } catch (err) {
      error.value = err.response?.data?.detail || 'Failed to set location'
      throw err
    } finally {
      loading.value = false
    }
  }

  // Get current weather (temperature + weather code)
  const getCurrentWeather = async () => {
    try {
      const response = await retryWithBackoff(() => apiClient.get('/weather/current'), 2, 1000)
      return response.data
    } catch (err) {
      error.value = err.response?.data?.detail || 'Failed to fetch current weather'
      throw err
    }
  }

  // Get weather forecast (public endpoint, no auth required)
  const getWeatherPublic = async (name, lat, lon, type = 'today') => {
    try {
      loading.value = true
      error.value = null
      const response = await retryWithBackoff(() => apiClient.get('/weather/public', {
        params: { name, lat, lon, forecast_type: type }
      }), 3, 1000)
      return response.data
    } catch (err) {
      error.value = err.response?.data?.detail || 'Failed to fetch weather'
      throw err
    } finally {
      loading.value = false
    }
  }

  // Get current weather (public endpoint, no auth required)
  const getCurrentWeatherPublic = async (lat, lon) => {
    try {
      const response = await retryWithBackoff(() => apiClient.get('/weather/current/public', {
        params: { lat, lon }
      }), 2, 1000)
      return response.data
    } catch (err) {
      error.value = err.response?.data?.detail || 'Failed to fetch current weather'
      throw err
    }
  }

  return {
    loading,
    error,
    getUser,
    getWeather,
    searchCities,
    setLocation,
    getCurrentWeather,
    getWeatherPublic,
    getCurrentWeatherPublic
  }
}
