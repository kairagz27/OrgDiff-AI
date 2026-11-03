import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ArrowDownToLine, ArrowLeftRight, BookOpenText, ChevronRight, CircleDot, FileSearch, FolderOpen, LayoutDashboard, Network, Plus, Settings2, ShieldCheck, Sparkles } from 'lucide-react'
import { api } from './lib/api'
import { Dashboard } from './pages/Dashboard'
import { ProjectWorkspace } from './pages/ProjectWorkspace'
import { SettingsPage } from './pages/SettingsPage'
import { Button } from './components/ui/button'
import { ErrorMessage } from './components/shared'

export type ProjectView = 'documents' | 'structure' | 'comparison' | 'findings' | 'export'
export function navigate(path: string) { window.location.hash = path }
function parseRoute() { const parts = window.location.hash.replace(/^#\/?/, '').split('/'); return { page: parts[0] || 'dashboard', projectId: parts[1], view: (parts[2] || 'documents') as ProjectView } }

export default function App() {
  const [route, setRoute] = useState(parseRoute)
  const [createOpen, setCreateOpen] = useState(false)
  useEffect(() => { const onHash = () => { setRoute(parseRoute()); window.scrollTo(0, 0); requestAnimationFrame(() => document.getElementById('main-content')?.focus({ preventScroll: true })) }; window.addEventListener('hashchange', onHash); return () => window.removeEventListener('hashchange', onHash) }, [])
  const health = useQuery({ queryKey: ['llm-health'], queryFn: api.health, refetchInterval: 30000, retry: false })
  const modelAvailable = health.data?.available && health.data.model_available !== false
  const isProject = route.page === 'project' && route.projectId
  const projects = useQuery({ queryKey: ['projects'], queryFn: api.projects })
  const currentProject = projects.data?.find(p => p.id === route.projectId)
  const views = [
    { key: 'documents', label: 'Документы', icon: FileSearch },
    { key: 'structure', label: 'Структура', icon: Network },
    { key: 'comparison', label: 'Сравнение', icon: ArrowLeftRight },
    { key: 'findings', label: 'Выводы', icon: BookOpenText },
    { key: 'export', label: 'Экспорт', icon: ArrowDownToLine },
  ] as const
  return <div className="app-shell">
    <a className="skip-link" href="#main-content" onClick={e => { e.preventDefault(); document.getElementById('main-content')?.focus() }}>Перейти к содержимому</a>
    <aside className="sidebar">
      <a className="brand" href="#dashboard" aria-label="OrgDiff AI — главная"><span className="brand-mark"><Network size={22} strokeWidth={1.6} /></span><span>OrgDiff <b>AI</b><small>ORGANIZATIONAL INTELLIGENCE</small></span></a>
      <Button className="sidebar-create" onClick={() => { setCreateOpen(true); if (route.page !== 'dashboard') navigate('dashboard') }}><Plus size={17} />Новый анализ</Button>
      <div className="nav-label">РАБОЧЕЕ ПРОСТРАНСТВО</div>
      <nav aria-label="Основная навигация" className="main-nav"><a href="#dashboard" className={route.page === 'dashboard' ? 'nav-link active' : 'nav-link'} aria-current={route.page === 'dashboard' ? 'page' : undefined}><LayoutDashboard size={18} />Обзор проектов{projects.data && <span className="nav-count">{projects.data.length}</span>}</a></nav>
      {isProject && <><div className="nav-label project-nav-label" title={currentProject?.name}>{currentProject?.name || 'ТЕКУЩИЙ ПРОЕКТ'}</div><nav aria-label="Навигация проекта" className="main-nav">{views.map(v => <a key={v.key} href={`#project/${route.projectId}/${v.key}`} className={route.view === v.key ? 'nav-link active' : 'nav-link'} aria-current={route.view === v.key ? 'page' : undefined}><v.icon size={18} />{v.label}</a>)}</nav></>}
      {!isProject && projects.data && projects.data.length > 0 && <><div className="nav-label">ПОСЛЕДНИЕ ПРОЕКТЫ</div><nav className="recent-projects" aria-label="Последние проекты">{projects.data.slice(0, 4).map(p => <a key={p.id} href={`#project/${p.id}/documents`}><FolderOpen size={15} /><span>{p.name}</span></a>)}</nav></>}
      <div className="sidebar-bottom"><a className={route.page === 'settings' ? 'nav-link active' : 'nav-link'} href="#settings"><Settings2 size={18} />Настройки AI</a><div className="privacy-note"><ShieldCheck size={17} /><div><strong>Локально и конфиденциально</strong><span>Документы остаются на вашем компьютере</span></div></div><div className="sidebar-foot">OrgDiff AI <span>v0.1 · Local workspace</span></div></div>
    </aside>
    <div className="main-shell">
      <header className="topbar"><div className="breadcrumb"><span>Рабочее пространство</span><ChevronRight size={14} /><strong>{route.page === 'settings' ? 'Настройки AI' : isProject ? currentProject?.name || 'Проект' : 'Обзор проектов'}</strong></div><a href="#settings" className={`model-pill ${modelAvailable ? 'online' : 'offline'}`}><CircleDot size={13} /><span>{health.isPending ? 'Проверка локальной модели' : modelAvailable ? 'Qwen3 · готова к работе' : 'Модель недоступна'}</span></a></header>
      <main id="main-content" tabIndex={-1}>
        {route.page === 'settings' ? <SettingsPage health={health.data} healthError={health.error} onCheck={() => { void health.refetch() }} checking={health.isFetching} /> : isProject ? <ProjectWorkspace projectId={route.projectId!} view={views.some(v => v.key === route.view) ? route.view : 'documents'} /> : <Dashboard projects={projects.data} loading={projects.isPending} error={projects.error} retry={() => { void projects.refetch() }} createOpen={createOpen} setCreateOpen={setCreateOpen} />}
      </main>
      <footer className="page-footer"><span><ShieldCheck size={13} />Ваши документы обрабатываются локально</span><span><Sparkles size={13} />AI помогает анализировать · решение за человеком</span></footer>
      {route.page !== 'settings' && health.error && <div className="sr-only"><ErrorMessage error={health.error} /></div>}
    </div>
  </div>
}
