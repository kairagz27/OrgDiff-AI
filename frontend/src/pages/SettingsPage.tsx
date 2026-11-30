import { useQuery } from '@tanstack/react-query'
import { Activity, CircleCheck, CircleOff, Cpu, Loader2, RefreshCw, Server, ShieldCheck, Terminal } from 'lucide-react'
import type { LLMHealth } from '../types'
import { api } from '../lib/api'
import { Button } from '../components/ui/button'
import { ErrorMessage } from '../components/shared'

export function SettingsPage({ health, healthError, onCheck, checking }: { health?: LLMHealth; healthError: unknown; onCheck: () => void; checking: boolean }) {
  const settings = useQuery({ queryKey: ['settings'], queryFn: api.settings })
  const available = health?.available && health.model_available !== false
  const pending = checking && !health && !healthError
  return <div className="page settings-page"><div className="page-heading"><div><p className="eyebrow">LOCAL-FIRST AI</p><h1>Настройки локальной модели</h1><p className="page-description">Подключение, доступность и параметры анализа.</p></div><Button variant="secondary" onClick={onCheck} disabled={checking}><RefreshCw size={16} className={checking ? 'spin' : ''} />Проверить подключение</Button></div>
    <ErrorMessage error={healthError} retry={onCheck} /><section className="surface model-card"><div className="model-card-icon"><Cpu size={27} strokeWidth={1.4} /></div><div className="model-card-main"><h2>{health?.model || 'Qwen3-8B'}</h2><p>Локальная языковая модель · {health?.provider || 'Проверка провайдера'}</p></div><span className={`status-badge ${pending ? 'slate' : available ? 'green' : 'amber'}`} role="status">{pending ? <Loader2 size={14} className="spin" /> : available ? <CircleCheck size={14} /> : <CircleOff size={14} />}{pending ? 'Проверка подключения…' : available ? 'Доступна' : 'Нет соединения'}</span></section>
    {(health?.detail || health?.message) && <div className={`notice ${available ? 'notice-neutral' : 'notice-warning'}`}><Activity size={18} /><p>{health?.detail || health?.message}</p></div>}
    <section className="surface settings-section"><h2><Server size={19} />Конфигурация приложения</h2><ErrorMessage error={settings.error} /><dl className="settings-list">{Object.entries(settings.data || {}).map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{typeof value === 'object' ? JSON.stringify(value) : String(value)}</dd></div>)}{health?.latency_ms != null && <div><dt>Последняя проверка модели</dt><dd>{Math.round(health.latency_ms)} мс</dd></div>}</dl><div className="notice notice-neutral"><Terminal size={17} /><div><strong>Изменение параметров</strong><p>Настройте LLM_PROVIDER, LLM_BASE_URL, LLM_MODEL и лимиты в локальном .env, затем перезапустите backend. Документы разрешено отправлять только локальному inference-серверу.</p></div></div></section>
    <section className="privacy-panel"><ShieldCheck size={25} strokeWidth={1.4} /><div><h3>Ваши данные остаются у вас</h3><p>Нет облачных LLM API и скрытой телеметрии. Интерфейс, база данных, документы и модель работают локально. Приложение предназначено для аналитической поддержки; выводы требуют проверки человеком.</p></div></section>
    <p className="license-note">© 2026 OrgDiff AI contributors · <a href="https://github.com/kairagz27/OrgDiff-AI/blob/main/LICENSE" target="_blank" rel="noreferrer" aria-label="Лицензия AGPL-3.0-only (откроется в новой вкладке)">AGPL-3.0-only</a> · Без гарантий.</p>
  </div>
}
