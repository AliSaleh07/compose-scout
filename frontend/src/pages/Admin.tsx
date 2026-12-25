import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Component, useEffect, useMemo, useRef, useState } from 'react'
import { Block } from '../components/Blocks'
import { Empty, Load, Page, Problem, useAction } from '../components/ui'
import { api, raw } from '../lib/api'

const TYPES: [string, string][] = [['lessons', 'الدروس'], ['tracks', 'المسارات'], ['courses', 'الكورسات'], ['modules', 'الـ modules'], ['concepts', 'المفاهيم'], ['questions', 'الأسئلة'], ['labs', 'المعامل'], ['flashcards', 'البطاقات'], ['projects', 'المشاريع']]
const NEW: Record<string, any> = {
  tracks: { title: 'مسار جديد', summary: '', why: '', prereqs: [] }, courses: { track: 'docker', title: 'كورس جديد', summary: '', level: 'intermediate' }, modules: { course: 'docker-internals', title: 'module جديد', summary: '' }, concepts: { track: 'docker', title: 'مفهوم جديد' },
  lessons: { module: 'docker-isolation', title: 'درس جديد', summary: '', minutes: 20, status: 'planned', concepts: [], blocks: [{ type: 'md', text: 'ابدأ هنا.' }], references: [] },
  questions: { track: 'docker', lesson_slug: null, type: 'mcq', difficulty: 2, prompt: 'السؤال؟', options: ['أ', 'ب'], answer: { value: 0 }, explanation: 'اكتب ليه الإجابة دي صح.', misconception: '', concepts: ['docker-build'] },
  labs: { track: 'linux', title: 'معمل جديد', area: 'Linux', difficulty: 2, minutes: 20, scenario: 'المطلوب…', tasks: [{ id: 'first', title: 'اعمل ملف ~/done', hints: ['touch'] }], setup: '', check: '@task("first")\ndef _():\n    return os.path.exists(H + "/done"), "دوّر على الملف في مجلدك."\n', debrief: '', concepts: ['linux-fd'] },
  flashcards: { track: 'docker', front: '', back: '', concepts: [] }, projects: { track: 'docker', title: 'مشروع جديد', brief: '', requirements: [], milestones: [{ id: 'one', title: 'المرحلة الأولى', text: '', accept: [] }], rubric: [] },
}
// Long text is awkward inside JSON, so these fields get their own editors.
const TEXT: Record<string, [string, string, boolean][]> = { labs: [['scenario', 'السيناريو', false], ['setup', 'تجهيز البيئة (bash)', true], ['check', 'الفحص (Python)', true], ['debrief', 'بعد الحل', false]], questions: [['prompt', 'السؤال', false], ['code', 'الكود', true], ['explanation', 'الشرح', false]] }

