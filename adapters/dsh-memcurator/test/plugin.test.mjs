import assert from 'node:assert/strict'
import { test } from 'node:test'

import { apply, MEMCURATOR_GUIDANCE } from '../index.js'
import { resolveConfig } from '../config.js'

function fakeContext() {
  const tools = []
  const sections = []
  const ctx = {
    tools: {
      register(tool) {
        tools.push(tool)
        return () => {}
      },
    },
    systemPrompt: {
      section(section) {
        sections.push(section)
        return () => {}
      },
    },
    effect(fn) {
      return fn()
    },
  }
  return { ctx, tools, sections }
}

test('apply registers memcurator tools and guidance', () => {
  const { ctx, tools, sections } = fakeContext()
  apply(ctx, { enabled: true, baseUrl: 'http://127.0.0.1:8000', apiKey: 'test-key' })
  assert.deepEqual(tools.map((t) => t.name), ['memcurator_search', 'memcurator_add', 'memcurator_status'])
  assert.equal(sections.length, 1)
  assert.equal(sections[0].name, 'plugin:dsh-memcurator')
  assert.equal(sections[0].text, MEMCURATOR_GUIDANCE)
})

test('config unwraps volatile refs and normalizes baseUrl', () => {
  const config = resolveConfig({
    baseUrl: { get: () => 'http://localhost:8000/' },
    apiKey: { get: () => 'secret' },
    timeoutMs: { get: () => 5000 },
    enabled: { get: () => true },
  })
  assert.equal(config.baseUrl, 'http://localhost:8000')
  assert.equal(config.apiKey, 'secret')
  assert.equal(config.timeoutMs, 5000)
  assert.equal(config.enabled, true)
})

test('search tool maps MemCurator response and abstain metadata', async () => {
  const { ctx, tools } = fakeContext()
  const originalFetch = globalThis.fetch
  globalThis.fetch = async (url, init) => {
    assert.equal(String(url), 'http://localhost:8000/v1/search')
    assert.equal(init.headers.Authorization, 'Bearer test-key')
    const body = JSON.parse(init.body)
    assert.equal(body.user_id, 'u_1')
    assert.equal(body.recall_options.multi_hop, 'auto')
    return new Response(
      JSON.stringify({
        data: [{ id: 'e1', content: '我家在青山镇', score: 0.8, created_at: '2026-01-01T00:00:00Z' }],
        meta: { abstained: false, missing: [], context: '<memory_context/>', trace: { hops: 2 } },
      }),
      { status: 200, headers: { 'content-type': 'application/json' } },
    )
  }
  try {
    apply(ctx, { baseUrl: 'http://localhost:8000', apiKey: 'test-key', defaultUserId: 'u_1' })
    const search = tools.find((t) => t.name === 'memcurator_search')
    const result = await search.execute({ query: '我家在哪？', multi_hop: 'auto' })
    assert.equal(result.ok, true)
    assert.equal(result.count, 1)
    assert.equal(result.memories[0].content, '我家在青山镇')
    assert.equal(result.hops, 2)
  } finally {
    globalThis.fetch = originalFetch
  }
})
