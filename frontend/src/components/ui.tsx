import { useQueryClient, type UseQueryResult } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import Markdown from 'react-markdown'
import gfm from 'remark-gfm'
import { ApiError } from '../lib/api'
import { dirOf, LEVEL } from '../lib/util'

export function Md({ children, className = '' }: { children: string; className?: string }) {
  return <div className={`md ${className}`} dir={dirOf(children)}><Markdown remarkPlugins={[gfm]}>{children}</Markdown></div>
}
/** One line of text with `code` and **bold** only: for headings, options and table cells. */
export function Inline({ children }: { children: string }) {
  return <>{children.split(/(`[^`]+`|\*\*[^*]+\*\*)/).map((p, i) =>
    p.startsWith('`') ? <code key={i} className="ic">{p.slice(1, -1)}</code> : p.startsWith('**') ? <strong key={i} className="font-semibold">{p.slice(2, -2)}</strong> : p)}</>
}
export function Page({ title, intro, actions, children }: { title: string; intro?: ReactNode; actions?: ReactNode; children: ReactNode }) {
  return <div className="mx-auto max-w-5xl px-4 md:px-8 py-6 md:py-10">
    <header className="flex flex-wrap items-end justify-between gap-4 mb-7"><div><h1>{title}</h1>{intro && <p className="text-dim max-w-[62ch] mt-1">{intro}</p>}</div>{actions}</header>
    {children}
  </div>
}
export function Loading() { return <div role="status" className="p-10 text-dim text-center">بنحمّل…</div> }
export function Err({ error }: { error: unknown }) {
  const qc = useQueryClient()
  return <div role="alert" className="panel border-bad p-4 my-4 flex flex-wrap items-center justify-between gap-3">
    <span>{error instanceof ApiError || error instanceof Error ? error.message : 'حصل خطأ مش متوقع.'}</span>
    <button className="btn btn-sm" onClick={() => qc.invalidateQueries()}>حمّل تاني</button></div>
}
export function Load<T>({ q, children }: { q: UseQueryResult<T>; children: (d: T) => ReactNode }) {
  if (q.data !== undefined) return <>{children(q.data)}</>
  return q.error ? <Err error={q.error} /> : <Loading />
}
export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return <div className="border border-dashed border-line rounded-md p-8 text-center"><p className="font-head font-semibold">{title}</p><div className="text-dim mt-1">{children}</div></div>
}
export function Bar({ value, label }: { value: number; label: string }) {
  return <div role="progressbar" aria-label={label} aria-valuenow={Math.round(value * 100)} aria-valuemin={0} aria-valuemax={100} className="h-2 bg-raised rounded-sm overflow-hidden"><div className="h-full bg-copper" style={{ width: `${Math.min(100, value * 100)}%` }} /></div>
}
/** One cell per concept. The fill is the evidence level, so an empty slab is honest. */
export function Strata({ skills }: { skills: { slug: string; title: string; level: string }[] }) {
  return <div className="flex gap-1" role="img" aria-label={skills.map(s => `${s.title}: ${LEVEL[s.level].label}`).join('، ')}>
    {skills.map(s => <span key={s.slug} title={`${s.title}: ${LEVEL[s.level].label}`} className="h-3 flex-1 border border-line" style={{ background: LEVEL[s.level].color }} />)}</div>
}
export function useAction() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const run = async <T,>(f: () => Promise<T>): Promise<T | undefined> => {
    setBusy(true); setError('')
    try { return await f() } catch (e) { setError(e instanceof Error ? e.message : 'حصل خطأ مش متوقع.') } finally { setBusy(false) }
  }
  return { busy, error, run, setError }
}
export const Problem = ({ text }: { text: string }) => text ? <p role="alert" className="text-bad mt-3">{text}</p> : null
