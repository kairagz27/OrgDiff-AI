import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowDownToLine, ArrowLeft, ArrowRight, ChevronRight, FileJson, Files, GitCompareArrows, Loader2, Play, Table2, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import { navigate, type ProjectView } from '../App'
import type { SourceReference } from '../types'
import { Button } from '../components/ui/button'
import { Dialog } from '../components/ui/dialog'
import { EmptyState, ErrorMessage, JobProgress, Loading } from '../components/shared'
import { DocumentsPanel } from './components/DocumentsPanel'
import { FindingsPanel } from './components/FindingsPanel'
const StructurePanel = lazy(() => import('./components/StructurePanel').then(module => ({ default: module.StructurePanel })))

export function ProjectWorkspace({ projectId, view }: { projectId: string; view: ProjectView }) {
  const client = useQueryClient()
  const [method, setMethod] = useState('hybrid')
  const [source, setSource] = useState<SourceReference | null>(null)
  const [deleteOpen, setDeleteOpen] = useState(false)
  const project = useQuery({ queryKey: ['project', projectId], queryFn: () => api.project(projectId) })
  const documents = useQuery({ queryKey: ['documents', projectId], queryFn: () => api.documents(projectId) })
  const snapshots = useQuery({ queryKey: ['snapshots', projectId], queryFn: () => api.snapshots(projectId) })
  const findings = useQuery({ queryKey: ['findings', projectId], queryFn: () => api.findings(projectId) })
  const status = useQuery({ queryKey: ['status', projectId], queryFn: () => api.status(projectId), refetchInterval: q => ['queued', 'running'].includes(q.state.data?.status || '') ? 1000 : 4000 })
  const lastUpdated = useRef('')
  useEffect(() => { const job = status.data; if (job && ['completed', 'failed'].includes(job.status) && job.updated_at !== lastUpdated.current) { lastUpdated.current = job.updated_at; void client.invalidateQueries({ queryKey: ['snapshots', projectId] }); void client.invalidateQueries({ queryKey: ['findings', projectId] }); void client.invalidateQueries({ queryKey: ['projects'] }); void client.invalidateQueries({ queryKey: ['project', projectId] }) } }, [status.data, projectId, client])
  const analyze = useMutation({ mutationFn: () => api.analyze(projectId, method), onSuccess: job => { client.setQueryData(['status', projectId], job); navigate(`project/${projectId}/findings`) } })
  const remove = useMutation({ mutationFn: () => api.deleteProject(projectId), onSuccess: () => { void client.invalidateQueries({ queryKey: ['projects'] }); navigate('dashboard') } })
  const busy = ['queued', 'running'].includes(status.data?.status || '')
  const ready = Boolean(snapshots.data?.before && snapshots.data?.after)
  const tabs: { key: ProjectView; label: string }[] = [{ key: 'documents', label: 'Документы' }, { key: 'structure', label: 'Структура' }, { key: 'comparison', label: 'Сравнение' }, { key: 'findings', label: 'Выводы' }, { key: 'export', label: 'Экспорт' }]
  const sourceDoc = documents.data?.find(d => d.id === source?.document_id)
  const sourceBlock = sourceDoc?.blocks.find(b => b.id === source?.block_id)
  if (project.isPending) return <div className="page"><Loading /></div>
  if (project.error) return <div className="page"><ErrorMessage error={project.error} retry={() => { void project.refetch() }} /></div>
  return <div className="page workspace-page"><a className="back-link" href="#dashboard"><ArrowLeft size={15} />Все проекты</a><div className="page-heading project-heading"><div><p className="eyebrow">ПРОЕКТ АНАЛИЗА</p><h1>{project.data?.name}</h1>{project.data?.description && <p className="page-description">{project.data.description}</p>}</div><div className="project-actions"><button className="icon-button delete-project" aria-label="Удалить проект" onClick={() => setDeleteOpen(true)}><Trash2 size={17} /></button><select aria-label="Метод сопоставления" value={method} onChange={e => setMethod(e.target.value)} disabled={busy}><option value="hybrid">TF-IDF + Qwen3</option><option value="tfidf">TF-IDF baseline</option><option value="exact">Exact baseline</option></select><Button onClick={() => analyze.mutate()} disabled={!ready || busy || analyze.isPending}>{busy || analyze.isPending ? <Loader2 size={16} className="spin" /> : <Play size={15} />}Анализировать</Button></div></div>
    <div className="workflow-steps" aria-label="Этапы анализа"><span className={documents.data?.length ? 'done' : 'current'}><b>1</b>Документы</span><ChevronRight size={14} /><span className={ready ? 'done' : documents.data?.length ? 'current' : ''}><b>2</b>Проверка структуры</span><ChevronRight size={14} /><span className={findings.data?.length ? 'done' : ready ? 'current' : ''}><b>3</b>Анализ и выводы</span></div>
    <nav className="workspace-tabs" aria-label="Разделы проекта">{tabs.map(t => <a href={`#project/${projectId}/${t.key}`} className={view === t.key ? 'active' : ''} key={t.key} aria-current={view === t.key ? 'page' : undefined}>{t.label}{t.key === 'findings' && (findings.data?.length || 0) > 0 && <span>{findings.data?.length}</span>}</a>)}</nav>
    <JobProgress job={status.data} /><ErrorMessage error={analyze.error || documents.error || snapshots.error || findings.error || status.error} />
    {view === 'documents' && <DocumentsPanel projectId={projectId} documents={documents.data || []} snapshots={snapshots.data || { before: null, after: null }} busy={busy} onJob={job => client.setQueryData(['status', projectId], job)} onSource={setSource} />}
    {(view === 'structure' || view === 'comparison') && <Suspense fallback={<Loading text="Открываем организационную схему…" />}><StructurePanel snapshots={snapshots.data || { before: null, after: null }} comparison={view === 'comparison'} onSource={setSource} /></Suspense>}
    {view === 'findings' && <FindingsPanel projectId={projectId} findings={findings.data || []} loading={findings.isPending} onSource={setSource} ready={ready} onAnalyze={() => analyze.mutate()} busy={busy} />}
    {view === 'export' && <section className="export-page"><div className="section-heading"><div><h2>Экспорт отчёта</h2><p>Сохраните результаты вместе с источниками и статусами проверки.</p></div></div>{!findings.data?.length ? <EmptyState icon={<GitCompareArrows size={26} />} title="Отчёт ещё не готов" description="Загрузите документы, проверьте структуры и выполните анализ." action={<Button variant="secondary" onClick={() => navigate(`project/${projectId}/documents`)}>К документам<ArrowRight size={15} /></Button>} /> : <><div className="export-grid">{[{ format: 'json', name: 'Структурированный JSON', text: 'Полный отчёт, структуры, доказательства и статусы проверки.', icon: FileJson }, { format: 'csv', name: 'Таблица CSV', text: 'Выводы для работы в Excel, Google Sheets и других системах.', icon: Table2 }].map(item => <div className="surface export-card" key={item.format}><item.icon size={30} strokeWidth={1.3} /><h3>{item.name}</h3><p>{item.text}</p><Button asChild variant="secondary"><a href={api.exportUrl(projectId, item.format as 'json' | 'csv')} download><ArrowDownToLine size={16} />Скачать {item.format.toUpperCase()}</a></Button></div>)}</div><div className="notice notice-neutral"><Files size={18} /><p>Перед передачей отчёта проверьте выводы и исходные цитаты. Непроверенные результаты остаются помеченными в экспорте.</p></div></>}</section>}
    <Dialog open={Boolean(source)} onOpenChange={open => { if (!open) setSource(null) }} title={source?.document_name || 'Источник'} description={source?.location || 'Исходный фрагмент документа'} wide><div className="source-preview">{sourceBlock ? <><span className="status-badge green">Фрагмент найден в документе</span><pre>{sourceBlock.text}</pre></> : <div className="notice notice-warning">Исходный блок недоступен. Цитата требует повторной проверки.</div>}{source && <div className="quoted-source"><strong>Цитата в выводе</strong><blockquote>{source.quote}</blockquote></div>}</div></Dialog>
    <Dialog open={deleteOpen} onOpenChange={setDeleteOpen} title="Удалить проект?" description="Документы, структуры, задачи и результаты этого проекта будут удалены."><ErrorMessage error={remove.error} /><div className="dialog-actions"><Button variant="secondary" onClick={() => setDeleteOpen(false)}>Отмена</Button><Button variant="destructive" disabled={remove.isPending || busy} onClick={() => remove.mutate()}>{remove.isPending && <Loader2 size={16} className="spin" />}Удалить проект</Button></div>{busy && <p className="muted">Дождитесь завершения активной задачи.</p>}</Dialog>
  </div>
}
