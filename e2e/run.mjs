// Drives the real app in a real browser. Usage: BASE=http://127.0.0.1:8088 EMAIL=.. PASSWORD=.. node e2e/run.mjs [screenshot-dir]
import { createRequire } from 'node:module'
import { mkdirSync } from 'node:fs'
const { chromium } = createRequire(import.meta.url)('playwright')
const { BASE = 'http://127.0.0.1:8088', EMAIL, PASSWORD } = process.env
const out = process.argv[2]; if (out) mkdirSync(out, { recursive: true })
const b = await chromium.launch(), problems = []
const watch = p => { p.on('pageerror', e => problems.push('page error: ' + e.message)); p.on('console', m => m.type() === 'error' && !/401/.test(m.text()) && problems.push(`console: ${m.text()} @ ${p.url()}`)) }
const ctx = await b.newContext({ viewport: { width: 1366, height: 850 }, deviceScaleFactor: 1, locale: 'ar-EG' })
const p = await ctx.newPage(); watch(p); p.setDefaultTimeout(12000)
const shot = async (n, full) => out && p.screenshot({ path: `${out}/${n}.png`, fullPage: !!full })
const ok = (c, m) => { if (!c) throw new Error('FAILED: ' + m); console.log('ok  ', m) }
const settled = () => p.waitForFunction(() => document.querySelector('h1') && !document.body.innerText.includes('بنحمّل…') && document.fonts.status === 'loaded')
const go = async u => { await p.goto(BASE + u); await settled(); await p.waitForTimeout(200) }
try {
  await go('/'); await shot('login')
  await p.fill('input[type=email]', EMAIL); await p.fill('input[type=password]', 'wrong-password-1'); await p.click('button:has-text("ادخل")')
  await p.getByRole('alert').waitFor(); ok(true, 'wrong password shows an error')
  await p.fill('input[type=password]', PASSWORD); await p.click('button:has-text("ادخل")')
  await p.getByRole('heading', { level: 1, name: /أهلًا/ }).waitFor(); await p.getByText('النهارده').first().waitFor(); await shot('dashboard'); ok(true, 'login opens the dashboard')
  await p.reload(); await p.getByRole('heading', { level: 1, name: /أهلًا/ }).waitFor(); ok(true, 'session survives a reload')

  for (;;) { await go('/exams'); const open = p.locator('main li a:has-text("مفتوح")').first(); if (!await open.count()) break; await open.click(); await p.click('button:has-text("سلّم الامتحان")'); await p.click('button:has-text("أيوه، سلّم")'); await p.getByText('حد النجاح').waitFor() }
  await go('/tracks'); ok(await p.locator('main a h2').count() === 11, 'track map lists 11 tracks'); await shot('tracks', true)
  await go('/courses?q=OverlayFS'); ok(await p.locator('main ol li').count() === 1, 'catalog search'); await go('/courses'); await shot('courses')

  await go('/lessons/container-is-a-process'); await shot('lesson-top')
  await p.click('button:has-text("شغّل الخطوات")'); await p.getByText('خطوة 2 من 5').waitFor(); await shot('diagram-playing'); ok(true, 'diagram steps play')
  await p.locator('svg g.node').first().click(); ok(await p.getByText('بيحوّل الأمر لـ HTTP request').isVisible(), 'diagram node opens its detail')
  await p.click('button:has-text("اعرض الناتج")'); ok(true, 'terminal prediction reveals'); await shot('lesson-full', true)
  ok(await p.getByRole('button', { name: 'اقفل الدرس' }).isDisabled(), 'lesson cannot be closed before the questions')
  const q = p.locator('#quiz article').first()
  await q.getByRole('radio', { name: 'runc' }).click(); await q.getByRole('button', { name: 'تحقق' }).click(); await q.getByText('مش صح').waitFor(); await shot('question-wrong')
  await q.getByRole('button', { name: 'جاوب من جديد' }).click(); await q.getByRole('radio', { name: 'containerd-shim' }).click(); await q.getByRole('button', { name: 'تحقق' }).click(); await q.getByText('إجابة صح', { exact: true }).waitFor(); ok(true, 'wrong then right answer, with explanation')
  await p.locator('textarea[placeholder*="لزميل"]').fill('ملاحظة تجريبية ' + Date.now()); await p.getByText('اتحفظت').waitFor(); ok(true, 'notes autosave')

  await go('/labs/net-refused'); await p.getByRole('button', { name: /^ابدأ (المعمل|من جديد)/ }).click(); await p.locator('.xterm').waitFor({ timeout: 30000 })
  const screen = p.locator('.xterm-rows'), type = async s => { await p.locator('.xterm').click(); await p.keyboard.type(s + '\n') }
  await p.waitForFunction(() => document.querySelector('.xterm-rows')?.textContent.includes('student@lab'), null, { timeout: 15000 })
  await type('ss -Hltn'); await p.waitForFunction(() => document.querySelector('.xterm-rows').textContent.includes('127.0.0.2:8008')); ok(true, 'browser terminal reaches the sandbox'); await shot('lab')
  await p.click('button:has-text("تلميح")'); await p.getByText('مين بيوريك').waitFor(); ok(true, 'hint revealed')
  await p.click('button:has-text("افحص الحل")'); await p.locator('li:has-text("لسه:")').first().waitFor(); ok(true, 'unsolved lab is reported unsolved')
  await type("echo 127.0.0.2:8008 > ~/listening; cd ~/svc; ./stop.sh; printf 'BIND=127.0.0.1\\nPORT=8080\\n' > app.conf; ./start.sh; echo do''ne"); await p.waitForFunction(() => document.querySelector('.xterm-rows').textContent.includes('done'))
  await p.click('button:has-text("افحص الحل")'); await p.getByRole('heading', { name: 'بعد الحل' }).waitFor(); ok(true, 'solving in the browser passes the lab and opens the debrief'); await shot('lab-passed')
  await p.click('button:has-text("Reset")'); await p.click('button:has-text("امسح شغلي")'); await p.waitForFunction(() => !document.querySelector('.xterm-rows')?.textContent.includes('listening') && document.querySelector('.xterm-rows')?.textContent.includes('student@lab'), null, { timeout: 25000 }); ok(true, 'reset gives a clean machine')
  await go('/terminal'); await p.locator('.xterm').waitFor(); ok(true, 'terminal page finds the running lab')
  await go('/labs/net-refused'); await p.click('button:has-text("اقفل البيئة")'); await p.click('button:has-text("ابدأ من جديد")', { trial: true }); ok(true, 'lab stops')

  await go('/exams'); await shot('exams'); await p.selectOption('select >> nth=0', 'docker'); await p.fill('input[type=number]', '25'); await p.click('button:has-text("ابدأ الامتحان")'); await p.getByRole('timer').waitFor()
  await p.locator('[role=radio]').first().click(); await p.locator('textarea').first().fill('الـ kernel مشترك'); await p.waitForTimeout(900); await p.reload(); await p.getByText('جاوبت 2 من').waitFor(); ok(true, 'exam answers survive a reload'); await shot('exam')
  await p.click('button:has-text("سلّم الامتحان")'); await p.click('button:has-text("أيوه، سلّم")'); await p.getByText('حد النجاح 70%').waitFor(); await shot('exam-result'); ok(true, 'exam submits and shows explanations')

  await go('/flashcards'); await p.click('button:has-text("اكشف الإجابة")'); await shot('cards'); await p.keyboard.press('3'); await p.getByText('بطاقة 2 من').waitFor(); ok(true, 'flashcard review by keyboard')
  await go('/projects'); await p.locator('main li button').first().click(); await p.locator('input[placeholder*="github"]').first().waitFor(); if (await p.getByText('افتح المرحلة تاني').count()) { await p.getByText('افتح المرحلة تاني').first().click(); await p.waitForFunction(() => !document.body.innerText.includes('افتح المرحلة تاني')) } await p.locator('input[placeholder*="github"]').first().fill('https://github.com/x/y/pull/1'); await p.click('button:has-text("اقفل المرحلة") >> nth=0'); await p.getByText('افتح المرحلة تاني').waitFor(); await shot('project'); ok(true, 'project milestone closes with evidence')
  await go('/analytics'); await shot('analytics', true); await go('/history'); ok(await p.getByText('نجحت في معمل').count() > 0, 'history records the lab')

  await go('/admin'); await p.locator('main li button').first().click(); await p.getByLabel('معاينة').waitFor(); await shot('admin-editor'); ok(true, 'lesson editor with preview')
  await p.click('button:has-text("رجوع")'); await p.fill('input[placeholder="my-new-item"]', 'e2e-lesson'); await p.click('button:has-text("أضف")'); await p.click('button:has-text("احفظ")'); await p.getByText('اتحفظ').waitFor(); await p.click('button:has-text("مسح")'); await p.click('button:has-text("امسح نهائي")'); await p.locator('main li button').first().waitFor(); ok(true, 'admin creates and deletes a lesson')
  await p.click('button:has-text("حالة النظام")'); await p.getByText('PostgreSQL').waitFor(); ok(await p.getByText('فيه مشكلة').count() === 0, 'health is green'); await shot('health')

  await go('/settings'); await p.click('button:has-text("فاتح")'); await go('/lessons/cgroups-limits'); await shot('light'); ok(await p.evaluate(() => document.documentElement.dataset.theme) === 'light', 'light theme persists')
  await p.evaluate(() => localStorage.setItem('theme', 'dark'))
  await p.setViewportSize({ width: 390, height: 844 })
  for (const u of ['/', '/tracks', '/courses', '/lessons/docker-networking', '/labs', '/labs/net-refused', '/exams', '/flashcards', '/projects', '/analytics', '/history', '/settings', '/admin']) { await go(u); const w = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth); if (w > 0) problems.push(`mobile overflow ${w}px on ${u}`); if (['/', '/tracks', '/lessons/docker-networking'].includes(u)) await shot('m' + u.replaceAll('/', '-')) }
  await p.click('button:has-text("المزيد")'); await shot('m-menu'); ok(true, 'mobile pages')
  await go('/settings'); await p.click('button:has-text("تسجيل الخروج")'); await p.getByRole('heading', { name: 'تسجيل الدخول' }).waitFor(); await p.reload(); await p.getByRole('heading', { name: 'تسجيل الدخول' }).waitFor(); ok(true, 'logout sticks')
} catch (e) { console.log(String(e).slice(0, 700)); await p.screenshot({ path: `${out ?? '.'}/failure.png` }); problems.push('stopped early') }
await b.close(); console.log(problems.length ? 'PROBLEMS\n' + [...new Set(problems)].join('\n') : 'no console errors, no overflow'); process.exit(problems.length ? 1 : 0)
