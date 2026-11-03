import type { Category, ReviewStatus } from '../types'
export const categories: Record<Category, { label: string; short: string; tone: string }> = {
  TRANSFERRED_FUNCTION: { label: 'Передача функции', short: 'Передача', tone: 'blue' },
  REMOVED_FUNCTION: { label: 'Функция не найдена', short: 'Не найдена', tone: 'red' },
  DUPLICATED_FUNCTION: { label: 'Пересечение функций', short: 'Пересечение', tone: 'amber' },
  ADDED_FUNCTION: { label: 'Новая функция', short: 'Новая', tone: 'green' },
  RENAMED_ROLE: { label: 'Переименование роли', short: 'Переименование', tone: 'purple' },
  STRUCTURAL_CHANGE: { label: 'Изменение структуры', short: 'Структура', tone: 'slate' },
  POTENTIAL_CONFLICT: { label: 'Возможный конфликт', short: 'Конфликт', tone: 'red' },
  INSUFFICIENT_EVIDENCE: { label: 'Недостаточно данных', short: 'Неопределённость', tone: 'amber' },
}
export const reviewLabels: Record<ReviewStatus, string> = { pending: 'Не проверено', confirmed: 'Подтверждено', rejected: 'Отклонено', needs_review: 'Нужна проверка' }
export const riskLabels = { low: 'Низкий риск', medium: 'Средний риск', high: 'Высокий риск' }
export const confidenceLabels = { supported: 'Подтверждено источниками', tentative: 'Предварительный вывод', insufficient: 'Недостаточно доказательств' }
export function dateLabel(value: string) { return new Intl.DateTimeFormat('ru-RU', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }).format(new Date(value)) }
export function plural(value: number, one: string, few: string, many: string) { const mod = value % 100; return `${value} ${mod > 10 && mod < 20 ? many : value % 10 === 1 ? one : value % 10 >= 2 && value % 10 <= 4 ? few : many}` }
