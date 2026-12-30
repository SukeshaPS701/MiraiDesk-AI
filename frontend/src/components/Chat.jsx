import { Fragment, useEffect, useRef, useState } from 'react'
import {
  Bot,
  MessageCircle,
  Plus,
  Send,
  UserRound,
  LoaderCircle,
  Sparkles,
  AlertCircle,
  ThumbsUp,
  ThumbsDown,
  Search,
} from 'lucide-react'

import {
  getConversations,
  createConversation,
  getConversationMessages,
  sendChatMessage,
  getResponseFeedback,
  submitResponseFeedback,
  searchConversations,
} from '../lib/api'

// =====================================================
// MARKDOWN INLINE RENDERER
// =====================================================

function normalizeMarkdown(content) {
  return String(content ?? '')
    .replace(/\\([\\`*_{}\[\]()#+\-.!|>~])/g, '$1')
}

function renderInline(text) {
  const pattern =
    /(`[^`]+`|\*\*[^*]+?\*\*|__.+?__|\*[^*\n]+?\*|_[^_\n]+?_|~~.+?~~|\[[^\]]+\]\([^)]+\))/g

  const parts = text.split(pattern)

  return parts.map((part, index) => {
    if (!part) return null

    if (part.startsWith('`') && part.endsWith('`')) {
      return (
        <code className="markdown-inline-code" key={index}>
          {part.slice(1, -1)}
        </code>
      )
    }

    if (part.startsWith('**') && part.endsWith('**')) {
      return (
        <strong key={index}>
          {renderInline(part.slice(2, -2))}
        </strong>
      )
    }

    if (part.startsWith('__') && part.endsWith('__')) {
      return (
        <strong key={index}>
          {renderInline(part.slice(2, -2))}
        </strong>
      )
    }

    if (part.startsWith('~~') && part.endsWith('~~')) {
      return (
        <del key={index}>
          {part.slice(2, -2)}
        </del>
      )
    }

    if (part.startsWith('*') && part.endsWith('*')) {
      return (
        <em key={index}>
          {renderInline(part.slice(1, -1))}
        </em>
      )
    }

    if (part.startsWith('_') && part.endsWith('_')) {
      return (
        <em key={index}>
          {renderInline(part.slice(1, -1))}
        </em>
      )
    }

    if (part.startsWith('[')) {
      const match = part.match(
        /^\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)$/
      )

      if (match) {
        return (
          <a
            key={index}
            href={match[2]}
            target="_blank"
            rel="noopener noreferrer"
          >
            {match[1]}
          </a>
        )
      }
    }

    return <Fragment key={index}>{part}</Fragment>
  })
}

// =====================================================
// MARKDOWN BLOCK RENDERER
// =====================================================

