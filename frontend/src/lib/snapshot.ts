import type { Side, Snapshot } from '../types'

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function invalid(field: string): never {
  throw new Error(`Некорректная структура JSON: проверьте поле «${field}». Данные остаются в редакторе.`)
}

function strings(value: unknown): boolean {
  return Array.isArray(value) && value.every(item => typeof item === 'string')
}

function references(value: unknown): boolean {
  return Array.isArray(value) && value.every(item => isRecord(item) &&
    ['block_id', 'document_id', 'document_name', 'location', 'quote'].every(key => typeof item[key] === 'string'))
}

function entities(value: unknown, field: string): Record<string, unknown>[] {
  if (!Array.isArray(value) || !value.every(isRecord)) invalid(field)
  return value
}

function fields(row: Record<string, unknown>, names: string[], nullable: string[], field: string) {
  for (const key of names) if (typeof row[key] !== 'string') invalid(`${field}.${key}`)
  for (const key of nullable) if (row[key] !== null && typeof row[key] !== 'string') invalid(`${field}.${key}`)
  if (!references(row.source_references)) invalid(`${field}.source_references`)
}

/** Check only the shape needed to render the editor; the API validates all domain invariants. */
export function parseSnapshotDraft(text: string, expectedSide: Side): Snapshot {
  let value: unknown
  try { value = JSON.parse(text) } catch { throw new Error('JSON содержит синтаксическую ошибку. Проверьте скобки, запятые и кавычки.') }
  if (!isRecord(value)) invalid('OrganizationSnapshot')
  if (value.side !== expectedSide) invalid('side — нельзя менять сторону структуры')
  if (!['partial', 'complete'].includes(String(value.coverage))) invalid('coverage')
  if (typeof value.extraction_method !== 'string') invalid('extraction_method')
  if (!strings(value.warnings)) invalid('warnings')
  for (const [index, row] of entities(value.departments, 'departments').entries()) {
    fields(row, ['id', 'name', 'description'], ['parent_department_id'], `departments[${index}]`)
  }
  for (const [index, row] of entities(value.positions, 'positions').entries()) {
    fields(row, ['id', 'title', 'department_id'], ['reports_to_position_id'], `positions[${index}]`)
    if (!strings(row.responsibility_ids)) invalid(`positions[${index}].responsibility_ids`)
  }
  for (const [index, row] of entities(value.responsibilities, 'responsibilities').entries()) {
    fields(row, ['id', 'title', 'description'], [], `responsibilities[${index}]`)
    if (!strings(row.assigned_position_ids)) invalid(`responsibilities[${index}].assigned_position_ids`)
    if (!['unspecified', 'shared', 'exclusive'].includes(String(row.ownership))) invalid(`responsibilities[${index}].ownership`)
  }
  entities(value.reporting_relationships, 'reporting_relationships')
  return value as unknown as Snapshot
}
