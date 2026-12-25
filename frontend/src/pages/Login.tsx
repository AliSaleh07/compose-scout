import { useState, type FormEvent } from 'react'
import { Problem, useAction } from '../components/ui'
import { api, setAccess } from '../lib/api'

export default function Login({ onDone }: { onDone: (u: any) => void }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const act = useAction()
  const go = (e: FormEvent) => { e.preventDefault(); act.run(async () => { const r = await api('/auth/login', 'POST', { email, password }); setAccess(r.access_token); onDone(r.user) }) }
  return <main className="min-h-dvh grid place-items-center p-4 blueprint">
    <form onSubmit={go} className="panel w-full max-w-sm p-6 md:p-8 grid gap-4">
      <div dir="ltr" className="flex items-center gap-3 font-head font-semibold text-xl justify-end"><img src="/icon.svg" alt="" className="size-10" />Cyber Academy</div>
      <h1 className="text-[1.3rem]">تسجيل الدخول</h1>
      <label className="grid gap-1">الإيميل<input type="email" dir="ltr" required autoComplete="username" value={email} onChange={e => setEmail(e.target.value)} /></label>
      <label className="grid gap-1">كلمة السر<input type="password" dir="ltr" required autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} /></label>
      <button className="btn btn-main" disabled={act.busy}>{act.busy ? 'بندخّلك…' : 'ادخل'}</button><Problem text={act.error} />
    </form></main>
}
