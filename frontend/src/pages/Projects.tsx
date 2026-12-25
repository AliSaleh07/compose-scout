import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useSearchParams } from 'react-router'
import { Bar, Inline, Load, Md, Page, Problem, useAction } from '../components/ui'
import { api } from '../lib/api'

const SCORE = ['ناقص', 'مقبول', 'كويس', 'أدافع عنه']
export default function Projects() {
  const q = useQuery({ queryKey: ['projects'], queryFn: () => api<any[]>('/projects') })
  const [sp, setSp] = useSearchParams()
  const open = sp.get('p')
  return <Page title={open ? (q.data?.find(p => p.slug === open)?.title ?? 'مشروع') : 'المشاريع'} intro={open ? undefined : 'أنت اللي بتبني. كل مرحلة بتتقفل بدليل: لينك PR أو commit أو ناتج أمر.'} actions={open && <button className="btn btn-sm" onClick={() => setSp({})}>كل المشاريع</button>}><Load q={q}>{ps => {
    const p = ps.find(x => x.slug === open)
    if (p) return <Project key={p.slug} p={p} />
    return <ul className="grid gap-4">{ps.map(x => { const done = x.milestones.filter((m: any) => x.progress[m.id]?.done).length; return <li key={x.slug}><button onClick={() => setSp({ p: x.slug })} className="panel w-full text-start p-5 hover:bg-raised grid gap-2"><span className="text-dim">{x.track.title}</span><span className="font-head font-semibold text-[1.2rem]">{x.title}</span><span>{x.brief}</span><span className="grid sm:grid-cols-[1fr_auto] gap-3 items-center mt-1"><Bar value={done / x.milestones.length} label="مراحل خلصت" /><span className="text-dim text-sm">{done} من {x.milestones.length} مراحل</span></span></button></li> })}</ul>
  }}</Load></Page>
}
function Project({ p }: { p: any }) {
  const qc = useQueryClient(), act = useAction()
  const put = (path: string, body: any) => act.run(async () => { const n = await api(path, 'PUT', body); qc.setQueryData(['projects'], (o: any) => o.map((x: any) => x.slug === n.slug ? n : x)); return true })
  return <div className="grid gap-8"><Md className="max-w-[68ch]">{p.brief}</Md>
    <section><h2 className="mb-2">المتطلبات</h2><ul className="list-disc ps-6 space-y-1">{p.requirements.map((r: string) => <li key={r}><Inline>{r}</Inline></li>)}</ul></section>
    <section><h2 className="mb-3">المراحل</h2><ol className="grid gap-4">{p.milestones.map((m: any, i: number) => <Mile key={m.id} m={m} i={i} s={p.progress[m.id]} busy={act.busy} save={b => put(`/projects/${p.slug}/milestones/${m.id}`, b)} />)}</ol><Problem text={act.error} /></section>
    <section><h2>قيّم نفسك كـ senior</h2><p className="text-dim mb-3">التقييم ده رأيك أنت ومش بيدخل في حساب الإتقان.</p><div className="panel divide-y divide-line">{p.rubric.map((r: any) => <div key={r.id} className="px-5 py-3 grid md:grid-cols-[1fr_auto] gap-3 items-center"><div><strong className="font-semibold">{r.title}</strong>{r.text && <p className="text-dim">{r.text}</p>}</div><div className="flex flex-wrap gap-1.5" role="group" aria-label={r.title}>{SCORE.map((s, n) => <button key={s} aria-pressed={p.self_review[r.id] === n} className={`btn btn-sm ${p.self_review[r.id] === n ? 'btn-main' : ''}`} onClick={() => put(`/projects/${p.slug}/review`, { scores: { ...p.self_review, [r.id]: n } })}>{s}</button>)}</div></div>)}</div></section></div>
}
function Mile({ m, i, s, save, busy }: { m: any; i: number; s?: any; save: (b: any) => Promise<any>; busy: boolean }) {
  const [ev, setEv] = useState(s?.evidence ?? ''), [notes, setNotes] = useState(s?.notes ?? ''), [ok, setOk] = useState(false)
  const go = async (done: boolean) => { if (await save({ done, evidence: ev, notes })) { setOk(true); setTimeout(() => setOk(false), 2000) } }
  return <li className={`panel p-5 border-s-4 ${s?.done ? 'border-s-good' : ''}`}><h3>{i + 1}. {m.title}</h3><Md className="mt-1">{m.text}</Md><p className="mt-3 font-semibold">تتقبل لو:</p><ul className="list-disc ps-6">{m.accept.map((a: string) => <li key={a}><Inline>{a}</Inline></li>)}</ul>
    <div className="grid gap-3 mt-4"><label className="grid gap-1">الدليل<input dir="auto" value={ev} maxLength={500} onChange={e => setEv(e.target.value)} placeholder="https://github.com/…/pull/12" /></label><label className="grid gap-1">ملاحظات وقرارات<textarea rows={3} value={notes} maxLength={8000} onChange={e => setNotes(e.target.value)} /></label></div>
    <div className="flex flex-wrap gap-2 mt-3 items-center"><button className={`btn btn-sm ${s?.done ? '' : 'btn-main'}`} disabled={busy} onClick={() => go(!s?.done)}>{s?.done ? 'افتح المرحلة تاني' : 'اقفل المرحلة'}</button><button className="btn btn-sm" disabled={busy} onClick={() => go(!!s?.done)}>احفظ</button><span role="status" className="text-good">{ok && 'اتحفظ'}</span></div></li>
}
