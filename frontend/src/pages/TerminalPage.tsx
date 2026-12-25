import { useQueries, useQuery } from '@tanstack/react-query'
import { lazy, Suspense } from 'react'
import { Link } from 'react-router'
import { Empty, Load, Loading, Page } from '../components/ui'
import { api } from '../lib/api'

const Term = lazy(() => import('../components/Term'))
export default function TerminalPage() {
  const q = useQuery({ queryKey: ['labs'], queryFn: () => api('/labs') })
  return <Load q={q}>{d => <Active labs={d.labs.filter((l: any) => l.tries)} />}</Load>
}
function Active({ labs }: { labs: any[] }) {
  const qs = useQueries({ queries: labs.map(l => ({ queryKey: ['lab', l.slug], queryFn: () => api(`/labs/${l.slug}`), staleTime: 0 })) })
  if (qs.some(x => x.isPending)) return <Loading />
  const lab: any = qs.map(x => x.data).find((x: any) => x?.session?.active)
  if (!lab) return <Page title="الـ Terminal"><Empty title="مفيش بيئة شغالة دلوقتي"><p>الـ terminal بيفتح جوه معمل معزول، ومش على السيرفر نفسه.</p><Link to="/labs" className="btn btn-main mt-4">اختار معمل</Link></Empty></Page>
  return <div className="h-[calc(100dvh-5rem)] md:h-dvh flex flex-col"><div className="bg-panel border-b border-line px-4 py-2.5 flex justify-between items-center gap-3"><h1 className="text-[1.05rem]">{lab.title}</h1><Link to={`/labs/${lab.slug}`} className="btn btn-sm">المهام والفحص</Link></div><div className="flex-1 min-h-0"><Suspense fallback={<Loading />}><Term session={lab.session.id} epoch={0} /></Suspense></div></div>
}
