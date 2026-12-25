export const dirOf = (s: string) => (/[\u0600-\u06ff]/.test(s) ? 'rtl' : 'ltr')
export const pct = (n: number | null | undefined) => `${Math.round((n ?? 0) * 100)}%`
export const minutes = (sec: number) => sec < 3600 ? `${Math.round(sec / 60)} دقيقة` : `${(sec / 3600).toFixed(1)} ساعة`
export const when = (d: string) => new Intl.DateTimeFormat('ar-EG-u-nu-latn', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }).format(new Date(d))
export const count = (n: number, one: string, two: string, few: string, many = one) => n === 1 ? one : n === 2 ? two : n >= 3 && n <= 10 ? `${n} ${few}` : `${n} ${many}`
export const LEVEL: Record<string, { label: string; color: string }> = {
  unseen: { label: 'لسه', color: 'transparent' }, learning: { label: 'بتتعلمه', color: 'var(--info)' },
  proficient: { label: 'كويس', color: 'color-mix(in oklab, var(--copper) 55%, var(--panel))' }, mastered: { label: 'مُتقن', color: 'var(--copper)' },
}
export const DIFF = ['', 'سهل', 'متوسط', 'متقدم', 'صعب', 'خبير']
export const QTYPE: Record<string, string> = { mcq: 'اختيار واحد', multi: 'أكتر من اختيار', truefalse: 'صح أو غلط', short: 'إجابة قصيرة', predict: 'توقّع الناتج', config: 'تحليل إعدادات', troubleshoot: 'تشخيص عطل' }