function MarkdownContent({ content }) {
  const normalized = normalizeMarkdown(content)
  const lines = normalized.split('\n')

  const elements = []
  let paragraph = []
  let index = 0

  function flushParagraph() {
    if (paragraph.length === 0) return

    elements.push(
      <p key={`paragraph-${index}`}>
        {renderInline(paragraph.join(' '))}
      </p>
    )

    paragraph = []
  }

  while (index < lines.length) {
    const line = lines[index]
    const trimmed = line.trim()

    if (!trimmed) {
      flushParagraph()
      index++
      continue
    }

    // Fenced code blocks
    const codeFence = trimmed.match(/^```([\w+-]*)$/)

    if (codeFence) {
      flushParagraph()

      const language = codeFence[1] || ''
      const codeLines = []

      index++

      while (
        index < lines.length &&
        !lines[index].trim().startsWith('```')
      ) {
        codeLines.push(lines[index])
        index++
      }

      if (
        index < lines.length &&
        lines[index].trim().startsWith('```')
      ) {
        index++
      }

      elements.push(
        <pre
          className="markdown-code-block"
          key={`code-${index}`}
        >
          <code className={language ? `language-${language}` : ''}>
            {codeLines.join('\n')}
          </code>
        </pre>
      )

      continue
    }

    // Headings
    const heading = trimmed.match(/^(#{1,6})\s+(.+)$/)

    if (heading) {
      flushParagraph()

      const level = heading[1].length
      const HeadingTag = `h${level}`

      elements.push(
        <HeadingTag key={`heading-${index}`}>
          {renderInline(heading[2])}
        </HeadingTag>
      )

      index++
      continue
    }

    // Horizontal rule
    if (/^([-*_])\s*(?:[-*_]\s*){2,}$/.test(trimmed)) {
      flushParagraph()

      elements.push(<hr key={`rule-${index}`} />)

      index++
      continue
    }

    // Unordered lists
    if (/^[-*+]\s+/.test(trimmed)) {
      flushParagraph()

      const listItems = []

      while (
        index < lines.length &&
        /^[-*+]\s+/.test(lines[index].trim())
      ) {
        const item = lines[index].trim().replace(
          /^[-*+]\s+/,
          ''
        )

        listItems.push(
          <li key={`unordered-${index}`}>
            {renderInline(item)}
          </li>
        )

        index++
      }

      elements.push(
        <ul key={`list-${index}`}>
          {listItems}
        </ul>
      )

      continue
    }

    // Ordered lists
    if (/^\d+[.)]\s+/.test(trimmed)) {
      flushParagraph()

      const listItems = []

      while (
        index < lines.length &&
        /^\d+[.)]\s+/.test(lines[index].trim())
      ) {
        const item = lines[index].trim().replace(
          /^\d+[.)]\s+/,
          ''
        )

        listItems.push(
          <li key={`ordered-${index}`}>
            {renderInline(item)}
          </li>
        )

        index++
      }

      elements.push(
        <ol key={`ordered-list-${index}`}>
          {listItems}
        </ol>
      )

      continue
    }

    // Blockquotes
    if (trimmed.startsWith('>')) {
      flushParagraph()

      const quote = []

      while (
        index < lines.length &&
        lines[index].trim().startsWith('>')
      ) {
        quote.push(
          lines[index].trim().replace(/^>\s?/, '')
        )

        index++
      }

      elements.push(
        <blockquote key={`quote-${index}`}>
          {renderInline(quote.join(' '))}
        </blockquote>
      )

      continue
    }

    paragraph.push(trimmed)
    index++
  }

  flushParagraph()

  return (
    <div className="markdown-content">
      {elements}
    </div>
  )
}

// =====================================================
// MAIN CHAT COMPONENT
// =====================================================

