import hljs from 'highlight.js/lib/core'
import bash from 'highlight.js/lib/languages/bash'
import dockerfile from 'highlight.js/lib/languages/dockerfile'
import ini from 'highlight.js/lib/languages/ini'
import json from 'highlight.js/lib/languages/json'
import markdown from 'highlight.js/lib/languages/markdown'
import python from 'highlight.js/lib/languages/python'
import yaml from 'highlight.js/lib/languages/yaml'
import { useMemo, useState } from 'react'
import { Inline } from './ui'

Object.entries({ bash, dockerfile, ini, json, markdown, python, yaml }).forEach(([n, l]) => hljs.registerLanguage(n, l))
hljs.registerAliases(['hcl', 'toml'], { languageName: 'ini' })

export function Copy({ text }: { text: string }) {
  const [state, set] = useState('انسخ')
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); set('اتنسخ') } catch { set('حدد وانسخ') }
    setTimeout(() => set('انسخ'), 1600)
  }
  return <button type="button" onClick={copy} className="text-sm text-dim hover:text-ink min-h-9 px-2" aria-live="polite">{state}</button>
}
export function Highlighted({ code, lang }: { code: string; lang: string }) {
  // highlight.js escapes its input, so this HTML only ever contains its own <span> tags.
  const html = useMemo(() => hljs.getLanguage(lang) ? hljs.highlight(code.trimEnd(), { language: lang }).value : null, [code, lang])
  return html === null ? <code>{code.trimEnd()}</code> : <code dangerouslySetInnerHTML={{ __html: html }} />
}
export function Code({ code, lang = 'bash', title = '', notes = [] }: { code: string; lang?: string; title?: string; notes?: string[] }) {
  return <figure className="border border-line rounded-md overflow-hidden">
    <figcaption className="flex justify-between items-center bg-panel border-b border-line ps-4 pe-2"><span className="text-sm text-dim" dir="ltr">{title || lang}</span><Copy text={code} /></figcaption>
    <pre className="codebox p-4" tabIndex={0}><Highlighted code={code} lang={lang} /></pre>
    {notes.length > 0 && <ul className="border-t border-line bg-panel px-4 py-3 space-y-1.5 text-[.95rem]">{notes.map((n, i) => <li key={i}><Inline>{n}</Inline></li>)}</ul>}
  </figure>
}
