import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { Empty, Inline, Load, Page } from '../components/ui'
import { api } from '../lib/api'
import { count, LEVEL, minutes, pct, when } from '../lib/util'

export default function Analytics() {
  const q = useQuery({ queryKey: ['analytics'], queryFn: () => api('/analytics') })
  return <Page title="التحليلات" intro="المفهوم بيبقى مُتقن لما تجاوب 3 أسئلة أو أكتر بدرجة 85%، وتنجح في معمله لو ليه معمل. فتح الدرس مبيتحسبش."><Load q={q}>{d => {
    const t = d.totals, groups: Record<string, any[]> = {}
    d.skills.forEach((s: any) => (groups[s.track_title] ??= []).push(s))
    return <div className="grid gap-10">
      <dl className="grid grid-cols-2 lg:grid-cols-4 panel divide-line max-lg:divide-y lg:divide-x lg:divide-x-reverse">{[['وقت المذاكرة', minutes(t.seconds)], ['دروس خلصت', `${t.lessons_done} من ${t.lessons_ready}`], ['دقة الإجابات', t.answers ? `${pct(t.accuracy)} في ${t.answers}` : 'لسه مفيش'], ['معامل نجحت', `${t.labs_passed} من ${t.labs_total}`]].map(([k, v]) => <div key={k} className="p-4"><dt className="text-dim">{k}</dt><dd className="font-head font-semibold text-[1.2rem]">{v}</dd></div>)}</dl>
      <div className="grid lg:grid-cols-2 gap-8"><section><h2 className="mb-3">أضعف المفاهيم</h2>{d.weak.length ? <ul className="panel divide-y divide-line">{d.weak.map((w: any) => <li key={w.slug} className="px-5 py-3 flex justify-between items-center gap-3"><span>{w.title}<span className="block text-dim text-sm">{pct(w.score)} في {count(w.questions, 'سؤال', 'سؤالين', 'أسئلة', 'سؤال')}</span></span><Link className="btn btn-sm" to={`/exams?concept=${w.slug}`}>اختبره</Link></li>)}</ul> : <Empty title={t.answers ? 'مفيش مفهوم تحت 70%' : 'لسه مفيش بيانات'}>{!t.answers && 'جاوب أسئلة أو اعمل تحديد مستوى.'}</Empty>}</section>
        <section><h2 className="mb-3">غلطات متكررة</h2>{d.mistakes.length ? <ul className="panel divide-y divide-line">{d.mistakes.map((m: any) => <li key={m.slug} className="px-5 py-3"><p className="line-clamp-2"><Inline>{m.prompt}</Inline></p><p className="text-dim text-sm">غلطت فيه {count(m.misses, 'مرة', 'مرتين', 'مرات', 'مرة')}. {m.lesson && <Link className="link" to={`/lessons/${m.lesson}`}>راجع الدرس</Link>}</p></li>)}</ul> : <Empty title="مفيش غلطات متكررة">بيظهر هنا السؤال اللي تغلط فيه مرتين وآخر إجابة ليه لسه غلط.</Empty>}</section></div>
      {d.exams.length > 0 && <section><h2 className="mb-3">درجات الامتحانات</h2><ExamChart xs={d.exams.slice(-20)} /></section>}
      <section><h2 className="mb-3">المهارات</h2><div className="grid gap-5">{Object.entries(groups).map(([name, ss]) => <div key={name} className="panel overflow-x-auto"><table className="w-full min-w-[34rem]"><caption className="text-start px-5 py-3 font-head font-semibold bg-raised">{name}</caption><thead className="sr-only"><tr><th>المفهوم</th><th>المستوى</th><th>الدرجة</th><th>المعمل</th></tr></thead><tbody>{ss.map(s => <tr key={s.slug} className="border-t border-line"><td className="px-5 py-2.5">{s.title}</td><td className="w-32"><span className="flex items-center gap-2"><i className="size-3 border border-line" style={{ background: LEVEL[s.level].color }} />{LEVEL[s.level].label}</span></td><td className="w-36 text-dim">{s.questions ? `${pct(s.score)} (${count(s.questions, 'سؤال', 'سؤالين', 'أسئلة', 'سؤال')})` : 'مفيش إجابات'}</td><td className="w-32 text-dim">{!s.lab_required ? 'من غير معمل' : s.lab_passed ? 'نجحت' : 'ناقص المعمل'}</td></tr>)}</tbody></table></div>)}</div></section></div>
  }}</Load></Page>
}
function ExamChart({ xs }: { xs: any[] }) {
  const W = 700, H = 200, x = (i: number) => xs.length === 1 ? W / 2 : 45 + i * (W - 70) / (xs.length - 1), y = (s: number) => 15 + (1 - s) * (H - 35)
  return <div className="panel p-3 overflow-x-auto" dir="ltr"><svg viewBox={`0 0 ${W} ${H}`} className="w-full min-w-[30rem]" role="img" aria-label={`درجات آخر ${xs.length} امتحانات: ${xs.map(e => pct(e.score)).join('، ')}`}>
    {[0, .7, 1].map(s => <g key={s}><line x1="40" x2={W - 15} y1={y(s)} y2={y(s)} stroke="var(--line)" strokeDasharray={s === .7 ? '5 5' : undefined} /><text x="34" y={y(s) + 4} textAnchor="end" fontSize="12" fill="var(--dim)">{pct(s)}</text></g>)}
    <polyline points={xs.map((e, i) => `${x(i)},${y(e.score)}`).join(' ')} fill="none" stroke="var(--copper)" strokeWidth="2" />{xs.map((e, i) => <circle key={e.id} cx={x(i)} cy={y(e.score)} r="5" fill="var(--copper)"><title>{e.title}: {pct(e.score)}, {when(e.at)}</title></circle>)}</svg></div>
}
