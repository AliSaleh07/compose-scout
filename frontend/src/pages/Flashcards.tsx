import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { Bar, Empty, Err, Inline, Loading, Page, Problem, useAction } from '../components/ui'
import { api } from '../lib/api'
import { useTracks } from './Tracks'

const GRADES = ['نسيتها', 'بصعوبة', 'افتكرتها', 'سهلة']
export default function Flashcards() {
  const tracks = useTracks(), qc = useQueryClient(), act = useAction()
  const [track, setTrack] = useState('')
  const [deck, setDeck] = useState<any>(null)
  const [error, setError] = useState<unknown>(null)
  const [i, setI] = useState(0)
  const [flip, setFlip] = useState(false)
  const load = (t = track) => { setDeck(null); setError(null); setI(0); setFlip(false); api(`/cards${t ? `?track=${t}` : ''}`).then(setDeck, setError) }
  useEffect(() => { load(track) }, [track]) // eslint-disable-line
  const card = deck?.cards[i]
  const rate = (g: number) => act.run(async () => { await api(`/cards/${card.slug}/review`, 'POST', { grade: g }); if (g === 0) setDeck({ ...deck, cards: [...deck.cards, card] }); setFlip(false); setI(i + 1); qc.invalidateQueries({ queryKey: ['dashboard'] }) })
  useEffect(() => {
    const k = (e: KeyboardEvent) => { if ((e.target as HTMLElement).closest('select, input, a, button') || !card || act.busy) return; if (e.key === ' ') { e.preventDefault(); setFlip(true) } else if (flip && '1234'.includes(e.key)) rate(+e.key - 1) }
    addEventListener('keydown', k); return () => removeEventListener('keydown', k)
  })
  return <Page title="البطاقات" intro="افتكر الإجابة الأول وبعدها اكشفها. اللي بتنساه بيرجعلك بسرعة، واللي بتعرفه بيبعد." actions={<label className="w-52"><span className="sr-only">المسار</span><select value={track} onChange={e => setTrack(e.target.value)}><option value="">كل المسارات</option>{(tracks.data ?? []).map(t => <option key={t.slug} value={t.slug}>{t.title}</option>)}</select></label>}>
    {error ? <Err error={error} /> : !deck ? <Loading /> : !deck.cards.length ? <Empty title="مفيش مراجعة دلوقتي">{deck.scheduled ? `عندك ${deck.scheduled} بطاقة ليها ميعاد جاي.` : 'المسار ده مفيهوش بطاقات.'}</Empty>
      : !card ? <Empty title="خلصت مراجعة النهارده"><p>راجعت {deck.cards.length} بطاقة.</p><button className="btn btn-main mt-4" onClick={() => load()}>شوف لو فيه تاني</button> <Link className="btn mt-4" to="/">الرئيسية</Link></Empty>
      : <div className="max-w-2xl mx-auto"><Bar value={i / deck.cards.length} label="التقدم في المراجعة" /><p className="text-dim text-sm mt-2 mb-4">بطاقة {i + 1} من {deck.cards.length}{card.new && '، جديدة'}</p>
        <div className="panel min-h-72 p-7 md:p-10 grid content-center gap-5 text-[1.2rem]"><p className="font-semibold"><Inline>{card.front}</Inline></p>{flip && <p className="border-t border-line pt-5" aria-live="polite"><Inline>{card.back}</Inline></p>}</div>
        {flip ? <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 mt-4">{GRADES.map((g, n) => <button key={g} className="btn" disabled={act.busy} onClick={() => rate(n)}>{g} <kbd className="text-dim text-sm max-sm:hidden">{n + 1}</kbd></button>)}</div> : <button className="btn btn-main w-full mt-4" onClick={() => setFlip(true)}>اكشف الإجابة</button>}<Problem text={act.error} /></div>}
  </Page>
}
