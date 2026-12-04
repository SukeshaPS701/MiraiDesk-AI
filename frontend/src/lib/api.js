
const API_BASE_URL = 'http://127.0.0.1:8000'

const TOKEN_KEY = 'miraidesk_access_token'

// Read the temporary session token
export function getToken() {
  return sessionStorage.getItem(TOKEN_KEY)
}

// Save the JWT for the current browser session
export function saveToken(token) {
  sessionStorage.setItem(TOKEN_KEY, token)
}

// Clear authentication
export function clearToken() {
  sessionStorage.removeItem(TOKEN_KEY)
}

// Reusable API request function
async function apiRequest(endpoint, options = {}) {
  const token = getToken()

  const headers = {
    'Content-Type': 'application/json',
    ...options.headers,
  }

  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...options,
    headers,
  })

  const result = await response.json().catch(() => null)

  if (!response.ok) {
    const message =
      result?.detail ||
      result?.error?.message ||
      'Something went wrong. Please try again.'

    throw new Error(
      typeof message === 'string' ? message : 'Request validation failed.'
    )
  }

  return result
}

// Login
export async function loginUser(email, password) {
  const result = await apiRequest('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  })

  saveToken(result.access_token)

  return result
}

// Get authenticated user
export async function getCurrentUser() {
  return apiRequest('/auth/me')
}

// Get memory audit logs
export async function getAuditLogs(skip = 0, limit = 20) {
  return apiRequest(
    `/memory/audit-logs?skip=${skip}&limit=${limit}`
  )
}

// Logout
export function logoutUser() {
  clearToken()
}
