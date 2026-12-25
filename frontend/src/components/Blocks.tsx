import { useState } from 'react'
import { dirOf } from '../lib/util'
import { Code, Copy, Highlighted } from './Code'
import { Diagram } from './Diagram'
import { Inline, Md } from './ui'

const TONE: Record<string, [string, string]> = { note: ['ملاحظة', 'var(--info)'], warn: ['خد بالك', 'var(--copper)'], security: ['أمان', 'var(--bad)'], production: ['في production', 'var(--good)'] }

function Terminal({ b }: { b: any }) {
  const [shown, setShown] = useState<Record<number, boolean>>({})
  return <figure className="border border-line rounded-md overflow-hidden">
    <figcaption className="bg-panel border-b border-line px-4 py-2 flex flex-wrap justify-between gap-2"><span className="font-head font-semibold">{b.title || 'Terminal'}</span><span className="text-dim text-sm">الناتج مثال، والأرقام عندك هتختلف</span></figcaption>
    <ol>{b.steps.map((s: any, i: number) => {
      const hidden = s.guess && !shown[i]
      return <li key={i} className="border-t border-line first:border-t-0">
        <div className="codebox flex items-start justify-between gap-2 ps-4 pe-1 py-2"><pre className="whitespace-pre-wrap [overflow-wrap:anywhere] py-1"><span className="text-copper select-none">$ </span><Highlighted code={s.cmd} lang="bash" /></pre><Copy text={s.cmd} /></div>
        {hidden ? <div className="px-4 py-3 bg-panel"><p><strong>توقّع الأول:</strong> <Inline>{s.guess}</Inline></p><button className="btn btn-sm mt-2" onClick={() => setShown({ ...shown, [i]: true })}>اعرض الناتج</button></div>
          : <>{s.out && <pre className="codebox px-4 pb-3 text-dim" tabIndex={0}>{s.out}</pre>}{s.why && <p className="bg-panel px-4 py-2.5 text-[.95rem]"><Inline>{s.why}</Inline></p>}</>}
      </li>
    })}</ol>
  </figure>
}
function Challenge({ b }: { b: any }) {
  const [n, setN] = useState(0)
  return <section className="border-2 border-copper rounded-md p-5">
    <h3>{b.title}</h3><Md className="mt-2">{b.text}</Md>
    {b.hints.slice(0, n).map((h: string, i: number) => <p key={i} className="mt-3 ps-3 border-s-2 border-line"><Inline>{h}</Inline></p>)}
    {n < b.hints.length && <button className="btn btn-sm mt-4" onClick={() => setN(n + 1)}>{n ? 'تلميح كمان' : 'محتاج تلميح'}</button>}
  </section>
}
function Compare({ b }: { b: any }) {
  const [after, setAfter] = useState(false)
  return <div>
    <div className="md:hidden flex gap-2 mb-2" role="group" aria-label="مقارنة"><button className={`btn btn-sm flex-1 ${after ? '' : 'btn-main'}`} aria-pressed={!after} onClick={() => setAfter(false)}>قبل</button><button className={`btn btn-sm flex-1 ${after ? 'btn-main' : ''}`} aria-pressed={after} onClick={() => setAfter(true)}>بعد</button></div>
    <div className="grid md:grid-cols-2 gap-3 items-start">{[[b.before_title, b.before, 'var(--bad)', !after], [b.after_title, b.after, 'var(--good)', after]].map(([t, c, color, show]: any) =>
      <div key={t} className={`min-w-0 border border-line rounded-md overflow-hidden ${show ? '' : 'max-md:hidden'}`}><div className="flex justify-between items-center bg-panel ps-4 pe-2 border-t-3" style={{ borderTopColor: color }}><span className="text-[.95rem]"><Inline>{t}</Inline></span><Copy text={c} /></div><pre className="codebox p-4" tabIndex={0}><Highlighted code={c} lang={b.lang} /></pre></div>)}</div>
    {b.text && <Md className="mt-3">{b.text}</Md>}
  </div>
}
export function Block({ b }: { b: any }) {
  switch (b.type) {
    case 'md': return <Md>{b.text}</Md>
    case 'code': return <Code {...b} />
    case 'terminal': return <Terminal b={b} />
    case 'diagram': return <Diagram d={b} />
    case 'compare': return <Compare b={b} />
    case 'challenge': return <Challenge b={b} />
    case 'callout': { const [name, color] = TONE[b.tone]; return <aside className="ps-4 py-1 border-s-3" style={{ borderColor: color }}><p className="font-semibold"><span style={{ color }}>{name}:</span> <Inline>{b.title}</Inline></p><Md className="mt-1">{b.text}</Md></aside> }
    case 'expand': return <details className="panel group"><summary className="cursor-pointer px-4 py-3 font-semibold marker:text-copper"><Inline>{b.title}</Inline></summary><Md className="px-4 pb-4">{b.text}</Md></details>
    case 'steps': return <section><h3 className="mb-3">{b.title}</h3><ol className="space-y-4">{b.items.map((s: any, i: number) => <li key={i} className="grid grid-cols-[2rem_1fr] gap-2"><span className="font-head font-semibold text-copper">{i + 1}</span><div className="min-w-0"><strong className="font-semibold"><Inline>{s.title}</Inline></strong>{s.text && <p><Inline>{s.text}</Inline></p>}{s.code && <div className="mt-2"><Code code={s.code} /></div>}</div></li>)}</ol></section>
    case 'table': return <figure>{b.title && <figcaption className="font-head font-semibold mb-2"><Inline>{b.title}</Inline></figcaption>}<div className="overflow-x-auto panel" tabIndex={0} role="group" aria-label={b.title || 'جدول'}><table className="w-full min-w-[32rem] text-[.95rem]"><thead><tr>{b.head.map((h: string, i: number) => <th key={i} scope="col" className="text-start px-4 py-2.5 font-semibold bg-raised"><Inline>{h}</Inline></th>)}</tr></thead><tbody>{b.rows.map((r: string[], i: number) => <tr key={i} className="border-t border-line">{r.map((c, j) => <td key={j} className="px-4 py-2.5 align-top"><span dir={dirOf(c)} className="inline-block"><Inline>{c}</Inline></span></td>)}</tr>)}</tbody></table></div></figure>
    case 'image': return <figure><img src={b.src} alt={b.alt} loading="lazy" className="rounded-md border border-line max-w-full" />{b.caption && <figcaption className="text-dim mt-2">{b.caption}</figcaption>}</figure>
    default: return null
  }
}