function Chat() {
  const [conversations, setConversations] = useState([])
  const [selectedConversation, setSelectedConversation] = useState(null)
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')

  // Conversation search state
  const [searchQuery, setSearchQuery] = useState('')
  const [searchRole, setSearchRole] = useState('all')
  const [searchStartDate, setSearchStartDate] = useState('')
  const [searchEndDate, setSearchEndDate] = useState('')
  const [searchResults, setSearchResults] = useState([])
  const [searchPagination, setSearchPagination] = useState({
    page: 1,
    page_size: 10,
    total_results: 0,
    total_pages: 0,
    has_next: false,
    has_previous: false,
  })
  const [searchLoading, setSearchLoading] = useState(false)
  const [searchError, setSearchError] = useState('')
  const [hasSearched, setHasSearched] = useState(false)

  const [loadingConversations, setLoadingConversations] = useState(true)
  const [loadingMessages, setLoadingMessages] = useState(false)
  const [sending, setSending] = useState(false)

  // Feedback state
  const [feedback, setFeedback] = useState({})
  const [feedbackLoading, setFeedbackLoading] = useState({})
  const [feedbackErrors, setFeedbackErrors] = useState({})

  const [error, setError] = useState('')
  const messagesEndRef = useRef(null)

  // -----------------------------------------------
  // LOAD CONVERSATIONS
  // -----------------------------------------------

  useEffect(() => {
    let cancelled = false

    async function loadConversations() {
      try {
        setLoadingConversations(true)

        const data = await getConversations()

        if (!cancelled) {
          setConversations(Array.isArray(data) ? data : [])
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || 'Unable to load conversations.')
        }
      } finally {
        if (!cancelled) {
          setLoadingConversations(false)
        }
      }
    }

    loadConversations()

    return () => {
      cancelled = true
    }
  }, [])

  // -----------------------------------------------
  // LOAD SELECTED CONVERSATION MESSAGES
  // -----------------------------------------------

  useEffect(() => {
    if (!selectedConversation) {
      setMessages([])
      setFeedback({})
      return
    }

    let cancelled = false

    async function loadMessages() {
      try {
        setLoadingMessages(true)
        setError('')

        setFeedback({})
        setFeedbackErrors({})

        const data = await getConversationMessages(
          selectedConversation.id
        )

        if (cancelled) return

        const loadedMessages = Array.isArray(data) ? data : []

        setMessages(loadedMessages)

        // Load saved feedback for assistant messages.
        const assistantMessages = loadedMessages.filter(
          (message) =>
            message.role === 'assistant' &&
            message.id != null
        )

        const feedbackResults = await Promise.all(
          assistantMessages.map(async (message) => {
            try {
              const result = await getResponseFeedback(message.id)

              return {
                messageId: message.id,
                rating: result?.data?.rating ?? null,
              }
            } catch {
              // Feedback loading must not break chat history.
              return {
                messageId: message.id,
                rating: null,
              }
            }
          })
        )

        if (!cancelled) {
          const savedFeedback = {}

          feedbackResults.forEach((item) => {
            if (item.rating) {
              savedFeedback[item.messageId] = item.rating
            }
          })

          setFeedback(savedFeedback)
        }
      } catch (err) {
        if (!cancelled) {
          setMessages([])
          setError(err.message || 'Unable to load messages.')
        }
      } finally {
        if (!cancelled) {
          setLoadingMessages(false)
        }
      }
    }

    loadMessages()

    return () => {
      cancelled = true
    }
  }, [selectedConversation?.id])

  // -----------------------------------------------
  // AUTO SCROLL
  // -----------------------------------------------

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: 'smooth',
      block: 'end',
    })
  }, [messages, sending])

  // -----------------------------------------------
  // CREATE NEW CONVERSATION
  // -----------------------------------------------

  async function handleNewConversation() {
    try {
      setError('')

      const conversation = await createConversation('New Conversation')

      setConversations((current) => [
        conversation,
        ...current.filter((item) => item.id !== conversation.id),
      ])

      setSelectedConversation(conversation)
      setMessages([])
      setFeedback({})
      setFeedbackErrors({})
      setInput('')
    } catch (err) {
      setError(err.message || 'Unable to create a conversation.')
    }
  }

  // -----------------------------------------------
  // SEARCH CONVERSATIONS
  // -----------------------------------------------

  async function performConversationSearch(nextPage = 1) {
    const query = searchQuery.trim()

    if (query.length < 2) {
      setSearchResults([])
      setHasSearched(false)
      setSearchError('Enter at least 2 characters to search.')
      return
    }

    if (
      searchStartDate &&
      searchEndDate &&
      searchEndDate < searchStartDate
    ) {
      setSearchResults([])
      setHasSearched(false)
      setSearchError('End date must be on or after the start date.')
      return
    }

    setSearchLoading(true)
    setSearchError('')

    try {
      const result = await searchConversations(query, 10, {
        page: nextPage,
        role: searchRole,
        start_date: searchStartDate || undefined,
        end_date: searchEndDate || undefined,
      })

      if (result?.success === false) {
        throw new Error('Conversation search failed.')
      }

      const results = Array.isArray(result?.data) ? result.data : []
      setSearchResults(results)

      setSearchPagination(
        result?.pagination || {
          page: nextPage,
          page_size: 10,
          total_results: result?.count ?? results.length,
          total_pages: results.length > 0 ? 1 : 0,
          has_next: false,
          has_previous: nextPage > 1,
        }
      )

      setHasSearched(true)
    } catch (err) {
      setSearchResults([])
      setSearchPagination({
        page: 1,
        page_size: 10,
        total_results: 0,
        total_pages: 0,
        has_next: false,
        has_previous: false,
      })
      setSearchError(err.message || 'Unable to search conversations.')
    } finally {
      setSearchLoading(false)
    }
  }

  async function handleConversationSearch(event) {
    event.preventDefault()
    await performConversationSearch(1)
  }

  async function handleSearchPageChange(nextPage) {
    if (
      searchLoading ||
      nextPage < 1 ||
      nextPage > searchPagination.total_pages
    ) {
      return
    }

    await performConversationSearch(nextPage)
  }

  function handleClearSearch() {
    setSearchQuery('')
    setSearchRole('all')
    setSearchStartDate('')
    setSearchEndDate('')
    setSearchResults([])
    setSearchError('')
    setHasSearched(false)
    setSearchPagination({
      page: 1,
      page_size: 10,
      total_results: 0,
      total_pages: 0,
      has_next: false,
      has_previous: false,
    })
  }

  function handleSearchResultClick(result) {
    const conversation =
      conversations.find(
        (item) => String(item.id) === String(result.conversation_id)
      ) || {
        id: result.conversation_id,
        title: result.conversation_title || 'Conversation',
      }

    setSelectedConversation(conversation)
    setError('')
  }

  // -----------------------------------------------
  // SEND MESSAGE
  // -----------------------------------------------

  async function handleSendMessage(event) {
    event.preventDefault()

    const content = input.trim()

    if (!content || !selectedConversation || sending) {
      return
    }

    setInput('')
    setError('')
    setSending(true)

    try {
      const result = await sendChatMessage(
        selectedConversation.id,
        content
      )

      setMessages((current) => [
        ...current,
        result.user_message,
        result.assistant_message,
      ])

      const updated = await getConversations()
      setConversations(Array.isArray(updated) ? updated : [])
    } catch (err) {
      setInput(content)
      setError(err.message || 'Unable to send your message.')
    } finally {
      setSending(false)
    }
  }

  // -----------------------------------------------
  // SUBMIT RESPONSE FEEDBACK
  // -----------------------------------------------

  async function handleFeedback(messageId, rating) {
    if (!messageId || feedbackLoading[messageId]) {
      return
    }

    setFeedbackLoading((current) => ({
      ...current,
      [messageId]: true,
    }))

    setFeedbackErrors((current) => ({
      ...current,
      [messageId]: '',
    }))

    try {
      const result = await submitResponseFeedback(
        messageId,
        rating
      )

      if (result?.success === false) {
        throw new Error('Unable to save your feedback.')
      }

      setFeedback((current) => ({
        ...current,
        [messageId]: result?.data?.rating ?? rating,
      }))
    } catch (err) {
      setFeedbackErrors((current) => ({
        ...current,
        [messageId]:
          err.message || 'Unable to save feedback. Please try again.',
      }))
    } finally {
      setFeedbackLoading((current) => ({
        ...current,
        [messageId]: false,
      }))
    }
  }

  // -----------------------------------------------
  // FORMAT MESSAGE TIME
  // -----------------------------------------------

  function formatTime(value) {
    if (!value) return ''

    return new Date(value).toLocaleTimeString([], {
      hour: '2-digit',
      minute: '2-digit',
    })
  }

  // -----------------------------------------------
  // CHAT UI
  // -----------------------------------------------

  return (
    <section className="chat-workspace">

      {/* CONVERSATION SIDEBAR */}

      <aside className="chat-conversations">

        <div className="chat-sidebar-heading">
          <div>
            <span className="chat-eyebrow">YOUR WORKSPACE</span>
            <h2>Conversations</h2>
          </div>

          <button
            type="button"
            className="chat-new-button"
            onClick={handleNewConversation}
            title="New conversation"
          >
            <Plus size={18} />
          </button>
        </div>

        <button
          type="button"
          className="chat-create-button"
          onClick={handleNewConversation}
        >
          <Plus size={17} />
          New conversation
        </button>

        {/* CONVERSATION SEARCH */}
        <form className="conversation-search" onSubmit={handleConversationSearch}>
          <div className="conversation-search-input">
            <Search size={17} />
            <input
              type="search"
              value={searchQuery}
              onChange={(event) => {
                setSearchQuery(event.target.value)
                setSearchError('')
                setHasSearched(false)
              }}
              placeholder="Search conversations..."
              maxLength={500}
              aria-label="Search conversations"
            />
            {(searchQuery || searchRole !== 'all' || searchStartDate || searchEndDate) && (
              <button
                type="button"
                onClick={handleClearSearch}
                aria-label="Clear search and filters"
                title="Clear search and filters"
              >
                ×
              </button>
            )}
          </div>

          <div className="conversation-search-filters">
            <label className="conversation-search-filter">
              <span>Message role</span>
              <select
                value={searchRole}
                onChange={(event) => {
                  setSearchRole(event.target.value)
                  setSearchError('')
                  setHasSearched(false)
                }}
                aria-label="Filter by message role"
              >
                <option value="all">All messages</option>
                <option value="user">User</option>
                <option value="assistant">Assistant</option>
              </select>
            </label>

            <label className="conversation-search-filter">
              <span>From date</span>
              <input
                type="date"
                value={searchStartDate}
                onChange={(event) => {
                  setSearchStartDate(event.target.value)
                  setSearchError('')
                  setHasSearched(false)
                }}
                aria-label="Search from date"
              />
            </label>

            <label className="conversation-search-filter">
              <span>To date</span>
              <input
                type="date"
                value={searchEndDate}
                onChange={(event) => {
                  setSearchEndDate(event.target.value)
                  setSearchError('')
                  setHasSearched(false)
                }}
                min={searchStartDate || undefined}
                aria-label="Search to date"
              />
            </label>
          </div>

          <button
            type="submit"
            className="conversation-search-submit"
            disabled={searchLoading || searchQuery.trim().length < 2}
          >
            {searchLoading ? (
              <LoaderCircle className="spin" size={16} />
            ) : (
              'Search'
            )}
          </button>
        </form>

        {searchError && (
          <div className="conversation-search-error" role="alert">
            {searchError}
          </div>
        )}

        {searchLoading && (
          <div className="conversation-search-state">
            <LoaderCircle className="spin" size={17} />
            Searching conversations...
          </div>
        )}

        {hasSearched && !searchLoading && (
          <div className="conversation-search-results">
            <div className="conversation-search-results-heading">
              SEARCH RESULTS ({searchPagination.total_results})
              <button type="button" onClick={handleClearSearch}>Clear</button>
            </div>

            {searchResults.length === 0 ? (
              <div className="conversation-search-empty">
                No matching messages found.
              </div>
            ) : (
              searchResults.map((result, index) => (
                <button
                  type="button"
                  key={`${result.message_id ?? result.conversation_id}-${index}`}
                  className="conversation-search-result"
                  onClick={() => handleSearchResultClick(result)}
                >
                  <MessageCircle size={16} />
                  <span className="conversation-search-result-text">
                    <strong>
                      {result.conversation_title || 'Untitled conversation'}
                    </strong>
                    <small>
                      {String(result.content || '').slice(0, 110)}
                      {String(result.content || '').length > 110 ? '...' : ''}
                    </small>
                    <small className="conversation-search-result-role">
                      {result.role === 'assistant' ? 'MiraiDesk AI' : 'You'}
                    </small>
                  </span>
                </button>
              ))
            )}

            {searchPagination.total_pages > 1 && (
              <div className="conversation-search-pagination">
                <button
                  type="button"
                  onClick={() =>
                    handleSearchPageChange(searchPagination.page - 1)
                  }
                  disabled={
                    searchLoading ||
                    !searchPagination.has_previous
                  }
                >
                  Previous
                </button>

                <span>
                  Page {searchPagination.page} of{' '}
                  {searchPagination.total_pages}
                </span>

                <button
                  type="button"
                  onClick={() =>
                    handleSearchPageChange(searchPagination.page + 1)
                  }
                  disabled={
                    searchLoading ||
                    !searchPagination.has_next
                  }
                >
                  Next
                </button>
              </div>
            )}
          </div>
        )}

        <div className="conversation-list">

          {loadingConversations ? (
            <div className="chat-list-state">
              <LoaderCircle className="spin" size={20} />
              Loading conversations...
            </div>
          ) : conversations.length === 0 ? (
            <div className="chat-list-state">
              <MessageCircle size={24} />
              <p>No conversations yet.</p>
              <span>Start a new conversation.</span>
            </div>
          ) : (
            conversations.map((conversation) => (
              <button
                type="button"
                key={conversation.id}
                className={`conversation-item ${
                  selectedConversation?.id === conversation.id
                    ? 'selected'
                    : ''
                }`}
                onClick={() => {
                  setSelectedConversation(conversation)
                  setError('')
                }}
              >
                <MessageCircle size={17} />

                <span className="conversation-item-text">
                  <strong>{conversation.title}</strong>
                  <small>
                    {new Date(conversation.updated_at).toLocaleDateString()}
                  </small>
                </span>
              </button>
            ))
          )}

        </div>
      </aside>

      {/* MAIN CHAT AREA */}

      <div className="chat-main">

        <header className="chat-header">

          <div className="chat-header-icon">
            <Bot size={23} />
          </div>

          <div>
            <h2>MiraiDesk AI Assistant</h2>
            <p>
              <span className="chat-online-dot" />
              Your intelligent workspace assistant
            </p>
          </div>

        </header>

        {/* ERROR MESSAGE */}

        {error && (
          <div className="chat-error" role="alert">
            <AlertCircle size={17} />
            <span>{error}</span>

            <button
              type="button"
              onClick={() => setError('')}
            >
              Dismiss
            </button>
          </div>
        )}

        {/* MESSAGES */}

        <div className="chat-messages">

          {!selectedConversation ? (
            <div className="chat-welcome">

              <div className="chat-welcome-icon">
                <Sparkles size={32} />
              </div>

              <h2>Welcome to MiraiDesk AI</h2>

              <p>
                Your intelligent assistant is ready. Start a new
                conversation to begin.
              </p>

              <button
                type="button"
                className="chat-start-button"
                onClick={handleNewConversation}
              >
                <Plus size={17} />
                Start a conversation
              </button>

            </div>
          ) : loadingMessages ? (
            <div className="chat-loading">
              <LoaderCircle className="spin" size={24} />
              Loading messages...
            </div>
          ) : messages.length === 0 ? (
            <div className="chat-welcome">

              <div className="chat-welcome-icon">
                <Bot size={32} />
              </div>

              <h2>How can I help you?</h2>
              <p>Send your first message to MiraiDesk AI.</p>

            </div>
          ) : (
            messages.map((message, index) => (
              <div
                key={message.id ?? `${message.role}-${index}`}
                className={`chat-message ${
                  message.role === 'user'
                    ? 'user-message'
                    : 'assistant-message'
                }`}
              >

                <div className="message-avatar">
                  {message.role === 'user' ? (
                    <UserRound size={18} />
                  ) : (
                    <Bot size={18} />
                  )}
                </div>

                <div className="message-content">

                  <div className="message-meta">
                    <strong>
                      {message.role === 'user'
                        ? 'You'
                        : 'MiraiDesk AI'}
                    </strong>

                    <span>
                      {formatTime(message.created_at)}
                    </span>
                  </div>

                  <div className="message-bubble">
                    {message.role === 'assistant' ? (
                      <MarkdownContent content={message.content} />
                    ) : (
                      message.content
                    )}
                  </div>

                  {/* RESPONSE FEEDBACK */}

                  {message.role === 'assistant' && message.id != null && (
                    <div className="response-feedback">

                      <span className="feedback-label">
                        Was this response helpful?
                      </span>

                      <div className="feedback-actions">

                        <button
                          type="button"
                          className={`feedback-button ${
                            feedback[message.id] === 'helpful'
                              ? 'feedback-selected'
                              : ''
                          }`}
                          onClick={() =>
                            handleFeedback(message.id, 'helpful')
                          }
                          disabled={Boolean(feedbackLoading[message.id])}
                          aria-label="Mark response as helpful"
                          aria-pressed={
                            feedback[message.id] === 'helpful'
                          }
                          title="Helpful"
                        >
                          {feedbackLoading[message.id] &&
                          feedback[message.id] !== 'helpful' ? (
                            <LoaderCircle className="spin" size={16} />
                          ) : (
                            <ThumbsUp size={16} />
                          )}
                          <span>Helpful</span>
                        </button>

                        <button
                          type="button"
                          className={`feedback-button ${
                            feedback[message.id] === 'not_helpful'
                              ? 'feedback-selected'
                              : ''
                          }`}
                          onClick={() =>
                            handleFeedback(message.id, 'not_helpful')
                          }
                          disabled={Boolean(feedbackLoading[message.id])}
                          aria-label="Mark response as not helpful"
                          aria-pressed={
                            feedback[message.id] === 'not_helpful'
                          }
                          title="Not helpful"
                        >
                          <ThumbsDown size={16} />
                          <span>Not helpful</span>
                        </button>

                      </div>

                      {feedback[message.id] && (
                        <span className="feedback-success">
                          Feedback saved. Thank you!
                        </span>
                      )}

                      {feedbackErrors[message.id] && (
                        <span
                          className="feedback-error"
                          role="alert"
                        >
                          {feedbackErrors[message.id]}
                        </span>
                      )}

                    </div>
                  )}

                </div>
              </div>
            ))
          )}

          {/* TYPING INDICATOR */}

          {sending && (
            <div className="chat-message assistant-message">

              <div className="message-avatar">
                <Bot size={18} />
              </div>

              <div className="message-content">

                <div className="message-meta">
                  <strong>MiraiDesk AI</strong>
                </div>

                <div className="message-bubble typing-indicator">
                  <span />
                  <span />
                  <span />
                </div>

              </div>
            </div>
          )}

          <div ref={messagesEndRef} />

        </div>

        {/* CHAT INPUT */}

        <form
          className="chat-input-area"
          onSubmit={handleSendMessage}
        >

          <textarea
            value={input}
            onChange={(event) => setInput(event.target.value)}
            placeholder={
              selectedConversation
                ? 'Message MiraiDesk AI...'
                : 'Start a conversation first...'
            }
            disabled={!selectedConversation || sending}
            rows={1}
            onKeyDown={(event) => {
              if (
                event.key === 'Enter' &&
                !event.shiftKey
              ) {
                event.preventDefault()
                event.currentTarget.form?.requestSubmit()
              }
            }}
          />

          <button
            type="submit"
            className="chat-send-button"
            disabled={
              !selectedConversation ||
              !input.trim() ||
              sending
            }
            aria-label="Send message"
          >
            {sending ? (
              <LoaderCircle className="spin" size={19} />
            ) : (
              <Send size={19} />
            )}
          </button>

          <p>Press Enter to send · Shift + Enter for a new line</p>

        </form>

      </div>
    </section>
  )
}

export default Chat
