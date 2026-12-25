import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { Empty, Load, Page, Strata } from '../components/ui'
import { api } from '../lib/api'
import { count, LEVEL, pct } from '../lib/util'

export const useTracks = () => useQuery({ queryKey: ['tracks'], queryFn: () => api<any[]>('/tracks') })
export const lessonsCount = (n: number) => count(n, 'درس واحد', 'درسين', 'دروس', 'درس')

export function Tracks() {
  const q = useTracks()
  const [hot, setHot] = useState<string | null>(null)
  return <Page title="خريطة المسارات" intro="كل صف مبني على اللي فوقه. كل خانة جوه المسار مفهوم، وبتتملي لما تثبت إنك فاهمه بأسئلة ومعمل."><Load q={q}>{tracks => {
    const by = Object.fromEntries(tracks.map(t => [t.slug, t]))
    const depth = (s: string): number => by[s].prereqs.length ? 1 + Math.max(...by[s].prereqs.map(depth)) : 0
    const needs = (s: string): string[] => by[s].prereqs.flatMap((p: string) => [p, ...needs(p)])
    const rows: any[][] = []
    tracks.forEach(t => { const d = depth(t.slug); (rows[d] ??= []).push(t) })
    const lit = hot ? new Set([hot, ...needs(hot)]) : null
    return <>
      <div className="flex flex-wrap gap-x-5 gap-y-1 mb-4 text-sm">{Object.entries(LEVEL).map(([k, l]) => <span key={k} className="flex items-center gap-2"><i className="size-3 border border-line" style={{ background: l.color }} />{l.label}</span>)}</div>
      <div className="blueprint border border-line rounded-md p-3 md:p-5 grid gap-3">{rows.map((row, i) => <div key={i} className="flex flex-wrap gap-3">{row.map(t =>
        <Link key={t.slug} to={`/courses?track=${t.slug}`} onMouseEnter={() => setHot(t.slug)} onMouseLeave={() => setHot(null)} onFocus={() => setHot(t.slug)} onBlur={() => setHot(null)}
          className={`flex-1 basis-64 no-underline bg-panel border rounded px-4 py-3.5 transition-opacity ${lit?.has(t.slug) ? 'border-copper' : 'border-line'} ${lit && !lit.has(t.slug) ? 'opacity-45' : ''}`}>
          <div className="flex justify-between gap-3 items-baseline"><h2 className="text-[1.1rem]">{t.title}</h2><span className="text-dim text-sm">{pct(t.mastery)}</span></div>
          <p className="text-dim text-[.95rem] mt-0.5 mb-3">{t.summary}</p><Strata skills={t.skills} />
          {t.prereqs.length > 0 && <p className="text-sm text-dim mt-2.5">محتاج قبله: {t.prereqs.map((p: string) => by[p].title).join('، ')}</p>}</Link>)}</div>)}</div></>
  }}</Load></Page>
}
export function Catalog() {
  const q = useTracks()
  const [sp, setSp] = useSearchParams()
  const track = sp.get('track') ?? '', find = sp.get('q') ?? ''
  const set = (k: string, v: string) => { const n = new URLSearchParams(sp); v ? n.set(k, v) : n.delete(k); setSp(n, { replace: true }) }
  return <Page title="الكورسات"><Load q={q}>{tracks => {
    const shown = tracks.filter(t => !track || t.slug === track)
    const hit = (l: any) => !find || (l.title + l.summary + l.chapter).toLowerCase().includes(find.toLowerCase())
    const any = shown.some(t => t.courses.some((c: any) => c.modules.some((m: any) => m.lessons.some(hit))))
    return <>
      <div className="grid sm:grid-cols-[1fr_16rem] gap-3 mb-7"><label className="grid gap-1 text-sm text-dim">دوّر في الدروس<input type="search" value={find} onChange={e => set('q', e.target.value)} /></label>
        <label className="grid gap-1 text-sm text-dim">المسار<select value={track} onChange={e => set('track', e.target.value)}><option value="">كل المسارات</option>{tracks.map(t => <option key={t.slug} value={t.slug}>{t.title}</option>)}</select></label></div>
      {!any && <Empty title="مفيش دروس بالكلمة دي">جرّب كلمة تانية أو اختار كل المسارات.</Empty>}
      <div className="grid gap-9">{shown.flatMap(t => t.courses.filter((c: any) => c.modules.some((m: any) => m.lessons.some(hit))).map((c: any) => <section key={c.slug}>
        <p className="text-dim">{t.title}</p><h2>{c.title}</h2><p className="mt-1 max-w-[65ch]">{c.summary}</p>
        {track && <p className="mt-3 max-w-[65ch] text-dim">ليه المسار ده: {t.why}</p>}
        <div className="panel mt-4 divide-y divide-line">{c.modules.filter((m: any) => m.lessons.some(hit)).map((m: any) => <div key={m.slug} className="md:grid md:grid-cols-[12rem_1fr]"><div className="px-5 pt-4 md:py-4"><h3>{m.title}</h3><p className="text-dim text-sm">{m.summary}</p></div>
          <ol className="py-2">{m.lessons.filter(hit).map((l: any) => <li key={l.slug}>{l.status === 'published'
            ? <Link to={`/lessons/${l.slug}`} className="flex justify-between gap-4 px-5 py-2.5 no-underline hover:bg-raised"><span><span className="font-medium">{l.title}</span><span className="block text-dim text-[.95rem]">{l.summary}</span></span><span className={`text-sm shrink-0 mt-1 ${l.completed ? 'text-good' : 'text-dim'}`}>{l.completed ? 'خلص' : l.opened ? 'مفتوح' : `${l.minutes} د`}</span></Link>
            : <div className="flex justify-between gap-4 px-5 py-2.5 text-dim"><span>{l.title}</span><span className="text-sm">لسه متكتبش</span></div>}</li>)}</ol></div>)}</div></section>))}</div></>
  }}</Load></Page>
}
