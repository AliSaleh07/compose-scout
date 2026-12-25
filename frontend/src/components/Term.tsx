import { FitAddon } from '@xterm/addon-fit'
import { Terminal } from '@xterm/xterm'
import '@xterm/xterm/css/xterm.css'
import { useEffect, useRef, useState } from 'react'
import { api } from '../lib/api'

/** Browser terminal for one lab session. Give it a new `epoch` to reconnect after a reset. */
export default function Term({ session, epoch }: { session: string; epoch: number }) {
  const box = useRef<HTMLDivElement>(null)
  const [state, setState] = useState<'connecting' | 'open' | 'closed'>('connecting')
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    const css = getComputedStyle(document.documentElement), v = (n: string) => css.getPropertyValue(n).trim()
    const term = new Terminal({ fontFamily: "'IBM Plex Mono', monospace", fontSize: 14, cursorBlink: true, scrollback: 4000, screenReaderMode: true,
      theme: { background: v('--code'), foreground: v('--ink'), cursor: v('--copper'), selectionBackground: v('--line') } })
    const fit = new FitAddon()
    term.loadAddon(fit)
    term.open(box.current!)
    let ws: WebSocket | null = null, dead = false
    const send = (m: object) => { if (ws?.readyState === WebSocket.OPEN) ws.send(JSON.stringify(m)) }
    const resize = () => { try { fit.fit() } catch { return } send({ t: 'r', rows: term.rows, cols: term.cols }) }
    const ro = new ResizeObserver(resize)
    ro.observe(box.current!)
    term.onData(d => { for (let i = 0; i < d.length; i += 4096) send({ t: 'i', d: d.slice(i, i + 4096) }) })
    setState('connecting')
    api<{ ticket: string }>(`/labs/sessions/${session}/ticket`, 'POST').then(({ ticket }) => {
      if (dead) return
      ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/terminal`)
      ws.binaryType = 'arraybuffer'
      ws.onopen = () => { ws!.send(JSON.stringify({ ticket })); setTimeout(resize, 150); setState('open'); term.focus() }
      ws.onmessage = e => term.write(new Uint8Array(e.data))
      ws.onclose = () => { if (!dead) setState('closed') }
    }).catch(() => { if (!dead) setState('closed') })
    return () => { dead = true; ro.disconnect(); ws?.close(); term.dispose() }
  }, [session, epoch, attempt])
  return <div className="relative h-full" dir="ltr">
    <div ref={box} className="h-full overflow-hidden" style={{ background: 'var(--code)' }} />
    {state !== 'open' && <div className="absolute inset-0 grid place-content-center text-center gap-3 bg-bg/85" dir="rtl" role="status">{state === 'connecting' ? 'بنوصّل الـ terminal…' : <><p>الاتصال بالـ terminal اتقطع.</p><button className="btn btn-main" onClick={() => setAttempt(a => a + 1)}>وصّل تاني</button></>}</div>}
  </div>
}
