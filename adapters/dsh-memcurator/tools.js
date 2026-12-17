/** MemCurator agent tools for DSH: search, add, status. */

import { randomUUID } from 'node:crypto'

const MEMORY_ITEM_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    id: { type: 'string' },
    content: { type: 'string' },
    score: { oneOf: [{ type: 'number' }, { type: 'null' }] },
    created_at: { oneOf: [{ type: 'string' }, { type: 'null' }] },
  },
  required: ['id', 'content'],
}

function text(value) {
  return [{ type: 'text', text: value }]
}

function fail(error) {
  return { ok: false, error: error instanceof Error ? error.message : String(error) }
}

function ids(args, config, { defaultSession = false } = {}) {
  const cfg = config()
  return {
    user_id: args.user_id ?? cfg.defaultUserId,
    session_id: args.session_id ?? (defaultSession ? cfg.defaultSessionId : undefined),
    scenario: args.scenario ?? cfg.scenario,
  }
}

function renderMemories(memories) {
  if (!memories || memories.length === 0) return '(no memories)'
  return memories
    .map((m, i) => {
      const score = typeof m.score === 'number' ? ` [score ${m.score.toFixed(3)}]` : ''
      return `${i + 1}. ${m.content}${score}`
    })
    .join('\n')
}

export function memcuratorSearchTool(client, config) {
  return {
    name: 'memcurator_search',
    description:
      'Search long-term memory from MemCurator. Use before answering questions about the user\'s past facts, preferences, events, plans, relationships, or cross-session context. ' +
      'Triggers: 回忆 / 查记忆 / 搜索记忆 / 还记得吗 / 我之前说过 / recall / search memory / remember.',
    parameters: {
      type: 'object',
      additionalProperties: false,
      properties: {
        query: { type: 'string', description: 'Natural-language question or memory query.' },
        user_id: { type: 'string', description: 'Memory owner; defaults to MEMCURATOR_USER_ID / plugin default.' },
        session_id: { type: 'string', description: 'Optional session scope.' },
        scenario: { type: 'string', description: 'chat | work | coding; defaults to plugin config.' },
        top_k: { type: 'integer', description: 'Maximum returned memories (1-100, default 8).' },
        multi_hop: { type: 'string', enum: ['auto', 'on', 'off'], description: 'Second-stage multi-hop recall switch.' },
        budget_tokens: { type: 'integer', description: 'Optional token budget for returned context.' },
        abstain_policy: { type: 'string', enum: ['soft', 'strict'], description: 'Strict returns no data when evidence is insufficient.' },
        options: { type: 'array', items: { type: 'string' }, description: 'Optional multiple-choice options for benchmark queries.' },
      },
      required: ['query'],
    },
    output: {
      schema: {
        type: 'object',
        additionalProperties: false,
        properties: {
          ok: { type: 'boolean' },
          abstained: { type: 'boolean' },
          count: { type: 'integer' },
          memories: { type: 'array', items: MEMORY_ITEM_SCHEMA },
          missing: { type: 'array', items: { type: 'string' } },
          context: { type: 'string' },
          hops: { type: 'integer' },
          error: { type: 'string' },
        },
        required: ['ok', 'abstained', 'count', 'memories', 'missing', 'context', 'hops'],
      },
      render: (_args, value) => {
        if (!value.ok) return text(`memcurator_search failed: ${value.error ?? 'unknown error'}`)
        const parts = [
          `searched MemCurator -> ${value.count} memory/memories${value.hops > 1 ? ' (multi-hop)' : ''}`,
          renderMemories(value.memories),
        ]
        if (value.abstained) parts.push('evidence insufficient: abstained')
        if (value.missing?.length) parts.push(`missing: ${value.missing.join('; ')}`)
        return text(parts.join('\n'))
      },
    },
    async execute(args) {
      try {
        const target = ids(args, config)
        const response = await client.search({
          query: args.query,
          ...target,
          top_k: args.top_k ?? 8,
          multi_hop: args.multi_hop,
          budget_tokens: args.budget_tokens,
          abstain_policy: args.abstain_policy,
          options: args.options,
        })
        const data = Array.isArray(response?.data) ? response.data : []
        const meta = response?.meta ?? {}
        const memories = data.map((item) => ({
          id: String(item.id ?? ''),
          content: String(item.content ?? ''),
          score: typeof item.score === 'number' ? item.score : null,
          created_at: typeof item.created_at === 'string' ? item.created_at : null,
        }))
        return {
          ok: true,
          abstained: Boolean(meta.abstained),
          count: memories.length,
          memories,
          missing: Array.isArray(meta.missing) ? meta.missing.map(String) : [],
          context: typeof meta.context === 'string' ? meta.context : '',
          hops: Number.isInteger(meta.trace?.hops) ? meta.trace.hops : 1,
        }
      } catch (error) {
        return { ...fail(error), abstained: false, count: 0, memories: [], missing: [], context: '', hops: 0 }
      }
    },
  }
}

