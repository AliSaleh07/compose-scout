import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router'
import { Block } from '../components/Blocks'
import { PracticeQuestion } from '../components/Question'
import { Empty, Load, Problem, useAction } from '../components/ui'
import { api } from '../lib/api'

const strip = (s: string) => s.replace(/[`*]/g, '')

export default function Lesson() {
  const { slug = '' } = useParams()
  const q = useQuery({ queryKey: ['lesson', slug], queryFn: () => api(`/lessons/${slug}`) })
  return <Load q={q}>{d => <Body key={d.slug} d={d} />}</Load>
}
function Body({ d }: { d: any }) {
  const qc = useQueryClient()
  const act = useAction()
  const [notes, setNotes] = useState<string>(d.progress?.notes ?? '')
  const [saved, setSaved] = useState('')
  const dirty = useRef(false)
  const [read, setRead] = useState(0)
  useEffect(() => {
    if (d.status !== 'published') return
    const t = setInterval(() => { if (document.visibilityState === 'visible') api('/study/ping', 'POST', { lesson: d.slug }).catch(() => {}) }, 30_000)
    return () => clearInterval(t)
  }, [d.slug, d.status])
  useEffect(() => {
    const f = () => setRead(Math.min(1, scrollY / Math.max(1, document.documentElement.scrollHeight - innerHeight)))
    addEventListener('scroll', f, { passive: true }); return () => removeEventListener('scroll', f)
  }, [])
  useEffect(() => {
    if (!dirty.current) return
    setSaved('بنحفظ…')
    const t = setTimeout(() => api(`/lessons/${d.slug}/notes`, 'PUT', { notes }).then(() => { dirty.current = false; setSaved('اتحفظت') }).catch(e => setSaved(`متحفظتش: ${e.message}`)), 700)
    return () => clearTimeout(t)
  }, [notes, d.slug])
  const reload = () => { qc.invalidateQueries({ queryKey: ['lesson', d.slug] }); qc.invalidateQueries({ queryKey: ['tracks'] }); qc.invalidateQueries({ queryKey: ['dashboard'] }); qc.invalidateQueries({ queryKey: ['analytics'] }) }
  const left = d.questions.filter((x: any) => !(x.best >= .7)).length
  const outline = d.blocks.map((b: any, i: number) => ({ i, t: b.type === 'callout' ? '' : b.title })).filter((x: any) => x.t)
  return <>
    <div className="fixed top-0 inset-x-0 h-1 z-40" aria-hidden><div className="h-full bg-copper origin-right" style={{ transform: `scaleX(${read})` }} /></div>
    <div className="mx-auto max-w-6xl px-4 md:px-8 py-6 md:py-10 xl:grid xl:grid-cols-[minmax(0,46rem)_14rem] xl:gap-12 xl:justify-center">
      <article className="min-w-0">
        <nav aria-label="مكانك" className="text-dim text-[.95rem]"><Link to={`/courses?track=${d.track.slug}`} className="hover:text-ink">{d.track.title}</Link> / {d.course.title}</nav>
        <h1 className="mt-3 text-[1.9rem] md:text-[2.3rem]">{d.title}</h1><p className="text-[1.1rem] text-dim mt-2">{d.summary}</p>
        {d.status !== 'published' && <div className="mt-8"><Empty title="الدرس ده لسه متكتبش">موجود في خطة الكورس. تقدر تكتبه من صفحة الإدارة.</Empty></div>}
        <div className="mt-8 grid gap-8 text-[1.05rem]">{d.blocks.map((b: any, i: number) => <div key={i} id={`b${i}`} className="min-w-0 scroll-mt-6"><Block b={b} /></div>)}</div>
        {d.questions.length > 0 && <section id="quiz" className="mt-14 scroll-mt-6"><h2>اختبر فهمك</h2><p className="text-dim mb-4">الدرس بيتقفل لما تجاوب كل الأسئلة صح. تقدر تعيد المحاولة.</p>
          <div className="grid gap-4">{d.questions.map((x: any, i: number) => <PracticeQuestion key={x.slug} q={x} n={i + 1} onDone={reload} />)}</div></section>}
        {d.labs.length > 0 && <section className="mt-12"><h2 className="mb-3">طبّق عملي</h2><ul className="panel divide-y divide-line">{d.labs.map((l: any) => <li key={l.slug}><Link to={`/labs/${l.slug}`} className="flex justify-between px-5 py-3.5 no-underline hover:bg-raised"><span className="font-medium">{l.title}</span><span className="text-dim">{l.minutes} دقيقة</span></Link></li>)}</ul></section>}
        {d.references.length > 0 && <section className="mt-12"><h2 className="mb-2">المراجع</h2><ul className="space-y-1">{d.references.map((r: any) => <li key={r.url}><a className="link" dir="ltr" href={r.url} target="_blank" rel="noopener noreferrer">{r.title}</a></li>)}</ul></section>}
        {d.progress && <section className="mt-12"><label className="grid gap-2"><span className="font-head font-semibold text-[1.3rem]">ملاحظاتك</span><textarea rows={5} value={notes} maxLength={20000} onChange={e => { dirty.current = true; setNotes(e.target.value) }} placeholder="اشرح الدرس بكلامك كأنك بتشرحه لزميل" /></label><p className="text-dim text-sm h-6" aria-live="polite">{saved}</p></section>}
        {d.status === 'published' && <div className="mt-8 panel p-5 flex flex-wrap items-center justify-between gap-3">{d.progress.completed_at ? <p className="text-good font-semibold">الدرس خلص</p> : <><p>{left ? `فاضل ${left} من ${d.questions.length} أسئلة محتاجة إجابة صح.` : 'كل الأسئلة صح. تقدر تقفل الدرس.'}</p><button className="btn btn-main" disabled={left > 0 || act.busy} onClick={() => act.run(async () => { await api(`/lessons/${d.slug}/complete`, 'POST'); reload() })}>اقفل الدرس</button></>}<Problem text={act.error} /></div>}
        <nav aria-label="الدروس" className="mt-6 grid sm:grid-cols-2 gap-3">{d.prev ? <Link className="panel p-4 no-underline hover:bg-raised" to={`/lessons/${d.prev.slug}`}><span className="text-dim text-sm block">الدرس السابق</span>{d.prev.title}</Link> : <span />}{d.next && <Link className="panel p-4 no-underline hover:bg-raised sm:text-end" to={`/lessons/${d.next.slug}`}><span className="text-dim text-sm block">الدرس التالي</span>{d.next.title}</Link>}</nav>
      </article>
      <aside className="hidden xl:block"><nav aria-label="محتويات الدرس" className="sticky top-8 border-s border-line ps-4 text-[.95rem] space-y-2.5 max-h-[85dvh] overflow-y-auto">{outline.map((o: any) => <a key={o.i} href={`#b${o.i}`} className="block text-dim hover:text-ink no-underline leading-snug">{strip(o.t)}</a>)}{d.questions.length > 0 && <a href="#quiz" className="block text-dim hover:text-ink no-underline">اختبر فهمك</a>}</nav></aside>
    </div></>
}
