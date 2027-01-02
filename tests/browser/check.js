// Opens, clicks and measures every page in a real browser. The pages are drawn by rs_stages/ui/site.js, which pytest cannot run.
//
//   streamlit run app.py --server.port 8501
//   NODE_PATH=<folder with playwright and axe-core> node tests/browser/check.js http://127.0.0.1:8501/
//
// Nothing here depends on the day's numbers. Exit code 1 and a FAIL line for anything wrong.
const { chromium } = require('playwright'), fs = require('fs');
const AXE = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8'), SITE = process.argv[2] || 'http://127.0.0.1:8501/';
let failed = 0, count = 0;
const ok = (name, passed, seen = '') => { count++; if (!passed) { failed++; console.log('FAIL', name, seen); } };
const wait = ms => new Promise(r => setTimeout(r, ms));
const until = async test => { for (let i = 0; i < 100; i++) { if (await test()) return true; await wait(100); } return false; };

async function visit(browser, size = { width: 1300, height: 900 }) {
  const context = await browser.newContext({ viewport: size, acceptDownloads: true }), p = await context.newPage();
  p.on('pageerror', e => ok('no error in the page', false, e.message));
  const heading = () => p.evaluate(() => {
    const root = [...document.querySelectorAll('*')].find(e => e.shadowRoot?.querySelector('#app'))?.shadowRoot;
    return [...root?.querySelectorAll('h1') || []].find(h => h.offsetParent)?.textContent || '';
  }).catch(() => '');
  const top = () => p.evaluate(() => document.querySelector('[data-testid=stMain]').scrollTop);
  const open = async q => { await p.goto(SITE + q); await p.waitForSelector(/Track/.test(q) ? '.st-key-record h1' : '#app h1', { state: 'attached', timeout: 60000 }); };
  const nav = name => p.click(`nav a:has-text("${name}")`);
  return { context, p, heading, top, open, nav };
}

