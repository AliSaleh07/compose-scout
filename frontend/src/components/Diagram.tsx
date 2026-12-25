import { useEffect, useState } from 'react'
import { Inline } from './ui'

type Node = { id: string; label: string; sub: string; detail: string; x: number; y: number; w: number; h: number; kind: string }
type Edge = { a: string; b: string; label: string; dashed: boolean }
type Frame = { text: string; nodes: string[]; edges: number[] }
export type DiagramT = { title: string; width: number; height: number; nodes: Node[]; edges: Edge[]; frames: Frame[] }

/** Point where the line from the node's centre towards (tx, ty) leaves its box. */
function border(n: Node, tx: number, ty: number, gap = 0) {
  const cx = n.x + n.w / 2, cy = n.y + n.h / 2, dx = tx - cx, dy = ty - cy
  const k = Math.min(dx ? (n.w / 2 + gap) / Math.abs(dx) : Infinity, dy ? (n.h / 2 + gap) / Math.abs(dy) : Infinity, 1)
  return [cx + dx * k, cy + dy * k]
}
export function Diagram({ d }: { d: DiagramT }) {
  const [frame, setFrame] = useState(-1)
  const [open, setOpen] = useState<string | null>(null)
  const [playing, setPlaying] = useState(false)
  useEffect(() => {
    if (!playing) return
    if (frame >= d.frames.length - 1) { const t = setTimeout(() => setPlaying(false), 2600); return () => clearTimeout(t) }
    const t = setTimeout(() => setFrame(f => f + 1), frame < 0 ? 0 : 2800)
    return () => clearTimeout(t)
  }, [playing, frame, d.frames.length])
  const by = Object.fromEntries(d.nodes.map(n => [n.id, n]))
  const f = d.frames[frame]
  const sel = open ? by[open] : null
  return <figure className="panel overflow-hidden">
    {d.title && <figcaption className="px-4 pt-3 font-head font-semibold">{d.title}</figcaption>}
    <div className="overflow-x-auto blueprint" tabIndex={0} role="group" aria-label={`رسم: ${d.title}`}>
      <svg viewBox={`0 0 ${d.width} ${d.height}`} className="block mx-auto w-full" style={{ minWidth: Math.min(d.width, 660), maxWidth: d.width * 1.15 }} direction="ltr">
        <defs><marker id="arr" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0 8 4 0 8z" fill="context-stroke" /></marker></defs>
        {d.edges.map((e, i) => {
          const a = by[e.a], b = by[e.b], on = f?.edges.includes(i)
          const [x1, y1] = border(a, b.x + b.w / 2, b.y + b.h / 2), [x2, y2] = border(b, a.x + a.w / 2, a.y + a.h / 2, 3)
          return <line key={i} x1={x1} y1={y1} x2={x2} y2={y2} markerEnd="url(#arr)" className={`edge ${on ? 'flow' : ''}`} strokeWidth={on ? 2.6 : 1.5}
            stroke={on ? 'var(--copper)' : 'var(--dim)'} strokeDasharray={on ? undefined : e.dashed ? '4 5' : undefined} opacity={f && !on ? .3 : 1} />
        })}
        {d.nodes.map(n => {
          const on = f?.nodes.includes(n.id), actor = n.kind === 'actor', store = n.kind === 'store'
          return <g key={n.id} className="node" role="button" tabIndex={0} aria-label={`${n.label}. ${n.sub}`} aria-pressed={open === n.id} opacity={f && !on ? .4 : 1}
            onClick={() => setOpen(open === n.id ? null : n.id)} onKeyDown={k => { if (k.key === 'Enter' || k.key === ' ') { k.preventDefault(); setOpen(open === n.id ? null : n.id) } }}>
            <rect x={n.x} y={n.y} width={n.w} height={n.h} rx={actor ? n.h / 2 : 4} fill={store ? 'var(--raised)' : 'var(--panel)'} stroke={on || open === n.id ? 'var(--copper)' : 'var(--line)'} strokeWidth={on || open === n.id ? 2.4 : 1.4} strokeDasharray={n.kind === 'boundary' ? '6 4' : undefined} />
            <text x={n.x + n.w / 2} y={n.y + n.h / 2 + (n.sub ? -4 : 5)} textAnchor="middle" fill="var(--ink)" fontSize="14" fontWeight="600">{n.label}</text>
            {n.sub && <text x={n.x + n.w / 2} y={n.y + n.h / 2 + 15} textAnchor="middle" fill="var(--dim)" fontSize="11.5">{n.sub}</text>}
          </g>
        })}
        {d.edges.map((e, i) => {
          if (!e.label) return null
          const a = by[e.a], b = by[e.b], p = border(a, b.x + b.w / 2, b.y + b.h / 2), q = border(b, a.x + a.w / 2, a.y + a.h / 2)
          const flat = Math.abs(p[1] - q[1]) < 12, x = (p[0] + q[0]) / 2, y = (p[1] + q[1]) / 2 - (flat ? 9 : -4)
          return <text key={i} x={x} y={y} textAnchor="middle" fontSize="11.5" fill="var(--ink)" stroke="var(--panel)" strokeWidth="4" paintOrder="stroke">{e.label}</text>
        })}
      </svg>
    </div>
    <div className="border-t border-line px-4 py-3">
      <div aria-live="polite" className="min-h-14">{sel ? <p><strong>{sel.label}:</strong> <Inline>{sel.detail || 'مفيش تفاصيل إضافية.'}</Inline></p> : f ? <p><Inline>{f.text}</Inline></p> : <p className="text-dim">اضغط على أي جزء عشان تعرف دوره{d.frames.length > 0 && '، أو امشي مع الخطوات'}.</p>}</div>
      {d.frames.length > 0 && <div className="flex flex-wrap items-center gap-2 mt-2">
        <button className="btn btn-sm" onClick={() => { setOpen(null); if (playing) setPlaying(false); else { setFrame(-1); setPlaying(true) } }}>{playing ? 'وقّف' : 'شغّل الخطوات'}</button>
        <button className="btn btn-sm" disabled={frame <= 0} onClick={() => { setPlaying(false); setOpen(null); setFrame(frame - 1) }}>السابق</button>
        <button className="btn btn-sm" disabled={frame >= d.frames.length - 1} onClick={() => { setPlaying(false); setOpen(null); setFrame(frame + 1) }}>التالي</button>
        {frame >= 0 && <><span className="text-dim text-sm">خطوة {frame + 1} من {d.frames.length}</span><button className="btn btn-sm" onClick={() => { setPlaying(false); setFrame(-1) }}>اعرض الكل</button></>}
      </div>}
    </div>
  </figure>
}
