import { describe, expect, it } from 'vitest'
import { hasCurrentAnalysis } from './analysis-state'
import type { Job } from '../types'
const job: Job = { id: 'job', project_id: 'project', kind: 'analyze', side: null, method: 'tfidf', status: 'completed', stage: 'Готово', progress: 100, error: null, created_at: '2026-11-03T10:00:00+05:00', updated_at: '2026-11-03T10:01:00+05:00' }
describe('completed report freshness', () => {
  it('permits a completed current analysis even with zero findings', () => { expect(hasCurrentAnalysis(job, '2026-11-03T10:00:59+05:00', true)).toBe(true) })
  it('does not present historical success as current after an input edit', () => { expect(hasCurrentAnalysis(job, '2026-11-03T10:02:00+05:00', true)).toBe(false) })
  it('requires both current snapshots and a completed analysis', () => { expect(hasCurrentAnalysis(job, job.updated_at, false)).toBe(false); expect(hasCurrentAnalysis({ ...job, kind: 'extract' }, job.updated_at, true)).toBe(false); expect(hasCurrentAnalysis({ ...job, status: 'failed' }, job.updated_at, true)).toBe(false) })
})