async function clicks(browser) {
  const { context, p, heading, top, open, nav } = await visit(browser);
  let bytes = 0; p.on('websocket', w => w.on('framereceived', f => bytes += f.payload.length));
  await open(''); await p.waitForSelector('.map'); await wait(800);
  const first = await heading();
  await p.click('.tb button:has-text("Last day")'); ok('the map switches to the last day', await heading() != first);
  const symbol = await p.getAttribute('.map i[data-s]', 'data-s');
  await p.click('.map i[data-s]'); const before = bytes, name = await p.textContent('#out b');
  await p.click('#out a'); ok('a stock opens at once', await heading() == name);
  ok('its chart follows', await until(() => p.$('#pc svg'))); ok('the address follows', p.url().includes('symbol=' + encodeURIComponent(symbol)), p.url());
  await wait(500); ok('a click does not send the data again', bytes - before < 60000, bytes - before);
  await nav('Stocks'); await until(() => /view=Stocks/.test(p.url())); await wait(900);
  await p.click('#sm'); await p.evaluate(() => document.querySelector('[data-testid=stMain]').scrollTop = 1500); await wait(100);
  const y = await top(); await p.locator('#st tbody tr').nth(25).locator('a').click(); await until(() => /symbol=/.test(p.url())); await wait(700);
  ok('a new page starts at its top', await top() == 0);
  await p.goBack(); ok('Back returns to the list', await until(async () => /BUY label/.test(await heading()))); await wait(300);
  ok('Back returns to the same place', Math.abs(await top() - y) < 60, `${y} ${await top()}`);
  await p.goBack(); ok('Back again returns to the stock', await until(async () => await heading() == name));
  await p.goBack(); ok('one Back per page', await until(async () => p.url() == SITE && await heading() != name), p.url());

  await nav('Market'); await p.click('[data-st="2"]'); const stage = parseInt(await p.textContent('#sd'));
  await nav('Stocks'); const all = parseInt(await p.textContent('#sd')); ok('a stage lists its stocks, and the menu clears it', stage > 0 && all > stage, `${stage} ${all}`);
  const [file] = await Promise.all([p.waitForEvent('download'), p.click('#csv')]); ok('the CSV holds the whole list', fs.readFileSync(await file.path(), 'utf8').split('\n').length == all + 1);
  for (const column of await p.$$eval('#st thead button', b => b.map(x => x.dataset.c))) {
    await p.click(`#st thead [data-c="${column}"]`); ok(`sorted by ${column}`, await p.$(`#st th[aria-sort] [data-c="${column}"]`) && (await p.$$('#st tbody tr')).length > 1);
  }
  for (const list of await p.$$eval('#lp option', o => o.map(x => x.value).filter(Boolean))) { await p.selectOption('#lp', list); ok(`list ${list}`, /\d+ stocks?/.test(await p.textContent('#sd')) && await p.$('#sx .pn')); }
  await p.click('[data-l=all]'); await p.selectOption('#si', { index: 1 }); const some = parseInt(await p.textContent('#sd')); ok('an industry filter', some > 0 && some < all);
  await p.fill('#q', 'tata mo'); await p.press('#q', 'Enter'); ok('the search finds part of a name', /Tata Mo/.test(await heading()), await heading());

  await nav('Market'); for (const b of ['ab', 'm3']) await p.click(`.hd2 [data-v2=${b}]`); ok('industries can be sorted', (await p.$$('#ix tbody tr')).length > 5);
  await nav('Portfolios'); await p.click('.hd button:has-text("Backtest")'); ok('the backtest is a page of its own', /backtest/i.test(await heading()), await heading());
  await p.click('#xp'); await p.click('[data-b=S3]'); ok('an experiment opens', /S3/.test(await p.textContent('#one h2')));
  await p.click('#one a:has-text("Full record")'); ok('the full record opens', await until(() => p.$('.st-key-record h1')), p.url()); await wait(1500);
  ok('with the same portfolio', /S3/.test(await p.textContent('.st-key-record')));
  await nav('Guide'); ok('and is hidden elsewhere', !await p.locator('.st-key-record h1').isVisible().catch(() => false));
  await p.fill('#gq', 'cagr'); ok('the glossary finds a word', (await p.$$('.gw')).length > 0);
  for (const n of ['Stocks', 'Market', 'Guide', 'Portfolios']) await nav(n);
  await wait(2500); ok('quick clicks end on the last page', /view=Portfolios/.test(p.url()) && await p.$('.pf'), p.url());
  await context.close();
}

/** Days that come seldom: nothing bought yet, just bought, no earlier data, no market history, and new data during a visit. */
async function rareDays(browser) {
  const { context, p, heading, open, nav } = await visit(browser);
  await open('?view=Guide');
  const states = {
    'nothing bought yet': d => { for (const k in d.P) Object.assign(d.P[k], { live: null, hold: [], done: [] }); d.S.forEach(r => { r[15] = r[16] = 0; }); d.w.sales = ''; },
    'just bought': d => { for (const k in d.P) { const l = d.P[k].live; if (l) { Object.assign(l, { days: 0, dr: null, deq: null, dn: null }); delete l.dd; delete l.rank; l.line = Object.fromEntries(Object.entries(l.line).map(([a, v]) => [a, v.slice(0, 2)])); } d.P[k].band = null; } },
    'no earlier data': d => { d.CH = []; d.hasprev = false; },
    'no market history': d => { d.B = null; d.w.breadth = { h: 'Market breadth', since: '' }; },
    'no backtest': d => { for (const k in d.P) d.P[k].past = null; },
    'no BUY stock': d => d.S.forEach(r => { if (r[4][0] == 'B') r[4] = 'HOLD'; }),
  };
  for (const [name, change] of Object.entries(states)) {
    await p.evaluate(([name, code]) => { window.whole ??= structuredClone(window.__surge.data); const d = structuredClone(window.whole); eval('(' + code + ')')(d); d.name = name; window.__surge.data = d; }, [name, change.toString()]);
    for (const page of ['Stocks', 'Today', 'Market', 'Portfolios', 'Guide']) {
      await nav(page); await until(() => p.url().includes('view=' + page)); await wait(500);
      const text = await p.evaluate(() => [...document.querySelectorAll('*')].find(e => e.shadowRoot?.querySelector('#app')).shadowRoot.querySelector('main').innerText);
      ok(`${name}: ${page}`, (await heading()).length > 5 && !/undefined|NaN|null|Infinity/.test(text), (text.match(/.{0,40}(undefined|NaN|null|Infinity).{0,40}/) || [await heading()])[0]);
      ok(`${name}: ${page} is drawn once`, (await p.$$('main#v')).length == 1);
    }
  }
  await context.close();
}

