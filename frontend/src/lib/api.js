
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
      typeof message === 'string'
        ? message
        : 'Request validation failed.'
    )
  }

  return result
}

// Build query parameters for audit filters
function buildAuditFilterParams(filters = {}) {
  const params = new URLSearchParams()

  if (filters.start_date) {
    params.set('start_date', filters.start_date)
  }

  if (filters.end_date) {
    params.set('end_date', filters.end_date)
  }

  if (filters.event_type) {
    params.set('event_type', filters.event_type)
  }

  if (filters.status) {
    params.set('status', filters.status)
  }

  if (filters.search?.trim()) {
    params.set('search', filters.search.trim())
  }

  return params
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

// Get memory audit logs with pagination and filters
export async function getAuditLogs(
  skip = 0,
  limit = 20,
  filters = {}
) {
  const params = buildAuditFilterParams(filters)

  params.set('skip', String(skip))
  params.set('limit', String(limit))

  return apiRequest(
    `/memory/audit-logs?${params.toString()}`
  )
}

// Get memory audit analytics with filters
export async function getAuditAnalytics(filters = {}) {
  const params = buildAuditFilterParams(filters)
  const query = params.toString()

  const endpoint = query
    ? `/memory/audit-logs/analytics?${query}`
    : '/memory/audit-logs/analytics'

  return apiRequest(endpoint)
}

// Export all matching audit logs as CSV
export async function exportAuditLogs(filters = {}) {
  const token = getToken()
  const params = buildAuditFilterParams(filters)
  const query = params.toString()

  const endpoint = query
    ? `/memory/audit-logs/export?${query}`
    : '/memory/audit-logs/export'

  const headers = {}

  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    method: 'GET',
    headers,
  })

  if (!response.ok) {
    const result = await response.json().catch(() => null)

    const message =
      result?.detail ||
      result?.error?.message ||
      'CSV export failed. Please try again.'

    throw new Error(
      typeof message === 'string'
        ? message
        : 'Unable to export audit logs.'
    )
  }

  const blob = await response.blob()

  const contentDisposition =
    response.headers.get('Content-Disposition') || ''

  const filenameMatch = contentDisposition.match(
    /filename="?([^";]+)"?/i
  )

  const filename =
    filenameMatch?.[1] || 'miraidesk_audit_logs.csv'

  return {
    blob,
    filename,
  }
}

// Logout
export function logoutUser() {
  clearToken()
}

// Get all conversations for the authenticated user
export async function getConversations() {
  return apiRequest('/conversations/')
}

// Create a new conversation
export async function createConversation(title = 'New Conversation') {
  return apiRequest('/conversations/', {
    method: 'POST',
    body: JSON.stringify({ title }),
  })
}

// Get messages from a conversation
export async function getConversationMessages(conversationId) {
  return apiRequest(`/conversations/${conversationId}/messages`)
}

// Search conversations with pagination, role and date filters
export async function searchConversations(
  query,
  limit = 10,
  filters = {}
) {
  const cleanedQuery = String(query ?? '').trim()

  if (cleanedQuery.length < 2) {
    throw new Error('Please enter at least 2 characters to search.')
  }

  if (cleanedQuery.length > 500) {
    throw new Error('Search query cannot exceed 500 characters.')
  }

  if (!Number.isInteger(limit) || limit < 1 || limit > 10) {
    throw new Error('Search limit must be between 1 and 10.')
  }

  const page = Number(filters.page ?? 1)

  if (!Number.isInteger(page) || page < 1) {
    throw new Error('Page number must be a positive integer.')
  }

  const role = filters.role || 'all'

  if (!['all', 'user', 'assistant'].includes(role)) {
    throw new Error('Invalid search role.')
  }

  if (
    filters.start_date &&
    filters.end_date &&
    filters.end_date < filters.start_date
  ) {
    throw new Error('End date must be on or after the start date.')
  }

  const searchPayload = {
    query: cleanedQuery,
    limit,
    page,
    role,
    start_date: filters.start_date || null,
    end_date: filters.end_date || null,
  }

  return apiRequest('/conversations/search', {
    method: 'POST',
    body: JSON.stringify(searchPayload),
  })
}

// Send a message to the AI
export async function sendChatMessage(conversationId, message) {
  return apiRequest('/chat/', {
    method: 'POST',
    body: JSON.stringify({
      conversation_id: conversationId,
      message,
    }),
  })
}

// Get the current user's feedback for an assistant response
export async function getResponseFeedback(messageId) {
  return apiRequest(`/feedback/${messageId}`)
}

// Submit or update feedback for an assistant response
export async function submitResponseFeedback(
  messageId,
  rating,
  comment = null
) {
  return apiRequest(`/feedback/${messageId}`, {
    method: 'POST',
    body: JSON.stringify({
      rating,
      comment,
    }),
  })
}
