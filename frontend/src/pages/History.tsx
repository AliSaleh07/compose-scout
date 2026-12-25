import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { Empty, Load, Page } from '../components/ui'
import { api } from '../lib/api'
import { pct, when } from '../lib/util'

const K: Record<string, string> = { opened: 'فتحت درس', completed: 'خلّصت درس', exam: 'امتحان', lab: 'بدأت معمل', lab_passed: 'نجحت في معمل' }
export default function History() {
  const q = useQuery({ queryKey: ['history'], queryFn: () => api<any[]>('/history'), staleTime: 0 })
  return <Page title="سجل التعلم"><Load q={q}>{xs => xs.length ? <ol className="panel divide-y divide-line">{xs.map((x, i) => <li key={i}><Link to={x.to} className="grid grid-cols-[1fr_auto] sm:grid-cols-[9rem_1fr_auto] gap-x-4 px-5 py-3 no-underline hover:bg-raised"><span className={`max-sm:col-span-2 ${['completed', 'lab_passed'].includes(x.kind) ? 'text-good' : 'text-dim'}`}>{K[x.kind]}</span><span>{x.title}{x.score !== undefined && ` (${pct(x.score)})`}</span><time className="text-dim text-sm" dateTime={x.at}>{when(x.at)}</time></Link></li>)}</ol> : <Empty title="السجل فاضي">أول درس تفتحه هيظهر هنا.</Empty>}</Load></Page>
}