export default function Admin() {
  const [tab, setTab] = useState('content')
  return <Page title="الإدارة"><div className="flex flex-wrap gap-2 mb-6" role="tablist">{[['content', 'المحتوى'], ['files', 'الصور والنقل'], ['health', 'حالة النظام']].map(([k, t]) => <button key={k} role="tab" aria-selected={tab === k} className={`btn ${tab === k ? 'btn-main' : ''}`} onClick={() => setTab(k)}>{t}</button>)}</div>{tab === 'content' ? <Content /> : tab === 'files' ? <Files /> : <Health />}</Page>
}
function Content() {
  const [type, setType] = useState('lessons'), [sel, setSel] = useState<{ slug: string; fresh: boolean } | null>(null), [find, setFind] = useState(''), [slug, setSlug] = useState('')
  const q = useQuery({ queryKey: ['admin', type], queryFn: () => api<any[]>(`/admin/content/${type}`) })
  const valid = /^[a-z0-9][a-z0-9-]{1,118}$/.test(slug)
  if (sel) return <Editor key={type + sel.slug} type={type} {...sel} close={() => setSel(null)} />
  return <><div className="grid sm:grid-cols-2 gap-3 mb-4"><label className="grid gap-1">النوع<select value={type} onChange={e => setType(e.target.value)}>{TYPES.map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label><label className="grid gap-1">بحث<input type="search" value={find} onChange={e => setFind(e.target.value)} /></label></div>
    <form className="flex gap-2 mb-5 items-end" onSubmit={e => { e.preventDefault(); if (valid) { setSel({ slug, fresh: true }); setSlug('') } }}><label className="grid gap-1 flex-1">معرّف العنصر الجديد (حروف إنجليزي صغيرة وأرقام و-)<input dir="ltr" value={slug} onChange={e => setSlug(e.target.value)} placeholder="my-new-item" /></label><button className="btn btn-main" disabled={!valid}>أضف</button></form>
    <Load q={q}>{rows => { const xs = rows.filter(r => (r.slug + r.label).toLowerCase().includes(find.toLowerCase())); return xs.length ? <ul className="panel divide-y divide-line">{xs.map(r => <li key={r.slug}><button className="w-full text-start px-5 py-3 hover:bg-raised flex flex-wrap justify-between gap-x-4" onClick={() => setSel({ slug: r.slug, fresh: false })}><span className="line-clamp-1 flex-1 min-w-48">{r.label.replace(/[`*]/g, '')}</span><span className="text-dim text-sm"><code dir="ltr">{r.slug}</code>{r.status === 'planned' && '، لسه متكتبش'}{r.edited && '، معدّل'}</span></button></li>)}</ul> : <Empty title="مفيش نتائج">غيّر البحث أو أضف عنصر جديد.</Empty> }}</Load></>
}
function Editor({ type, slug, fresh, close }: { type: string; slug: string; fresh: boolean; close: () => void }) {
  const qc = useQueryClient(), act = useAction()
  const [row, setRow] = useState<any>(null), [text, setText] = useState(''), [ok, setOk] = useState(false), [del, setDel] = useState(false), [isNew, setIsNew] = useState(fresh)
  const fields = TEXT[type] ?? []
  const show = (r: any) => { setRow(r); setText(JSON.stringify(Object.fromEntries(Object.entries(r).filter(([k]) => !fields.some(f => f[0] === k))), null, 2)) }
  useEffect(() => { if (fresh) show({ slug, order: 999, ...NEW[type] }); else act.run(async () => show(await api(`/admin/content/${type}/${slug}`))) }, []) // eslint-disable-line
  const parsed = useMemo(() => { try { return { v: JSON.parse(text), e: '' } } catch (e) { return { v: null, e: text ? (e as Error).message : '' } } }, [text])
  const save = () => act.run(async () => { const body = { ...parsed.v, ...Object.fromEntries(fields.map(([k]) => [k, row[k] ?? ''])) }; show(await api(`/admin/content/${type}/${slug}${isNew ? '?create=true' : ''}`, 'PUT', body)); setIsNew(false); setOk(true); setTimeout(() => setOk(false), 2500); qc.invalidateQueries() })
  if (!row) return <><button className="btn btn-sm mb-4" onClick={close}>رجوع</button><Problem text={act.error} /></>
  return <div className="grid gap-4"><div className="flex flex-wrap gap-2 items-center"><button className="btn btn-sm" onClick={close}>رجوع</button><code className="ic">{slug}</code><span className="ms-auto flex items-center gap-2"><span role="status" className="text-good">{ok && 'اتحفظ'}</span>{!isNew && (del ? <><button className="btn btn-sm border-bad" onClick={() => act.run(async () => { await api(`/admin/content/${type}/${slug}`, 'DELETE'); qc.invalidateQueries(); close() })}>امسح نهائي مع اللي تحته</button><button className="btn btn-sm" onClick={() => setDel(false)}>لأ</button></> : <button className="btn btn-sm" onClick={() => setDel(true)}>مسح</button>)}<button className="btn btn-main btn-sm" disabled={!parsed.v || act.busy} onClick={save}>احفظ</button></span></div>
    <Problem text={act.error} />{parsed.e && <p className="text-bad" dir="ltr">{parsed.e}</p>}
    {fields.map(([k, label, mono]) => <label key={k} className="grid gap-1">{label}<textarea rows={mono ? 10 : 4} dir={mono ? 'ltr' : 'auto'} spellCheck={!mono} className={mono ? 'font-mono text-sm' : ''} value={row[k] ?? ''} onChange={e => setRow({ ...row, [k]: e.target.value })} /></label>)}
    <div className={type === 'lessons' ? 'grid xl:grid-cols-2 gap-6' : ''}><label className="grid gap-1 content-start">البيانات (JSON)<textarea dir="ltr" spellCheck={false} rows={type === 'lessons' ? 32 : 18} className="font-mono text-sm leading-relaxed" value={text} onChange={e => setText(e.target.value)} /></label>
      {type === 'lessons' && <section aria-label="معاينة" className="min-w-0"><p className="mb-1">معاينة</p><div className="border border-line rounded-md p-5 grid gap-6 max-h-[80dvh] overflow-y-auto">{(parsed.v?.blocks ?? []).map((b: any, i: number) => <Safe key={i + JSON.stringify(b)} b={b} />)}</div></section>}</div></div>
}
/** Half-typed blocks may miss fields; the preview says so instead of taking the page down. */
class Safe extends Component<{ b: any }, { bad: boolean }> {
  state = { bad: false }
  static getDerivedStateFromError() { return { bad: true } }
  render() { const b = { notes: [], hints: [], nodes: [], edges: [], frames: [], items: [], rows: [], head: [], steps: [], title: '', text: '', code: '', ...this.props.b }; return this.state.bad ? <p className="text-bad">الجزء ده ناقص حقول.</p> : <Block b={{ ...b, nodes: b.nodes.map((n: any) => ({ w: 150, h: 56, kind: 'box', sub: '', detail: '', ...n })) }} /> }
}
function Files() {
  const qc = useQueryClient(), up = useAction(), imp = useAction(), exp = useAction()
  const q = useQuery({ queryKey: ['assets'], queryFn: () => api<any[]>('/admin/assets') })
  const [label, setLabel] = useState(''), [msg, setMsg] = useState('')
  const f1 = useRef<HTMLInputElement>(null), f2 = useRef<HTMLInputElement>(null)
  const send = async (path: string, el: HTMLInputElement, extra: Record<string, string> = {}) => { const b = new FormData(); b.append('file', el.files![0]); Object.entries(extra).forEach(([k, v]) => b.append(k, v)); const r = await raw(path, { method: 'POST', body: b }); el.value = ''; return r.json() }
  return <div className="grid gap-8"><section className="panel p-5"><h2>نقل المحتوى</h2><p className="text-dim mb-4">ملف JSON واحد فيه كل المحتوى، من غير سجلات تقدمك. الاستيراد بيتنفذ كله أو ميتنفذش.</p><div className="flex flex-wrap gap-3"><button className="btn" disabled={exp.busy} onClick={() => exp.run(async () => { const b = await (await raw('/admin/export')).blob(); const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = 'academy-content.json'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000) })}>نزّل المحتوى</button><button className="btn" disabled={imp.busy} onClick={() => f1.current!.click()}>{imp.busy ? 'بنستورد…' : 'استورد ملف'}</button><input ref={f1} type="file" accept="application/json,.json" hidden onChange={e => imp.run(async () => { setMsg(''); const r = await send('/admin/import', e.target); setMsg(`اتضاف ${r.created} واتحدّث ${r.updated}.`); qc.invalidateQueries() })} /></div><p role="status" className="text-good mt-2">{msg}</p><Problem text={imp.error || exp.error} /></section>
    <section className="panel p-5"><h2>الصور</h2><p className="text-dim mb-4">PNG أو JPEG أو WebP أو GIF، لحد 5MB. استخدم الرابط في block نوعه <code className="ic">image</code>.</p><div className="flex flex-wrap gap-3 items-end"><label className="grid gap-1 flex-1 min-w-52">وصف الصورة<input value={label} onChange={e => setLabel(e.target.value)} maxLength={200} /></label><button className="btn btn-main" disabled={up.busy} onClick={() => f2.current!.click()}>ارفع صورة</button><input ref={f2} type="file" accept="image/png,image/jpeg,image/webp,image/gif" hidden onChange={e => up.run(async () => { await send('/admin/assets', e.target, { label }); setLabel(''); qc.invalidateQueries({ queryKey: ['assets'] }) })} /></div><Problem text={up.error} />
      <Load q={q}>{xs => xs.length ? <ul className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4 mt-5">{xs.map(a => <li key={a.filename} className="border border-line rounded overflow-hidden"><img src={a.url} alt={a.label} className="h-32 w-full object-contain bg-bg" /><p className="px-3 pt-2 text-sm">{a.label}</p><code className="block px-3 pb-2 text-xs break-all text-dim" dir="ltr">{a.url}</code></li>)}</ul> : <p className="text-dim mt-4">لسه مفيش صور.</p>}</Load></section></div>
}
function Health() {
  const q = useQuery({ queryKey: ['health'], queryFn: () => api('/admin/health'), refetchInterval: 15_000 })
  const mb = (n: number) => n > 1e9 ? `${(n / 1e9).toFixed(1)} GB` : `${(n / 1e6).toFixed(1)} MB`
  return <Load q={q}>{h => { const l = h.labs, low = h.disk.free_bytes / h.disk.total_bytes < .1
    const rows: [string, boolean | null, string][] = [['قاعدة البيانات', true, `PostgreSQL ${h.database.version}، ${mb(h.database.size_bytes)}، migration ${h.database.migration}`], ['الديسك', !low, `فاضي ${mb(h.disk.free_bytes)} من ${mb(h.disk.total_bytes)}`], ['المعامل', l.enabled ? l.ok && l.image_ready : null, !l.enabled ? 'مش مفعّلة' : !l.ok ? l.error : !l.image_ready ? 'الـ sandbox image مش مبنية. شغّل build الأول.' : `Docker ${l.docker}، runtime ${l.runtime}، شغال ${l.sessions} من ${l.max_sessions}`]]
    return <><ul className="panel divide-y divide-line">{rows.map(([t, ok, v]) => <li key={t} className="px-5 py-3.5 grid sm:grid-cols-[9rem_6rem_1fr] gap-x-4"><strong className="font-semibold">{t}</strong><span className={ok === null ? 'text-dim' : ok ? 'text-good' : 'text-bad'}>{ok === null ? 'مقفولة' : ok ? 'سليم' : 'فيه مشكلة'}</span><span>{v}</span></li>)}</ul><h2 className="mt-8 mb-3">المحتوى</h2><ul className="flex flex-wrap gap-2">{TYPES.map(([k, t]) => <li key={k} className="chip py-1">{t}: {h.content[k]}</li>)}</ul></> }}</Load>
}
