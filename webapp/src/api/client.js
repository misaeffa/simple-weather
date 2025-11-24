import axios from 'axios'

// If VITE_API_URL is empty or not set, use relative URLs (same origin)
const API_URL = import.meta.env.VITE_API_URL || ''

export const apiClient = axios.create({
  baseURL: API_URL ? `${API_URL}/api` : '/api',
  headers: {
    'Content-Type': 'application/json'
  }
})

// Add initData to all requests
export function setInitData(initData) {
  if (initData) {
    apiClient.defaults.headers.common['X-Telegram-Init-Data'] = initData
  } else {
    // Remove header if initData is empty/null
    delete apiClient.defaults.headers.common['X-Telegram-Init-Data']
  }
}
