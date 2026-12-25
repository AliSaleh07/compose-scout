import { useQueryClient } from '@tanstack/react-query'
import { createContext, lazy, Suspense, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { Link, NavLink, Route, Routes, useLocation } from 'react-router'
import { Empty, Loading, Page } from './components/ui'
import { api, refresh, setSignedOut } from './lib/api'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import { Catalog, Tracks } from './pages/Tracks'

const Lesson = lazy(() => import('./pages/Lesson'))
const Labs = lazy(() => import('./pages/Labs'))
const Lab = lazy(() => import('./pages/Lab'))
const Exams = lazy(() => import('./pages/Exams'))
const Exam = lazy(() => import('./pages/Exam'))
const Flashcards = lazy(() => import('./pages/Flashcards'))
const Projects = lazy(() => import('./pages/Projects'))
const Analytics = lazy(() => import('./pages/Analytics'))
const History = lazy(() => import('./pages/History'))
const Settings = lazy(() => import('./pages/Settings'))
const Admin = lazy(() => import('./pages/Admin'))
const TerminalPage = lazy(() => import('./pages/TerminalPage'))

export type User = { id: number; email: string; name: string; is_admin: boolean; settings: any }
const Ctx = createContext<{ user: User; setUser: (u: User | null) => void }>(null!)
export const useUser = () => useContext(Ctx)

const NAV: [string, string][] = [['/', 'الرئيسية'], ['/tracks', 'المسارات'], ['/courses', 'الكورسات'], ['/labs', 'المعامل'], ['/terminal', 'الـ Terminal'], ['/exams', 'الامتحانات'], ['/flashcards', 'البطاقات'], ['/projects', 'المشاريع'], ['/analytics', 'التحليلات'], ['/history', 'السجل'], ['/settings', 'الإعدادات']]
const TABS = ['/', '/tracks', '/labs', '/flashcards']

function Shell({ children }: { children: ReactNode }) {
  const { user } = useUser()
  const [menu, setMenu] = useState(false)
  const { pathname } = useLocation()
  const main = useRef<HTMLElement>(null)
  const first = useRef(true)
  useEffect(() => { setMenu(false); window.scrollTo(0, 0); if (first.current) first.current = false; else main.current?.focus({ preventScroll: true }) }, [pathname])
  useEffect(() => { const esc = (e: KeyboardEvent) => e.key === 'Escape' && setMenu(false); addEventListener('keydown', esc); return () => removeEventListener('keydown', esc) }, [])
  const links = user.is_admin ? [...NAV, ['/admin', 'الإدارة'] as [string, string]] : NAV
  const item = ({ isActive }: { isActive: boolean }) => `block px-5 py-2.5 border-s-3 ${isActive ? 'border-copper bg-raised font-semibold' : 'border-transparent text-dim hover:text-ink'}`
  return <div className="md:grid md:grid-cols-[13.5rem_minmax(0,1fr)] min-h-dvh">
    <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-copper focus:text-onc focus:p-3">روح للمحتوى</a>
    <nav aria-label="القائمة الرئيسية" className="hidden md:block border-e border-line bg-panel"><div className="sticky top-0 max-h-dvh overflow-y-auto py-5">
      <Link to="/" className="flex items-center gap-2.5 px-5 mb-5 no-underline font-head font-semibold" dir="ltr"><img src="/icon.svg" alt="" className="size-8" />Cyber Academy</Link>
      {links.map(([to, t]) => <NavLink key={to} to={to} end={to === '/'} className={item}>{t}</NavLink>)}</div></nav>
    <main id="main" ref={main} tabIndex={-1} className="min-w-0 pb-24 md:pb-10 outline-none"><Suspense fallback={<Loading />}>{children}</Suspense></main>
    <nav aria-label="قائمة الموبايل" className="md:hidden fixed bottom-0 inset-x-0 z-30 bg-panel border-t border-line pb-[env(safe-area-inset-bottom)]">
      {menu && <div className="border-b border-line grid grid-cols-2 max-h-[60dvh] overflow-y-auto">{links.filter(([to]) => !TABS.includes(to)).map(([to, t]) => <NavLink key={to} to={to} className={item}>{t}</NavLink>)}</div>}
      <div className="grid grid-cols-5">{links.filter(([to]) => TABS.includes(to)).map(([to, t]) => <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => `text-center py-3.5 text-sm border-t-3 ${isActive ? 'border-copper font-semibold' : 'border-transparent text-dim'}`}>{t}</NavLink>)}
        <button aria-expanded={menu} onClick={() => setMenu(!menu)} className="text-sm text-dim border-t-3 border-transparent">{menu ? 'اقفل' : 'المزيد'}</button></div></nav>
  </div>
}
export default function App() {
  const [user, setUser] = useState<User | null | undefined>(undefined)
  const qc = useQueryClient()
  useEffect(() => {
    setSignedOut(() => { qc.clear(); setUser(null) })
    refresh().then(async ok => setUser(ok ? await api<User>('/auth/me') : null)).catch(() => setUser(null))
  }, [qc])
  if (user === undefined) return <Loading />
  if (!user) return <Login onDone={setUser} />
  return <Ctx.Provider value={{ user, setUser }}><Shell><Routes>
    <Route path="/" element={<Dashboard />} /><Route path="/tracks" element={<Tracks />} /><Route path="/courses" element={<Catalog />} />
    <Route path="/lessons/:slug" element={<Lesson />} /><Route path="/labs" element={<Labs />} /><Route path="/labs/:slug" element={<Lab />} /><Route path="/terminal" element={<TerminalPage />} />
    <Route path="/exams" element={<Exams />} /><Route path="/exams/:id" element={<Exam />} /><Route path="/flashcards" element={<Flashcards />} /><Route path="/projects" element={<Projects />} />
    <Route path="/analytics" element={<Analytics />} /><Route path="/history" element={<History />} /><Route path="/settings" element={<Settings />} />{user.is_admin && <Route path="/admin" element={<Admin />} />}
    <Route path="*" element={<Page title="الصفحة دي مش موجودة"><Empty title="الرابط غلط أو المحتوى اتشال"><Link className="link" to="/">ارجع للرئيسية</Link></Empty></Page>} />
  </Routes></Shell></Ctx.Provider>
}
