import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router'
import { useUser } from '../App'
import { Bar, Load, Page, Problem, useAction } from '../components/ui'
import { api } from '../lib/api'
import { count, minutes } from '../lib/util'

export default function Dashboard() {
  const { user } = useUser()
  const nav = useNavigate()
  const act = useAction()
  const q = useQuery({ queryKey: ['dashboard'], queryFn: () => api('/dashboard') })
  const diagnose = () => act.run(async () => { const e = await api('/exams', 'POST', { kind: 'diagnostic' }); nav(`/exams/${e.id}`) })
  return <Page title={user.name ? `أهلًا يا ${user.name}` : 'أهلًا بيك'}><Load q={q}>{d => {
    const peak = Math.max(...d.days.map((x: any) => x.seconds), 1800)
    return <div className="grid gap-8">
      {!d.diagnosed && <section className="border-2 border-copper rounded-md p-5 md:p-7"><h2>ابدأ بتحديد مستواك</h2>
        <p className="mt-1 max-w-[60ch]">22 سؤال، اتنين من كل مسار، ومن غير وقت محدد. النتيجة بتحدد نقط الضعف واللي تتخطاه. "معرفش" إجابة مفيدة: سيب السؤال فاضي.</p>
        <button className="btn btn-main mt-4" disabled={act.busy} onClick={diagnose}>ابدأ التحديد</button><Problem text={act.error} /></section>}
      <div className="grid lg:grid-cols-[1.6fr_1fr] gap-6 items-start">
        <section className="panel p-5 md:p-7">{d.next ? <><p className="text-dim">{d.next.reason === 'resume' ? 'كمّل من مكان ما وقفت' : 'الدرس الجاي'} في {d.next.track}</p>
          <h2 className="text-[1.5rem] mt-1">{d.next.title}</h2><p className="mt-2 max-w-[58ch]">{d.next.summary}</p>
          <Link to={`/lessons/${d.next.slug}`} className={`btn mt-5 ${d.diagnosed ? 'btn-main' : ''}`}>{d.next.reason === 'resume' ? 'كمّل الدرس' : 'افتح الدرس'}</Link><span className="text-dim ms-4">{d.next.minutes} دقيقة</span></>
          : <><h2>خلّصت كل الدروس الموجودة</h2><p className="mt-1">ثبّت اللي اتعلمته بمشروع أو امتحان عملي.</p><Link to="/projects" className="btn mt-4">افتح المشاريع</Link></>}</section>
        <section className="panel p-5"><h3>النهارده</h3>
          <p className="mt-2 mb-2">{minutes(d.today_seconds)} من {d.daily_minutes} دقيقة</p><Bar value={d.today_seconds / 60 / d.daily_minutes} label="هدف النهارده" />
          <p className="mt-4 text-dim">{d.streak ? `${count(d.streak, 'يوم', 'يومين', 'أيام', 'يوم')} ورا بعض` : 'ذاكر 5 دقايق عشان تبدأ سلسلة أيام.'}</p></section>
      </div>
      {d.recommendations.length > 0 && <section><h2 className="mb-3">مراجعة مقترحة ليك</h2><ul className="panel divide-y divide-line">{d.recommendations.map((r: any) => <li key={r.title}><Link to={r.to} className="block px-5 py-3.5 no-underline hover:bg-raised"><span className="font-semibold">{r.title}</span><span className="block text-dim">{r.why}</span></Link></li>)}</ul></section>}
      <section><h2>آخر 12 أسبوع</h2><p className="text-dim mb-3">طول العمود = وقت المذاكرة في اليوم.</p>
        <div className="flex items-end gap-[3px] h-24 border-b border-line" dir="ltr" role="img" aria-label={`ذاكرت ${d.days.filter((x: any) => x.seconds).length} يوم من آخر 84`}>{d.days.map((x: any) => <span key={x.day} title={`${x.day}: ${minutes(x.seconds)}`} className="flex-1 bg-copper min-h-px" style={{ height: `${x.seconds / peak * 100}%`, opacity: x.seconds ? 1 : .3 }} />)}</div></section>
    </div>
  }}</Load></Page>
}
