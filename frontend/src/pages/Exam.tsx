import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router'
import { AnswerInput, Explain, Prompt } from '../components/Question'
import { Load, Page, Problem, useAction } from '../components/ui'
import { api } from '../lib/api'
import { count, pct } from '../lib/util'

export default function Exam() {
  const { id } = useParams()
  const q = useQuery({ queryKey: ['exam', id], queryFn: () => api(`/exams/${id}`), staleTime: Infinity, refetchOnWindowFocus: false })
  return <Load q={q}>{e => e.submitted_at ? <Result e={e} /> : <Running key={e.id} e={e} />}</Load>
}
function Running({ e }: { e: any }) {
  const qc = useQueryClient()
  const act = useAction()
  const [vals, setVals] = useState<Record<string, any>>(() => Object.fromEntries(e.items.map((i: any) => [i.slug, i.response?.value ?? null])))
  const [failed, setFailed] = useState('')
  const [left, setLeft] = useState<number | null>(null)
  const [sure, setSure] = useState(false)
  const timers = useRef<Record<string, any>>({}), pending = useRef<Record<string, any>>({}), done = useRef(false)
  const save = async (slug: string) => { const v = pending.current[slug]; await api(`/exams/${e.id}/answer`, 'PUT', { slug, value: v }); if (pending.current[slug] === v) delete pending.current[slug]; setFailed('') }
  const change = (slug: string, v: any) => { setVals(o => ({ ...o, [slug]: v })); pending.current[slug] = v; clearTimeout(timers.current[slug]); timers.current[slug] = setTimeout(() => save(slug).catch(x => setFailed(x.message)), typeof v === 'string' ? 600 : 0) }
  const submit = () => act.run(async () => {
    Object.values(timers.current).forEach(clearTimeout)
    await Promise.all(Object.keys(pending.current).map(s => save(s).catch(x => { if (x.status !== 409) throw x })))
    qc.setQueryData(['exam', String(e.id)], await api(`/exams/${e.id}/submit`, 'POST'))
    ;['exams', 'dashboard', 'tracks', 'analytics', 'history'].forEach(k => qc.invalidateQueries({ queryKey: [k] })); scrollTo(0, 0)
  })
  useEffect(() => {
    if (!e.deadline) return
    const skew = +new Date(e.server_time) - Date.now()
    const tick = () => { const s = (+new Date(e.deadline) - Date.now() - skew) / 1000; setLeft(s); if (s <= 0 && !done.current) { done.current = true; submit() } }
    tick(); const t = setInterval(tick, 1000); return () => clearInterval(t)
  }, [e.id]) // eslint-disable-line
  const answered = Object.values(vals).filter(v => v !== null && v !== '' && !(Array.isArray(v) && !v.length)).length
  return <div className="mx-auto max-w-3xl px-4 md:px-8 pb-10">
    <header className="sticky top-0 z-20 bg-bg border-b border-line py-3 mb-6 flex justify-between items-center gap-4"><div><h1 className="text-[1.15rem]">{e.title}</h1>{e.items.length > 0 && <p className="text-dim text-sm">جاوبت {answered} من {e.items.length}</p>}</div>
      {left !== null && <p className={`tabular-nums text-xl font-semibold ${left < 60 ? 'text-bad' : ''}`} dir="ltr" role="timer">{Math.max(0, Math.floor(left / 60))}:{String(Math.max(0, Math.floor(left % 60))).padStart(2, '0')}</p>}</header>
    {failed && <p role="alert" className="panel border-bad p-3 mb-4">إجابة متحفظتش: {failed} هنحاول تاني وقت التسليم.</p>}
    <div className="grid gap-5">{e.items.map((q: any, i: number) => <article key={q.slug} className="panel p-5"><Prompt q={q} n={i + 1} /><AnswerInput q={q} value={vals[q.slug]} onChange={v => change(q.slug, v)} /></article>)}</div>
    {e.practical.length > 0 && <section><p className="mb-4">ابدأ المعمل بعد ما الامتحان بدأ، ونفّذ المهام، واضغط "افحص الحل". المحاولات القديمة مش بتتحسب.</p><ul className="grid gap-3">{e.practical.map((l: any) => <li key={l.slug} className="panel p-5 flex justify-between items-center gap-3"><span className="font-semibold">{l.title}</span><Link className="btn" to={`/labs/${l.slug}`} target="_blank">افتح المعمل</Link></li>)}</ul></section>}
    <div className="mt-8 flex flex-wrap items-center gap-3">{sure ? <><p>{e.items.length - answered > 0 ? `فيه ${count(e.items.length - answered, 'سؤال', 'سؤالين', 'أسئلة', 'سؤال')} من غير إجابة. ` : ''}تسلّم؟</p><button className="btn btn-main" disabled={act.busy} onClick={submit}>أيوه، سلّم</button><button className="btn" onClick={() => setSure(false)}>كمّل حل</button></> : <button className="btn btn-main" onClick={() => setSure(true)}>سلّم الامتحان</button>}</div><Problem text={act.error} /></div>
}
function Result({ e }: { e: any }) {
  return <Page title={e.title}><section className="flex flex-wrap items-center gap-x-6 gap-y-2 mb-8"><p className={`font-head text-5xl font-semibold ${e.passed ? 'text-good' : 'text-bad'}`}>{pct(e.score)}</p><div><p className="font-semibold">{e.kind === 'diagnostic' ? 'ده خط البداية بتاعك، ومش نجاح أو رسوب.' : e.passed ? 'نجحت' : 'محتاج مراجعة'}</p><p className="text-dim">حد النجاح 70%.</p></div><Link className="btn ms-auto" to="/analytics">شوف نقط ضعفك</Link></section>
    <div className="grid gap-5">{e.practical.map((l: any) => <div key={l.slug} className="panel p-5 flex justify-between"><span>{l.title}</span><strong className={l.result.score >= .7 ? 'text-good' : 'text-bad'}>{pct(l.result.score)}</strong></div>)}
      {e.items.map((q: any, i: number) => <article key={q.slug} className="panel p-5"><Prompt q={q} n={i + 1} /><AnswerInput q={q} value={q.response?.value ?? null} onChange={() => {}} locked right={q.answer} /><Explain r={{ ...q, ...q.result }} /></article>)}</div></Page>
}
