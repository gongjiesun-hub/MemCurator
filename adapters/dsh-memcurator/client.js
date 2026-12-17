/** Minimal HTTP client for the MemCurator /v1/add and /v1/search API. */

export class MemCuratorApiError extends Error {
  constructor(message, status, detail, method, path) {
    super(message)
    this.name = 'MemCuratorApiError'
    this.status = status
    this.detail = detail
    this.method = method
    this.path = path
  }
}

export class MemCuratorTimeoutError extends Error {
  constructor(timeoutMs) {
    super(`memcurator request timed out after ${timeoutMs} ms`)
    this.name = 'MemCuratorTimeoutError'
    this.timeoutMs = timeoutMs
  }
}

function stripUndefined(value) {
  const out = {}
  for (const [key, item] of Object.entries(value)) {
    if (item !== undefined && item !== null) out[key] = item
  }
  return out
}

export class MemCuratorClient {
  constructor(config) {
    this.config = config
  }

  get baseUrl() {
    return String(this.config().baseUrl ?? '').replace(/\/+$/, '')
  }

  headers() {
    const cfg = this.config()
    const headers = { 'Content-Type': 'application/json' }
    if (cfg.apiKey) headers.Authorization = `Bearer ${cfg.apiKey}`
    return headers
  }

  async request(method, path, body) {
    const cfg = this.config()
    const timeoutMs = cfg.timeoutMs ?? 15000
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), timeoutMs)
    let response
    try {
      response = await fetch(`${this.baseUrl}${path}`, {
        method,
        headers: this.headers(),
        body: body === undefined ? undefined : JSON.stringify(body),
        signal: controller.signal,
      })
    } catch (error) {
      if (error instanceof Error && error.name === 'AbortError') {
        throw new MemCuratorTimeoutError(timeoutMs)
      }
      throw new MemCuratorApiError(
        `memcurator request failed: ${error instanceof Error ? error.message : String(error)}`,
        undefined,
        undefined,
        method,
        path,
      )
    } finally {
      clearTimeout(timer)
    }

    const text = await response.text().catch(() => '')
    let payload
    try {
      payload = text === '' ? null : JSON.parse(text)
    } catch {
      payload = text
    }
    if (!response.ok) {
      const detail = payload && typeof payload === 'object' && 'detail' in payload ? payload.detail : payload
      const snippet = typeof detail === 'string' ? detail : JSON.stringify(detail ?? text ?? '')
      throw new MemCuratorApiError(
        `memcurator ${method} ${path} -> ${response.status}${snippet ? `: ${snippet}` : ''}`,
        response.status,
        detail,
        method,
        path,
      )
    }
    return payload
  }

  async search(options) {
    const recall_options = stripUndefined({
      multi_hop: options.multi_hop,
      budget_tokens: options.budget_tokens,
      abstain_policy: options.abstain_policy,
    })
    const body = stripUndefined({
      query: options.query,
      user_id: options.user_id,
      session_id: options.session_id,
      scenario: options.scenario,
      top_k: options.top_k,
      options: options.options,
      recall_options: Object.keys(recall_options).length > 0 ? recall_options : undefined,
    })
    return this.request('POST', '/v1/search', body)
  }

  async add(options) {
    const add_options = stripUndefined({
      flush: options.flush,
      sensitivity: options.sensitivity,
    })
    const body = stripUndefined({
      request_id: options.request_id,
      user_id: options.user_id,
      session_id: options.session_id,
      scenario: options.scenario,
      messages: options.messages,
      feedback: options.feedback,
      add_options: Object.keys(add_options).length > 0 ? add_options : undefined,
    })
    return this.request('POST', '/v1/add', body)
  }

  async status() {
    try {
      const ready = await this.request('GET', '/readyz')
      return { reachable: true, ready: true, status: String(ready?.status ?? 'ready') }
    } catch (readyError) {
      try {
        const health = await this.request('GET', '/healthz')
        return { reachable: true, ready: false, status: String(health?.status ?? 'ok') }
      } catch (healthError) {
        return {
          reachable: false,
          ready: false,
          status: 'unreachable',
          error: healthError instanceof Error ? healthError.message : String(healthError || readyError),
        }
      }
    }
  }
}
