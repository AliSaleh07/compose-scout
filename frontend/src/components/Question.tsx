import { useState, type ReactNode } from 'react'
import { api } from '../lib/api'
import { DIFF, dirOf, QTYPE } from '../lib/util'
import { Highlighted } from './Code'
import { Inline, Md, Problem, useAction } from './ui'

export type Q = { slug: string; type: string; difficulty: number; prompt: string; code: string; options: string[]; best?: number }
type Value = string | number | boolean | number[] | null

export function AnswerInput({ q, value, onChange, locked, right }: { q: Q; value: Value; onChange: (v: Value) => void; locked?: boolean; right?: any }) {
  const many = q.type === 'multi' || q.type === 'config'
  const picked = (v: any) => many ? Array.isArray(value) && value.includes(v) : value === v
  const pick = (v: any) => { if (!locked) onChange(many ? (picked(v) ? (value as number[]).filter(x => x !== v) : [...((value as number[]) ?? []), v]) : v) }
  const isRight = (v: any) => right && (many ? right.value.includes(v) : right.value === v)
  const tint = (v: any) => right ? isRight(v) ? 'border-good bg-good/12' : picked(v) ? 'border-bad bg-bad/12' : 'border-line' : picked(v) ? 'border-copper bg-raised' : 'border-line hover:bg-raised'
  const mark = (v: any) => right && isRight(v) ? <span className="text-good text-sm shrink-0">صح</span> : right && picked(v) ? <span className="text-bad text-sm shrink-0">اختيارك</span> : null

  if (q.type === 'config') return <div className="border border-line rounded-md overflow-hidden">
    <p className="bg-panel px-4 py-2 text-sm text-dim border-b border-line">اضغط على السطور عشان تحددها</p>
    <div className="codebox py-2" role="group" aria-label="سطور الملف">{q.code.trimEnd().split('\n').map((l, i) =>
      <button key={i} type="button" disabled={locked} aria-pressed={picked(i + 1)} onClick={() => pick(i + 1)} className={`flex min-w-full gap-4 px-3 py-1 text-left border-s-4 border-y-0 border-e-0 disabled:opacity-100 ${right ? isRight(i + 1) ? 'border-good bg-good/15' : picked(i + 1) ? 'border-bad bg-bad/15' : 'border-transparent' : picked(i + 1) ? 'border-copper bg-raised' : 'border-transparent hover:bg-raised'}`}>
        <span className="text-dim w-5 text-right select-none shrink-0">{i + 1}</span><span className="whitespace-pre">{l || ' '}</span></button>)}</div></div>
  if (q.type === 'predict') return <><input dir="ltr" aria-label="الناتج المتوقع" placeholder="اكتب الناتج" disabled={locked} value={(value as string) ?? ''} onChange={e => onChange(e.target.value)} className="font-mono max-w-md block" autoComplete="off" />{right && <p className="mt-2">الصح: <code className="ic">{right.accept[0]}</code></p>}</>
  if (q.type === 'short') return <><textarea aria-label="إجابتك" rows={4} disabled={locked} value={(value as string) ?? ''} onChange={e => onChange(e.target.value)} placeholder="اكتب بكلامك" maxLength={4000} />{right && <p className="mt-2"><strong>إجابة نموذجية:</strong> {right.model}</p>}</>
  const opts: [any, string][] = q.type === 'truefalse' ? [[true, 'صح'], [false, 'غلط']] : q.options.map((o, i) => [i, o])
  return <div className="grid gap-2" role={many ? 'group' : 'radiogroup'} aria-label="الاختيارات">{opts.map(([v, label]) =>
    <button key={String(v)} type="button" role={many ? 'checkbox' : 'radio'} aria-checked={picked(v)} disabled={locked} onClick={() => pick(v)} className={`flex gap-3 items-start text-start border rounded px-4 py-3 min-h-11 disabled:opacity-100 ${tint(v)}`}>
      <span aria-hidden className={`mt-1.5 size-4 shrink-0 border-2 ${many ? 'rounded-sm' : 'rounded-full'} ${picked(v) ? 'bg-copper border-copper' : 'border-dim'}`} /><span className="flex-1 min-w-0 text-right" dir={dirOf(label)}><Inline>{label}</Inline></span>{mark(v)}</button>)}</div>
}
export function Prompt({ q, n, children }: { q: Q; n?: number; children?: ReactNode }) {
  return <><div className="flex flex-wrap gap-2 mb-2 text-sm text-dim items-center"><span>{n ? `سؤال ${n}` : ''}</span><span className="chip">{QTYPE[q.type]}</span><span className="chip">{DIFF[q.difficulty]}</span>{children}</div>
    <Md className="font-medium text-[1.05rem] mb-4">{q.prompt}</Md>
    {q.code && q.type !== 'config' && <pre className="codebox border border-line rounded-md p-4 mb-4" tabIndex={0}><Highlighted code={q.code} lang="bash" /></pre>}</>
}
export function Explain({ r }: { r: any }) {
  return <div className="mt-4 ps-4 border-s-3 space-y-2" style={{ borderColor: r.score >= .7 ? 'var(--good)' : 'var(--bad)' }}>
    <p className="font-semibold">{r.score === 1 ? 'إجابة صح' : r.score > 0 ? `إجابة جزئية: ${Math.round(r.score * 100)}%` : 'مش صح'}</p>
    {r.notes?.map((n: string, i: number) => <p key={i}>{n}</p>)}
    <Md>{r.explanation}</Md>
    {r.misconception && <p><strong className="font-semibold">غلطة شائعة:</strong> <Inline>{r.misconception}</Inline></p>}
    {r.criteria && r.score < 1 && <p className="text-dim text-sm">التصحيح: {r.criteria}</p>}
  </div>
}
export function PracticeQuestion({ q, n, source = 'lesson', onDone }: { q: Q; n?: number; source?: string; onDone?: () => void }) {
  const [value, setValue] = useState<Value>(null)
  const [result, setResult] = useState<any>(null)
  const act = useAction()
  const empty = value === null || value === '' || (Array.isArray(value) && !value.length)
  return <article className="panel p-5">
    <Prompt q={q} n={n}>{q.best !== undefined && q.best !== null && !result && <span className={q.best >= .7 ? 'text-good' : 'text-bad'}>{q.best >= .7 ? 'جاوبته صح قبل كده' : 'لسه محتاج مراجعة'}</span>}</Prompt>
    <AnswerInput q={q} value={value} onChange={setValue} locked={!!result} right={result?.answer} />
    {result ? <><Explain r={result} /><button className="btn btn-sm mt-4" onClick={() => { setResult(null); setValue(null) }}>جاوب من جديد</button></>
      : <button className="btn btn-main mt-4" disabled={empty || act.busy} onClick={() => act.run(async () => { setResult(await api(`/questions/${q.slug}/answer?source=${source}`, 'POST', { value })); onDone?.() })}>تحقق من الإجابة</button>}
    <Problem text={act.error} />
  </article>
}