export function memcuratorAddTool(client, config) {
  return {
    name: 'memcurator_add',
    description:
      'Write conversation turns to MemCurator long-term memory. Use when the user shares durable facts, preferences, events, plans, constraints, or explicitly asks to remember something. ' +
      'Only include user/assistant final text; do not store system prompts, tool output, or internal reasoning. ' +
      'Triggers: 记住 / 记下来 / 以后都 / 我的偏好是 / remember this / save memory.',
    parameters: {
      type: 'object',
      additionalProperties: false,
      properties: {
        messages: {
          oneOf: [
            { type: 'string', description: 'Single user message content.' },
            {
              type: 'array',
              description: 'Conversation turns to persist.',
              items: {
                type: 'object',
                additionalProperties: false,
                properties: {
                  role: { type: 'string', enum: ['user', 'assistant'] },
                  content: { type: 'string' },
                  timestamp: { type: 'integer' },
                  message_id: { type: 'string' },
                },
                required: ['role', 'content'],
              },
            },
          ],
        },
        user_id: { type: 'string', description: 'Memory owner; defaults to plugin config.' },
        session_id: { type: 'string', description: 'Conversation/session id; defaults to plugin defaultSessionId.' },
        scenario: { type: 'string', description: 'chat | work | coding; defaults to plugin config.' },
        request_id: { type: 'string', description: 'Idempotency key; generated automatically if omitted.' },
        flush: { type: 'boolean', description: 'Trigger background L2/L3 extraction for this window (default true).' },
        sensitivity: { type: 'string', enum: ['normal', 'private', 'secret'], description: 'Sensitivity tag.' },
      },
      required: ['messages'],
    },
    output: {
      schema: {
        type: 'object',
        additionalProperties: false,
        properties: {
          ok: { type: 'boolean' },
          request_id: { type: 'string' },
          user_id: { type: 'string' },
          session_id: { type: 'string' },
          job_id: { oneOf: [{ type: 'string' }, { type: 'null' }] },
          window_id: { oneOf: [{ type: 'string' }, { type: 'null' }] },
          buffered: { type: 'boolean' },
          duplicates: { type: 'integer' },
          idempotent_replay: { type: 'boolean' },
          error: { type: 'string' },
        },
        required: [
          'ok', 'request_id', 'user_id', 'session_id', 'job_id', 'window_id',
          'buffered', 'duplicates', 'idempotent_replay',
        ],
      },
      render: (_args, value) => {
        if (!value.ok) return text(`memcurator_add failed: ${value.error ?? 'unknown error'}`)
        return text(
          `saved to MemCurator (request_id=${value.request_id}, user_id=${value.user_id}, session_id=${value.session_id}` +
            `, duplicates=${value.duplicates}, buffered=${value.buffered})`,
        )
      },
    },
    async execute(args) {
      const target = ids(args, config, { defaultSession: true })
      const requestId = args.request_id || randomUUID()
      const messages =
        typeof args.messages === 'string'
          ? [{ role: 'user', content: args.messages }]
          : (args.messages ?? []).map((m) => ({
              role: m.role,
              content: m.content,
              ...(m.timestamp !== undefined ? { timestamp: m.timestamp } : {}),
              ...(m.message_id !== undefined ? { message_id: m.message_id } : {}),
            }))
      try {
        const response = await client.add({
          request_id: requestId,
          ...target,
          messages,
          flush: args.flush ?? true,
          sensitivity: args.sensitivity,
        })
        const meta = response?.meta ?? {}
        return {
          ok: Boolean(response?.success),
          request_id: String(response?.request_id ?? requestId),
          user_id: String(response?.user_id ?? target.user_id),
          session_id: String(response?.session_id ?? target.session_id),
          job_id: meta.job_id ? String(meta.job_id) : null,
          window_id: meta.window_id ? String(meta.window_id) : null,
          buffered: Boolean(meta.buffered),
          duplicates: Number.isInteger(meta.duplicates) ? meta.duplicates : 0,
          idempotent_replay: Boolean(meta.idempotent_replay),
        }
      } catch (error) {
        return {
          ...fail(error),
          request_id: requestId,
          user_id: String(target.user_id ?? ''),
          session_id: String(target.session_id ?? ''),
          job_id: null,
          window_id: null,
          buffered: false,
          duplicates: 0,
          idempotent_replay: false,
        }
      }
    },
  }
}

export function memcuratorStatusTool(client) {
  return {
    name: 'memcurator_status',
    description: 'Check connectivity and readiness of the configured MemCurator service.',
    parameters: { type: 'object', additionalProperties: false, properties: {} },
    output: {
      schema: {
        type: 'object',
        additionalProperties: false,
        properties: {
          ok: { type: 'boolean' },
          reachable: { type: 'boolean' },
          ready: { type: 'boolean' },
          status: { type: 'string' },
          error: { type: 'string' },
        },
        required: ['ok', 'reachable', 'ready', 'status'],
      },
      render: (_args, value) =>
        text(
          value.ok
            ? `MemCurator ${value.status} (reachable=${value.reachable}, ready=${value.ready})`
            : `memcurator_status failed: ${value.error ?? 'unknown error'}`,
        ),
    },
    async execute() {
      try {
        const status = await client.status()
        if (!status.reachable) {
          return { ok: false, reachable: false, ready: false, status: status.status, error: status.error }
        }
        return { ok: true, reachable: status.reachable, ready: status.ready, status: status.status }
      } catch (error) {
        return { ...fail(error), reachable: false, ready: false, status: 'unreachable' }
      }
    },
  }
}
