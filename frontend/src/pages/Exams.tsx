import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { Empty, Load, Page, Problem, useAction } from '../components/ui'
import { api } from '../lib/api'
import { pct, when } from '../lib/util'
import { useTracks } from './Tracks'

const KINDS: [string, string, string][] = [['topic', 'موضوع محدد', 'أسئلة من مسار أو مفهوم واحد.'], ['random', 'عشوائي', 'من كل المسارات، عشان تعرف اللي نسيته.'], ['module', 'نهائي module', 'كل أسئلة الـ module.'], ['practical', 'عملي', 'معامل حقيقية، والدرجة من فحص البيئة.'], ['diagnostic', 'تحديد مستوى', 'سؤالين من كل مسار.']]
export default function Exams() {
  const [sp] = useSearchParams()
  const nav = useNavigate()
  const act = useAction()
  const tracks = useTracks()
  const mods = useQuery({ queryKey: ['exam-options'], queryFn: () => api<any[]>('/exams/options') })
  const list = useQuery({ queryKey: ['exams'], queryFn: () => api<any[]>('/exams'), staleTime: 0 })
  const [kind, setKind] = useState('topic')
  const [concept, setConcept] = useState(sp.get('concept') ?? '')
  const [track, setTrack] = useState('docker')
  const [module, setModule] = useState('')
  const [n, setN] = useState(10)
  const [time, setTime] = useState('15')
  const skills = (tracks.data ?? []).flatMap(t => t.skills)
  const start = () => act.run(async () => {
    const e = await api('/exams', 'POST', { kind, count: kind === 'practical' ? 1 : n, minutes: time ? +time : null, track: kind === 'topic' || kind === 'practical' ? track : null, concept: kind === 'topic' && concept ? concept : null, module: kind === 'module' ? module || mods.data?.[0]?.slug : null })
    nav(`/exams/${e.id}`)
  })
  return <Page title="الامتحانات" intro="الإجابات بتظهر بعد التسليم بس."><div className="grid lg:grid-cols-[1.2fr_1fr] gap-8 items-start">
    <section className="panel p-5 md:p-6"><h2 className="mb-4">امتحان جديد</h2>
      <fieldset className="grid sm:grid-cols-2 gap-2"><legend className="sr-only">نوع الامتحان</legend>{KINDS.map(([k, t, w]) => <label key={k} className={`border rounded p-3 cursor-pointer flex gap-3 ${kind === k ? 'border-copper bg-raised' : 'border-line'}`}><input type="radio" name="kind" checked={kind === k} onChange={() => { setKind(k); setTime(k === 'practical' ? '45' : k === 'diagnostic' ? '' : '15') }} className="w-auto accent-[var(--copper)] mt-1.5 self-start" /><span><strong className="font-semibold">{t}</strong><span className="block text-dim text-[.95rem]">{w}</span></span></label>)}</fieldset>
      <div className="grid sm:grid-cols-2 gap-4 mt-5">
        {(kind === 'topic' || kind === 'practical') && <label className="grid gap-1">المسار<select value={track} onChange={e => { setTrack(e.target.value); setConcept('') }}>{(tracks.data ?? []).filter(t => kind === 'topic' || t.labs > 0).map(t => <option key={t.slug} value={t.slug}>{t.title}</option>)}</select></label>}
        {kind === 'topic' && <label className="grid gap-1">المفهوم<select value={concept} onChange={e => setConcept(e.target.value)}><option value="">كل المسار</option>{(concept && !skills.some(s => s.slug === concept && s.track === track) ? skills.filter(s => s.slug === concept || s.track === track) : skills.filter(s => s.track === track)).map(s => <option key={s.slug} value={s.slug}>{s.title}</option>)}</select></label>}
        {kind === 'module' && <label className="grid gap-1">الـ module<select value={module} onChange={e => setModule(e.target.value)}>{(mods.data ?? []).map(m => <option key={m.slug} value={m.slug}>{m.track}: {m.title}</option>)}</select></label>}
        {(kind === 'topic' || kind === 'random') && <label className="grid gap-1">عدد الأسئلة<input type="number" min={1} max={50} value={n} onChange={e => setN(+e.target.value)} /></label>}
        <label className="grid gap-1">الوقت<select value={time} onChange={e => setTime(e.target.value)}><option value="">من غير وقت</option>{[10, 15, 30, 45, 60, 90].map(m => <option key={m} value={m}>{m} دقيقة</option>)}</select></label></div>
      <button className="btn btn-main mt-6" disabled={act.busy} onClick={start}>ابدأ الامتحان</button><Problem text={act.error} /></section>
    <section><h2 className="mb-3">امتحاناتك</h2><Load q={list}>{xs => xs.length ? <ul className="panel divide-y divide-line">{xs.map(e => <li key={e.id}><Link to={`/exams/${e.id}`} className="flex justify-between gap-3 px-5 py-3.5 no-underline hover:bg-raised"><span>{e.title}<span className="block text-sm text-dim">{when(e.started_at)}</span></span><span className={`font-semibold ${e.submitted_at ? e.passed ? 'text-good' : 'text-bad' : 'text-copper'}`}>{e.submitted_at ? pct(e.score) : 'مفتوح'}</span></Link></li>)}</ul> : <Empty title="لسه مفيش امتحانات">ابدأ بتحديد المستوى عشان تعرف نقط ضعفك.</Empty>}</Load></section>
  </div></Page>
}
