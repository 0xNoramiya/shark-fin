// Demo data layer — lets the dashboard render fully on a static deploy with NO
// backend. Activated when VITE_DEMO_MODE === 'true' (see client.js).
//
// The dataset is GENERATED, not written here: backend/scripts/export_demo_data.py
// runs the seed content through app.pipeline.classify — the same function the
// live collectors use — and writes demo-data.json. Regenerate it after any
// change to the classifier or scorer.
//
// This file previously carried its own hand-written copy of the threats, with
// invented scores that the real scorer disagreed with on 13 of 20 rows, and
// shipped unmasked leaked emails despite a comment here claiming otherwise.
// Generating the data is what keeps this build honest: it is the only build a
// judge actually clicks.

import demoData from './demo-data.json'

const SEED = demoData.threats

function buildThreats() {
  const now = Date.now()
  return SEED.map((s, i) => {
    const iso = new Date(now - s.h * 3600_000).toISOString()
    return {
      id: `demo-${String(i + 1).padStart(2, '0')}-${(s.src + s.score).toLowerCase()}`,
      source_type: s.src,
      source_url: s.url,
      content_preview: s.preview,
      detected_entities: { entities: s.ents, count: s.ents.length },
      content_hash: `demo${String(i).padStart(2, '0')}${'0'.repeat(58)}`.slice(0, 64),
      risk_score: s.score,
      severity: s.sev,
      status: s.status,
      institution_tags: s.tags.length ? s.tags : null,
      created_at: iso,
      updated_at: iso,
      _isDemo: true,
    }
  })
}

const THREATS = buildThreats()
const SOURCE_TYPES = ['TELEGRAM', 'PASTE', 'GITHUB', 'GOOGLE_DORK']
const STATUSES = ['NEW', 'VERIFIED', 'MITIGATED', 'FALSE_POSITIVE']
const SEVERITIES = ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']

function listThreats(qs) {
  let items = THREATS.filter(t =>
    (!qs.get('severity') || t.severity === qs.get('severity')) &&
    (!qs.get('source_type') || t.source_type === qs.get('source_type')) &&
    (!qs.get('status') || t.status === qs.get('status')))
  const total = items.length
  const offset = parseInt(qs.get('offset') || '0', 10)
  const limit = parseInt(qs.get('limit') || '50', 10)
  items = items
    .slice()
    .sort((a, b) => new Date(b.created_at) - new Date(a.created_at))
    .slice(offset, offset + limit)
  return { items, total, limit, offset }
}

function statsSummary() {
  const count = (arr, key, val) => arr.filter(t => t[key] === val).length
  const by_severity = Object.fromEntries(SEVERITIES.map(s => [s, count(THREATS, 'severity', s)]))
  const by_source = Object.fromEntries(SOURCE_TYPES.map(s => [s, count(THREATS, 'source_type', s)]))
  const by_status = Object.fromEntries(STATUSES.map(s => [s, count(THREATS, 'status', s)]))
  const institutions = [...new Set(THREATS.flatMap(t => t.institution_tags || []))].sort()
  const entities = THREATS.reduce(
    (sum, t) => sum + (t.detected_entities?.count || 0), 0
  )
  return {
    total_threats: THREATS.length,
    by_severity, by_source, by_status,
    total_entities_detected: entities,
    institutions_mentioned: institutions,
    // Seeded demo rows carry no source publication time, so MTTD is reported
    // as unmeasurable here rather than fabricated.
    mttd: {
      measurable_threats: 0,
      unmeasurable_threats: THREATS.length,
      median_hours: null,
      p95_hours: null,
    },
  }
}

// Axios adapter: resolve known /api/v1 routes from demo data with a small delay
// so loading states still flash (feels live). Everything else 404s.
export function demoAdapter(config) {
  const url = (config.url || '').split('?')[0]
  const qs = new URLSearchParams((config.url || '').split('?')[1] || '')
  const method = (config.method || 'get').toLowerCase()
  let data, status = 200

  const detailMatch = url.match(/\/threats\/([^/]+)$/)
  const statusMatch = url.match(/\/threats\/([^/]+)\/status$/)

  if (method === 'patch' && statusMatch) {
    let body = {}
    try { body = JSON.parse(config.data || '{}') } catch { /* ignore */ }
    data = { id: statusMatch[1], status: body.status, updated_at: new Date().toISOString() }
  } else if (url.endsWith('/stats/summary')) {
    data = statsSummary()
  } else if (url.endsWith('/alerts/webhook/subscriptions')) {
    data = [
      { id: 'demo-wh-1', url: 'https://soc.bri.co.id/hooks/shark-fin', institution: 'BRI', min_severity: 'HIGH', active: true },
      { id: 'demo-wh-2', url: 'https://csirt-fintech.id/ingest', institution: 'AFTECH', min_severity: 'CRITICAL', active: true },
    ]
  } else if (statusMatch) {
    data = THREATS.find(t => t.id === statusMatch[1]) || null
  } else if (url.match(/\/threats\/[^/]+\/report$/)) {
    data = 'Laporan dihasilkan di sisi klien pada mode demo.'
  } else if (detailMatch && detailMatch[1] !== 'threats') {
    data = THREATS.find(t => t.id === detailMatch[1]) || null
    if (!data) status = 404
  } else if (url.endsWith('/threats')) {
    data = listThreats(qs)
  } else {
    data = { detail: 'demo' }; status = 404
  }

  return new Promise((resolve, reject) => {
    setTimeout(() => {
      const res = { data, status, statusText: status === 200 ? 'OK' : 'Error', headers: {}, config, request: {} }
      status >= 400 ? reject({ response: res, config, message: `Demo ${status}` }) : resolve(res)
    }, 180)
  })
}
