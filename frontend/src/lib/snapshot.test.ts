import { describe, expect, it } from 'vitest'
import { parseSnapshotDraft } from './snapshot'
import type { Snapshot } from '../types'

const snapshot: Snapshot = { side: 'before', departments: [], positions: [], responsibilities: [], reporting_relationships: [], coverage: 'partial', extraction_method: 'structured', warnings: [] }
describe('untrusted JSON snapshot editor', () => {
  it('preserves a complete renderable snapshot for server validation', () => { expect(parseSnapshotDraft(JSON.stringify(snapshot), 'before')).toEqual(snapshot) })
  it.each(['null', '[]', '{}', JSON.stringify({ ...snapshot, departments: [null] }), JSON.stringify({ ...snapshot, departments: [{ id: 'd1', name: 'Department' }] })])('rejects malformed editor shape instead of crashing the form: %s', text => { expect(() => parseSnapshotDraft(text, 'before')).toThrow(/Некорректная структура JSON/) })
  it('rejects changing before/after through JSON', () => { expect(() => parseSnapshotDraft(JSON.stringify(snapshot), 'after')).toThrow(/side/) })
  it('retains a useful syntax error', () => { expect(() => parseSnapshotDraft('{', 'before')).toThrow(/синтаксическую ошибку/) })
})
