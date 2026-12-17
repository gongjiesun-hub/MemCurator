/** Configuration helpers for the DSH MemCurator adapter (plain values or volatile refs). */

export const SETTINGS_NAMESPACE = 'dsh-memcurator'

function unwrap(field) {
  if (field !== null && typeof field === 'object' && typeof field.get === 'function') {
    const value = field.get()
    return value === null ? undefined : value
  }
  return field
}

function envString(name) {
  const value = process.env[name]
  return typeof value === 'string' && value.trim() !== '' ? value.trim() : undefined
}

function str(value, fallback) {
  const unwrapped = unwrap(value)
  return typeof unwrapped === 'string' && unwrapped.trim() !== '' ? unwrapped.trim() : fallback
}

function bool(value, fallback) {
  const unwrapped = unwrap(value)
  if (typeof unwrapped === 'boolean') return unwrapped
  if (unwrapped === 'true') return true
  if (unwrapped === 'false') return false
  return fallback
}

function num(value, fallback, min, max) {
  const unwrapped = unwrap(value)
  const parsed = typeof unwrapped === 'number' ? unwrapped : Number.parseInt(String(unwrapped ?? ''), 10)
  if (!Number.isFinite(parsed)) return fallback
  return Math.min(max, Math.max(min, Math.round(parsed)))
}

export function resolveConfig(input = {}) {
  const raw = input !== null && typeof input === 'object' && !Array.isArray(input) ? input : {}
  return {
    baseUrl: str(raw.baseUrl ?? envString('MEMCURATOR_BASE_URL'), 'http://127.0.0.1:8000').replace(/\/+$/, ''),
    apiKey: str(raw.apiKey ?? envString('MEMCURATOR_API_KEY'), 'change_me'),
    defaultUserId: str(raw.defaultUserId ?? envString('MEMCURATOR_USER_ID'), 'dsh-user'),
    defaultSessionId: str(raw.defaultSessionId ?? envString('MEMCURATOR_SESSION_ID'), 'dsh-session'),
    scenario: str(raw.scenario ?? envString('MEMCURATOR_SCENARIO'), 'chat'),
    timeoutMs: num(raw.timeoutMs, 15000, 500, 120000),
    announceToAgent: bool(raw.announceToAgent, true),
    enabled: bool(raw.enabled, true),
  }
}
