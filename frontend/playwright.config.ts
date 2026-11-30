import { defineConfig, devices } from '@playwright/test'
import { existsSync } from 'node:fs'
import path from 'node:path'

// Reuse an installed browser on Windows; do not download one during a test run.
const programFiles = process.env.ProgramFiles || 'C:\\Program Files'
const programFilesX86 = process.env['ProgramFiles(x86)'] || 'C:\\Program Files (x86)'
const systemBrowser = process.platform === 'win32' ? [
  path.join(programFiles, 'Google', 'Chrome', 'Application', 'chrome.exe'),
  path.join(programFilesX86, 'Google', 'Chrome', 'Application', 'chrome.exe'),
  ...(process.env.LOCALAPPDATA ? [path.join(process.env.LOCALAPPDATA, 'Google', 'Chrome', 'Application', 'chrome.exe')] : []),
  path.join(programFilesX86, 'Microsoft', 'Edge', 'Application', 'msedge.exe'),
  path.join(programFiles, 'Microsoft', 'Edge', 'Application', 'msedge.exe'),
].find(candidate => existsSync(candidate)) : undefined
const browserExecutable = process.env.ORGDIFF_CHROME_PATH || systemBrowser

export default defineConfig({
  testDir: './e2e', fullyParallel: false, workers: 1, timeout: 60000,
  expect: { timeout: 15000 }, reporter: [['list'], ['html', { open: 'never' }]],
  use: { baseURL: process.env.ORGDIFF_UI_URL || 'http://127.0.0.1:5173', trace: 'retain-on-failure', screenshot: 'only-on-failure', ...devices['Desktop Chrome'], viewport: { width: 1440, height: 900 }, launchOptions: browserExecutable ? { executablePath: browserExecutable } : undefined },
  webServer: process.env.ORGDIFF_UI_URL ? undefined : { command: 'node node_modules/vite/bin/vite.js --host 127.0.0.1', url: 'http://127.0.0.1:5173', reuseExistingServer: true },
})
