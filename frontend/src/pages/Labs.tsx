import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { Load, Page } from '../components/ui'
import { api } from '../lib/api'
import { count, DIFF } from '../lib/util'

export const LabsOff = () => <div className="border border-copper rounded-md p-4 mb-6"><p className="font-semibold">المعامل مقفولة على السيرفر ده</p><p>الشرح والمهام ظاهرين، بس تشغيل البيئة محتاج الـ labs profile. الخطوات في ملف <code className="ic">docs/DEPLOY.md</code>.</p></div>
export default function Labs() {
  const q = useQuery({ queryKey: ['labs'], queryFn: () => api('/labs') })
  return <Page title="المعامل" intro="كل معمل بيئة Linux معزولة ومن غير إنترنت، بتتمسح لما تخلص. اكسر براحتك."><Load q={q}>{d => <>{!d.enabled && <LabsOff />}
    <ul className="panel divide-y divide-line">{d.labs.map((l: any) => <li key={l.slug}><Link to={`/labs/${l.slug}`} className="grid sm:grid-cols-[9rem_1fr_auto] gap-x-5 gap-y-0.5 px-5 py-4 no-underline hover:bg-raised items-baseline"><span className="text-dim">{l.area}</span><span className="font-semibold">{l.title}</span><span className="text-sm text-dim">{l.passed ? <strong className="text-good">نجحت</strong> : l.tries ? 'بدأته' : DIFF[l.difficulty]}، {l.minutes} د، {count(l.tasks, 'مهمة', 'مهمتين', 'مهام', 'مهمة')}</span></Link></li>)}</ul></>}</Load></Page>
}
