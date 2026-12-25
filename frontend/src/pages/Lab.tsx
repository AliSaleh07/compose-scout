import { useQuery, useQueryClient } from '@tanstack/react-query'
import { lazy, Suspense, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { Inline, Load, Md, Problem, useAction } from '../components/ui'
import { api } from '../lib/api'
import { DIFF, when } from '../lib/util'
import { LabsOff } from './Labs'

const Term = lazy(() => import('../components/Term'))

function Left({ until, onEnd }: { until: string; onEnd: () => void }) {
  const [s, set] = useState(() => (+new Date(until) - Date.now()) / 1000)
  useEffect(() => { const t = setInterval(() => { const v = (+new Date(until) - Date.now()) / 1000; set(v); if (v <= 0) { clearInterval(t); onEnd() } }, 1000); return () => clearInterval(t) }, [until]) // eslint-disable-line
  return <span className="tabular-nums" dir="ltr">{Math.max(0, Math.floor(s / 60))}:{String(Math.max(0, Math.floor(s % 60))).padStart(2, '0')}</span>
}
export default function Lab() {
  const { slug = '' } = useParams()
  const q = useQuery({ queryKey: ['lab', slug], queryFn: () => api(`/labs/${slug}`), staleTime: 0 })
  return <Load q={q}>{d => <Body key={slug} d={d} />}</Load>
}
function Body({ d }: { d: any }) {
  const qc = useQueryClient()
  const act = useAction()
  const [epoch, setEpoch] = useState(0)
  const [asked, setAsked] = useState(false)
  const reload = () => Promise.all([['lab', d.slug], ['labs'], ['tracks'], ['analytics'], ['dashboard']].map(queryKey => qc.invalidateQueries({ queryKey })))
  const s = d.session, on = s?.active
  const res: Record<string, any> = Object.fromEntries((s?.results ?? []).map((r: any) => [r.id, r]))
  const post = (path: string, after?: () => void) => act.run(async () => { try { await api(path, 'POST'); after?.() } finally { await reload() } })
  return <div className={`mx-auto px-4 md:px-6 py-6 ${on ? 'max-w-[110rem] lg:grid lg:grid-cols-[minmax(20rem,2fr)_3fr] lg:gap-6 lg:items-start' : 'max-w-3xl'}`}>
    <div className="min-w-0">
      <nav className="text-dim text-[.95rem]"><Link to="/labs" className="hover:text-ink">المعامل</Link> / {d.area}</nav>
      <h1 className="mt-2">{d.title}</h1><p className="text-dim">{DIFF[d.difficulty]}، حوالي {d.minutes} دقيقة{d.passed && <span className="text-good font-semibold">، نجحت فيه قبل كده</span>}</p>
      {!d.enabled && <div className="mt-4"><LabsOff /></div>}
      <Md className="mt-5">{d.scenario}</Md>
      {!on && d.enabled && <div className="mt-6"><button className="btn btn-main" disabled={act.busy} onClick={() => post(`/labs/${d.slug}/start`)}>{act.busy ? 'بنجهّز البيئة…' : s ? 'ابدأ من جديد' : 'ابدأ المعمل'}</button><p className="text-dim text-sm mt-2">بدء معمل بيقفل أي معمل تاني مفتوح.</p></div>}
      <h2 className="mt-8 mb-3">المهام</h2>
      <ol className="grid gap-3">{d.tasks.map((t: any, i: number) => { const r = res[t.id]; return <li key={t.id} className={`panel p-4 border-s-4 ${r ? r.ok ? 'border-s-good' : 'border-s-bad' : ''}`}>
        <p className="font-medium">{i + 1}. <Inline>{t.title}</Inline></p>
        {r && <p className="mt-1.5" role="status"><strong className={r.ok ? 'text-good' : 'text-bad'}>{r.ok ? 'تمام' : 'لسه'}:</strong> <Inline>{r.message}</Inline></p>}
        {t.hints.map((h: string, n: number) => <p key={n} className="mt-2 ps-3 border-s-2 border-line"><Inline>{h}</Inline></p>)}
        {on && t.hints.length < t.hint_count && <button className="btn btn-sm mt-3" disabled={act.busy} onClick={() => post(`/labs/sessions/${s.id}/hint/${t.id}`)}>{t.hints.length ? 'تلميح كمان' : 'تلميح'} ({t.hint_count - t.hints.length})</button>}</li> })}</ol>
      <Problem text={act.error} />
      {d.debrief && <section className="mt-8 border-2 border-good rounded-md p-5"><h2>بعد الحل</h2><Md className="mt-2">{d.debrief}</Md></section>}
      {d.history.length > 1 && <details className="mt-6"><summary className="cursor-pointer text-dim">محاولاتك السابقة</summary><ul className="mt-2 text-[.95rem]">{d.history.map((h: any) => <li key={h.id}>{when(h.started_at)}: {h.passed_at ? 'نجحت' : `${h.results.filter((r: any) => r.ok).length} من ${d.tasks.length}`}، {h.checks} فحص</li>)}</ul></details>}
    </div>
    {on && <section aria-label="Terminal" className="mt-6 lg:mt-0 lg:sticky lg:top-6 border border-line rounded-md overflow-hidden flex flex-col h-[70dvh] lg:h-[calc(100dvh-3rem)]">
      <div className="bg-panel border-b border-line flex flex-wrap items-center gap-2 p-2.5"><button className="btn btn-main btn-sm" disabled={act.busy} onClick={() => post(`/labs/sessions/${s.id}/check`)}>{act.busy ? 'لحظة…' : 'افحص الحل'}</button>
        {asked ? <><button className="btn btn-sm border-bad" disabled={act.busy} onClick={() => { setAsked(false); post(`/labs/sessions/${s.id}/reset`, () => setEpoch(e => e + 1)) }}>امسح شغلي وابدأ تاني</button><button className="btn btn-sm" onClick={() => setAsked(false)}>لأ</button></> : <button className="btn btn-sm" onClick={() => setAsked(true)}>Reset</button>}
        <button className="btn btn-sm" disabled={act.busy} onClick={() => post(`/labs/sessions/${s.id}/stop`)}>اقفل البيئة</button><span className="ms-auto text-sm text-dim">فاضل <Left until={s.expires_at} onEnd={reload} /></span></div>
      <div className="flex-1 min-h-0"><Suspense fallback={null}><Term session={s.id} epoch={epoch} /></Suspense></div></section>}
  </div>
}
