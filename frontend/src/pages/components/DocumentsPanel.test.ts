import { describe, expect, it } from 'vitest'
import { validateFile } from './DocumentsPanel'
describe('upload preflight', () => {
  it('accepts supported formats case-insensitively', () => { expect(validateFile(new File(['text'], 'ORGANIZATION.DOCX'))).toBeNull() })
  it('rejects unsupported files before uploading', () => { expect(validateFile(new File(['code'], 'organization.exe'))).toMatch(/PDF, DOCX/) })
  it('rejects an empty file with useful recovery text', () => { expect(validateFile(new File([], 'organization.pdf'))).toMatch(/Файл пуст/) })
  it('rejects files larger than backend upload limit', () => { const file = new File(['text'], 'organization.pdf'); Object.defineProperty(file, 'size', { value: 15 * 1024 * 1024 + 1 }); expect(validateFile(file)).toMatch(/15 МБ/) })
  it('uses the configured server limit instead of a hardcoded UI limit', () => { const file = new File(['text'], 'organization.pdf'); Object.defineProperty(file, 'size', { value: 3 * 1024 * 1024 }); expect(validateFile(file, 2)).toMatch(/2 МБ/); expect(validateFile(file, 4)).toBeNull(); expect(validateFile(file, null)).toBeNull() })
})
