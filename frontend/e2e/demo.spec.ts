import { expect, test } from '@playwright/test'
import { readFile } from 'node:fs/promises'

test('built-in demo loads real inputs, extracts both versions and exports a TF-IDF report', async ({ page, request }) => {
  let projectId: string | undefined
  let releaseDocuments = () => {}
  const documentsGate = new Promise<void>(resolve => { releaseDocuments = resolve })
  let holdInitialDocuments = true
  // Delay a real API response to exercise loading; the document contents are not mocked.
  await page.route('**/api/projects/*/documents', async route => {
    if (route.request().method() !== 'GET' || !holdInitialDocuments) return route.continue()
    holdInitialDocuments = false
    const response = await route.fetch()
    await documentsGate
    await route.fulfill({ response })
  })
  try {
    await page.goto('/')
    const demoResponse = page.waitForResponse(response => response.url().endsWith('/api/projects/demo') && response.request().method() === 'POST')
    await page.getByRole('button', { name: 'Открыть демо', exact: true }).click()
    const created = await demoResponse
    expect(created.ok()).toBe(true)
    projectId = (await created.json()).id as string
    await expect(page).toHaveURL(new RegExp(`#project/${projectId}/documents$`))
    await expect(page.getByText('Загружаем данные проекта…')).toBeVisible()
    expect(await page.locator('input[type=file]').count()).toBe(0)
    await page.screenshot({ path: test.info().outputPath('demo-documents-loading.png'), animations: 'disabled' })
    releaseDocuments()
    await expect(page.getByText('sever_before.json', { exact: true })).toBeVisible()
    await expect(page.getByText('sever_after.json', { exact: true })).toBeVisible()
    await expect(page.getByText('Структура извлечена', { exact: true })).toHaveCount(0)
    await expect(page.getByRole('button', { name: 'Анализировать', exact: true })).toBeDisabled()
    await page.getByRole('button', { name: 'Извлечь структуру', exact: true }).first().click()
    await expect(page.getByText('Структура извлечена', { exact: true })).toHaveCount(1)
    await page.getByRole('button', { name: 'Извлечь структуру', exact: true }).click()
    await expect(page.getByText('Структура извлечена', { exact: true })).toHaveCount(2)
    await page.getByLabel('Метод сопоставления').selectOption('tfidf')
    await page.getByRole('button', { name: 'Анализировать', exact: true }).click()
    await expect(page.locator('.finding-row').first()).toBeVisible()
    await page.locator('.finding-row').first().click()
    await page.getByRole('button', { name: /^Открыть источник/ }).first().click()
    await expect(page.getByText('Фрагмент найден в документе', { exact: true })).toBeVisible()
    await page.getByRole('button', { name: 'Закрыть', exact: true }).last().click()
    await page.getByRole('button', { name: 'Закрыть', exact: true }).click()
    await page.getByRole('navigation', { name: 'Разделы проекта' }).getByRole('link', { name: 'Экспорт', exact: true }).click()
    const downloadPromise = page.waitForEvent('download')
    await page.getByRole('link', { name: 'Скачать JSON' }).click()
    const reportPath = await (await downloadPromise).path()
    const report = JSON.parse(await readFile(reportPath!, 'utf8'))
    expect(report.findings.length).toBeGreaterThan(0)
    expect(report.findings.every((finding: { matching_method: string }) => finding.matching_method === 'tfidf')).toBe(true)
    await page.setViewportSize({ width: 390, height: 844 })
    await page.goto('/#settings')
    await expect(page.getByRole('link', { name: /Лицензия AGPL-3.0-only/ })).toBeVisible()
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    await page.screenshot({ path: test.info().outputPath('settings-mobile.png'), fullPage: true, animations: 'disabled' })
    // A controlled request failure must not become an empty/search-miss claim.
    await page.route('**/api/projects', route => route.fulfill({ status: 503, json: { detail: 'Backend временно недоступен' } }))
    await page.goto('about:blank')
    await page.goto('/#dashboard')
    await expect(page.getByRole('alert')).toContainText('Backend временно недоступен')
    await expect(page.getByRole('heading', { name: 'Проектов не найдено' })).toHaveCount(0)
    await expect(page.getByRole('heading', { name: 'Начните с двух версий структуры' })).toHaveCount(0)
    await page.screenshot({ path: test.info().outputPath('dashboard-error-mobile.png'), fullPage: true, animations: 'disabled' })
  } finally {
    releaseDocuments()
    if (projectId) await request.delete(`/api/projects/${projectId}`)
  }
})