async function oldAddresses(browser) {
  const { context, p, heading, open } = await visit(browser);
  for (const [address, said] of [['?view=Movers', /Stage/], ['?view=Setups&list=VCP', /BUY label/], ['?view=Industries&industry=Healthcare', /BUY label/], ['?view=Live test', /Surge|paper/], ['?view=Clean Climb', /BUY label/],
    ['?view=Stock&symbol=NOPE', /NOPE is not/], ['?view=junk', /stocks/], ['?view=Screener&list=SELL', /BUY label/]]) { await open(address); ok(address, await until(async () => said.test(await heading())), await heading()); }
  await context.close();
}

/** Accessibility rules and sideways scrolling, at the widths of two phones, a tablet and a computer. */
async function widths(browser, list) {
  for (const width of list) {
    const context = await browser.newContext({ viewport: { width, height: 900 } });
    for (const q of ['', '?view=Stocks', '?view=Stock', '?view=Market', '?view=Portfolios', '?view=Portfolios&record=past&list=S3', '?view=Guide', '?view=Track record']) {
      const p = await context.newPage(); await p.goto(SITE + q);
      await p.waitForSelector(/Track/.test(q) ? '.st-key-record h1' : '#app h1', { state: 'attached', timeout: 60000 }); await wait(1500);
      const over = await p.evaluate(() => { const s = document.querySelector('[data-testid=stMain]'); return s.scrollWidth - s.clientWidth; });
      const wide = await p.evaluate(() => {
        const root = [...document.querySelectorAll('*')].find(e => e.shadowRoot?.querySelector('#app')).shadowRoot, found = [], pick = root.querySelector('#cp');
        const look = name => root.querySelectorAll('table').forEach(t => { const over = t.getBoundingClientRect().right - root.querySelector('main').getBoundingClientRect().right; if (over > 0.5 && !t.closest('.tw')) found.push(`${name} table .${t.className} by ${over.toFixed(0)} px`); });
        look('a');
        root.querySelectorAll('[data-k]').forEach(b => { b.click(); look(b.textContent); });
        [...pick?.options || []].filter(o => o.value).forEach(o => { pick.value = o.value; pick.dispatchEvent(new Event('change')); look(o.textContent); });
        return found;
      });
      ok(`${width} px ${q || 'Today'}: tables fit`, !wide.length, wide.join(', '));
      await p.evaluate(AXE);
      const broken = await p.evaluate(async () => (await axe.run('.stMain', { runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa'] })).violations.map(v => `${v.id}: ${v.nodes[0].target.flat().join(' ')}`));
      ok(`${width} px ${q || 'Today'}`, over <= 0 && !broken.length, `${over} px too wide; ${broken.join(' | ')}`); await p.close();
    }
    await context.close();
  }
}

(async () => {
  const browser = await chromium.launch();
  await Promise.all([clicks(browser), rareDays(browser), oldAddresses(browser), widths(browser, [320, 390]), widths(browser, [800, 1300])]);
  await browser.close(); console.log(`${count - failed} of ${count} browser checks passed`); process.exit(failed ? 1 : 0);
})().catch(e => { console.log('FAIL', e.message); process.exit(1); });
