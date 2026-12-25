import { useState, type FormEvent } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { useUser } from '../App'
import { Page, Problem, useAction } from '../components/ui'
import { api, setAccess } from '../lib/api'

const store = (k: string, v: string) => { try { localStorage.setItem(k, v) } catch { /* private window: applies to this visit only */ } }
export default function Settings() {
  const { user, setUser } = useUser(), qc = useQueryClient()
  const prof = useAction(), pass = useAction()
  const [name, setName] = useState(user.name), [goal, setGoal] = useState(user.settings.daily_minutes ?? 45)
  const [theme, setTheme] = useState(document.documentElement.dataset.theme ?? 'dark'), [font, setFont] = useState(parseInt(document.documentElement.style.fontSize) || 100)
  const [cur, setCur] = useState(''), [next, setNext] = useState(''), [ok, setOk] = useState('')
  const saveProfile = (e: FormEvent) => { e.preventDefault(); prof.run(async () => { setUser(await api('/auth/me', 'PATCH', { name, settings: { daily_minutes: goal } })); qc.invalidateQueries({ queryKey: ['dashboard'] }); setOk('profile') }) }
  const savePass = (e: FormEvent) => { e.preventDefault(); pass.run(async () => { setOk(''); const r = await api('/auth/password', 'POST', { current: cur, new: next }); setAccess(r.access_token); setCur(''); setNext(''); setOk('pass') }) }
  return <Page title="الإعدادات"><div className="grid gap-6 max-w-xl">
    <form onSubmit={saveProfile} className="panel p-5 grid gap-4"><h2>حسابك</h2><label className="grid gap-1">الاسم<input value={name} maxLength={120} onChange={e => setName(e.target.value)} /></label><label className="grid gap-1">هدف المذاكرة في اليوم (بالدقايق)<input type="number" min={5} max={600} value={goal} onChange={e => setGoal(+e.target.value)} /></label><div className="flex items-center gap-3"><button className="btn btn-main" disabled={prof.busy}>احفظ</button><span role="status" className="text-good">{ok === 'profile' && 'اتحفظ'}</span></div><Problem text={prof.error} /></form>
    <section className="panel p-5 grid gap-4"><h2>العرض</h2><div className="flex gap-2" role="group" aria-label="الألوان">{[['dark', 'غامق'], ['light', 'فاتح']].map(([k, t]) => <button key={k} aria-pressed={theme === k} className={`btn flex-1 ${theme === k ? 'btn-main' : ''}`} onClick={() => { setTheme(k); document.documentElement.dataset.theme = k; store('theme', k) }}>{t}</button>)}</div>
      <label className="grid gap-1">حجم الخط: {font}%<input type="range" min={90} max={130} step={5} value={font} onChange={e => { setFont(+e.target.value); document.documentElement.style.fontSize = `${e.target.value}%`; store('font', e.target.value) }} className="p-0 accent-[var(--copper)]" /></label></section>
    <form onSubmit={savePass} className="panel p-5 grid gap-4"><h2>كلمة السر</h2><input type="text" autoComplete="username" value={user.email} readOnly hidden /><label className="grid gap-1">الحالية<input type="password" dir="ltr" required autoComplete="current-password" value={cur} onChange={e => setCur(e.target.value)} /></label><label className="grid gap-1">الجديدة (12 حرف على الأقل)<input type="password" dir="ltr" required minLength={12} autoComplete="new-password" value={next} onChange={e => setNext(e.target.value)} /></label><button className="btn" disabled={pass.busy}>غيّر كلمة السر</button><p role="status" className="text-good">{ok === 'pass' && 'اتغيرت، وباقي الأجهزة خرجت.'}</p><Problem text={pass.error} /></form>
    <button className="btn justify-self-start" onClick={async () => { try { await api('/auth/logout', 'POST') } finally { setAccess(null); qc.clear(); setUser(null) } }}>تسجيل الخروج</button></div></Page>
}
