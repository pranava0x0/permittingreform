/* Real browser acceptance checks. Requires Playwright and a local server. */
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const root = process.env.UAT_BASE || 'http://127.0.0.1:8766/';
const base = root + 'tracker.html';
(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  const results = [], errors = [];
  fs.mkdirSync("uat-screenshots", {recursive:true});
  try {
    for (const width of [375, 768, 1280]) {
      const page = await browser.newPage({ viewport: { width, height: width === 375 ? 812 : 800 }, hasTouch: width === 375 });
      page.on('pageerror', e => errors.push(e.message));
      for (const theme of ['light', 'dark']) {
        await page.goto(base);
        await page.evaluate(t => {sessionStorage.setItem('pr-theme',t);document.documentElement.dataset.theme=t;},theme);
        // Timeline and people load with the News pages (news.js); the media list loads only with Coverage and
        // Positions (media.js). Coverage loads both, so every count below can be read.
        await page.goto(base+'#/media');
        await page.waitForFunction(() => Boolean(window.PR_DATA.timeline && window.PR_DATA.media));
        const n = await page.evaluate(() => ({
          compare: window.PR_DATA.compare.groups.reduce((a, g) => a + g.rows.length, 0) + (window.PR_DATA.compare.bills ? window.PR_DATA.compare.bills.rows.length : 0),
          media: Math.min(8,window.PR_DATA.media.length), timeline: Math.min(12,window.PR_DATA.timeline.length),
          communities: window.PR_DATA.communities.pages.length, tribes: window.PR_DATA.communities.rows.filter(r=>r.page==='tribes').length, bills: window.PR_DATA.compare.bills.rows.length,
          datacenters: window.PR_DATA.datacenters.rows.length, speed: window.PR_DATA.speed.blockers.length, issues: window.PR_DATA.positions.issues.length, votes: window.PR_DATA.votes ? window.PR_DATA.votes.roll_calls.length : null,
          people: Math.min(8,window.PR_DATA.people.filter(p=>p.inside_government).length) }));
        const routes = [
          ['overview','.provisions li',10], ['bill','.index li',71],
          ['bill/sec/1106','.para',null], ['compare','.compare tbody tr:not(.row-note)',n.compare],
          ['communities','.part-card',n.communities], ['communities/tribes','.cm-row',n.tribes], ['datacenters','.cm-row',n.datacenters], ['compare/data-center-bills','.compare tbody tr',n.bills], ['speed','.speed-row',n.speed],
          ['compare/data-center-siting','.focused-comparison h3',4], ['compare/data-center-disclosure','.focused-comparison h3',4], ['compare/digital-permitting','.focused-comparison h3',4],
          ['timeline','.event',n.timeline], ['positions','.pos-issue',n.issues], ['votes','.pos-vote',n.votes], ['people','.person',n.people], ['media','.media-item',n.media], ['method','.versus dd',null]
        ];
        for (const [route, selector, expected] of routes) {
          await page.goto(base+'#/'+route);
          await page.waitForSelector(selector,{state:'attached'});
          await page.evaluate(() => document.fonts.ready);
          const count = await page.locator(selector).count();
          assert.ok(count > 0,route+' empty');
          if (expected) assert.equal(count,expected,route);
          if (route === 'overview') {
            assert.equal(await page.locator('.sh-name').innerText(), 'Permitting Reform');
            assert.ok(await page.locator('.sh-name').evaluate(el => el.getBoundingClientRect().height < parseFloat(getComputedStyle(el).lineHeight) * 1.5));
            // The lead says what the bill is and when the next vote is, then two rows (DESIGN.md, 2026-10-22); four provisions still fit the first phone screen.
            assert.ok(await page.locator('.overview-lede .summary').isVisible());
            assert.ok(await page.locator('.overview-lede .next-step').isVisible());
            if (width === 375) { const fourth = await page.locator('.provisions li').nth(3).boundingBox(); assert.ok(fourth.y + fourth.height <= page.viewportSize().height, 'four provisions on the first phone screen: '+JSON.stringify(fourth)); }
            assert.ok(await page.locator('.overview-note a[href="bill.pdf#page=1"]').isVisible());
            // One type scale on the first screen: four sizes, two weights.
            const type = await page.evaluate(() => { const s = new Set(), w = new Set();
              for (const e of document.querySelectorAll('main *')) { const r = e.getBoundingClientRect(); if (!r.width || r.top > innerHeight) continue;
                if ([...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) { const c = getComputedStyle(e); s.add(c.fontSize); w.add(c.fontWeight); } }
              return { sizes: s.size, weights: [...w].sort().join() }; });
            assert.ok(type.sizes <= 4 && type.weights === '400,700', 'overview type scale at '+width+': '+JSON.stringify(type));
            await page.locator('.provision-detail summary').first().click();
            assert.ok(await page.locator('.provision-detail .where a').first().isVisible());
            await page.locator('.provision-detail summary').first().click();
            assert.equal(await page.locator('a[href="#/compare/data-center-bills"]').count(),1);
          }
          // Sibling links share a row that fits on phones, with 44px targets (43.5 allows subpixel rounding), one current page.
          const sub = await page.evaluate(() => { const n = document.querySelector('.subtabs'); if (!n || n.hidden) return null;
            const a = [...n.querySelectorAll('a:not(.tab-menu a)')], r = a.map(x => x.getBoundingClientRect());
            return { clip: n.scrollWidth > n.clientWidth + 1, rows: new Set(r.map(b => Math.round(b.top))).size,
              short: r.filter(b => b.height < 43.5).length, current: a.filter(x => x.hasAttribute('aria-current')).length }; });
          if (sub) assert.deepEqual(sub, {clip:false,rows:1,short:0,current:1}, route+' subtabs at '+width);
          assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1),route+' overflows at '+width);
          assert.ok(!(await page.locator('#view').innerText()).includes('[object Object]'),route+' object rendered');
          const height = await page.evaluate(()=>document.documentElement.scrollHeight);
          /* Positions went from 4 to 4.75 on 2026-11-15: it gained Senate votes and Published estimates (both folded,
             both one tap from the Overview and from the jump row), and letters past the newest six moved behind a chip.
             Senate votes moved to their own page under Bill on 2026-11-18.
             Overview went from 2.5 to 2.55 on 2026-11-19: its opening line now states the last floor action and its result.
             Overview went to 2.6 on 2026-11-21: Senate passage added two status points and a timeline milestone (0.4 px over 2.55).
             Overview went to 2.7 on 2026-11-30: it gained a card with the count of what House members have said (2,158 px, 2.66 screens).
             Overview went to 3.05 on 2026-12-11: it leads with the law's provisions and a "Coming due" list of the next four agency
             deadlines (436 px); the debate, votes and status moved into one fold under More detail (2,469 px, 3.04 screens).
             Overview went to 3.1 on 2026-12-14: the page moved to law.html under the shared header (56 px) and the phone
             bottom bar's padding (60 px), less a shorter masthead (52 px); the view itself is unchanged (main 2,176 px). 2,511 px, 3.09 screens. */
          const budget = {overview:3.1,bill:2.5,compare:11,'compare/data-center-bills':4,communities:2,'communities/tribes':4,datacenters:5,speed:4,timeline:2,positions:4.75,votes:3,people:4.5,media:5};
          if (width < 1024 && budget[route]) assert.ok(height <= page.viewportSize().height * budget[route], route+' scroll budget at '+width+': '+height);
          results.push({width,theme,route,count,height});
          if (theme === 'light' && [375,1280].includes(width) && route === 'compare/data-center-bills')
            await page.screenshot({path:`uat-screenshots/${width}-${theme}-${route.replaceAll('/','-')}.png`,fullPage:false});
        }
      }
      // User paths: submit search, follow a passage, filters, theme, keyboard skip.
      await page.goto(base+'#/bill');
      await page.locator('#search-input').fill('travel more than 25 miles');
      await page.locator('.search button').click();
      await page.waitForSelector('.results mark');
      const passage = page.locator('.results a[href*="/54-"]').first();
      assert.ok(await passage.count(), 'search result links to page 54');
      await passage.click();
      await page.waitForSelector('.para.target');
      assert.ok((await page.locator('.para.target').innerText()).includes('25 miles'));
      await page.goto(base+'#/media');
      await page.locator('#media-filter').fill('zzzznoresult');
      assert.equal(await page.locator('.media-item').count(),0);
      await page.locator('#media-filter').fill('');
      assert.equal(await page.locator('.media-item').count(), await page.evaluate(()=>Math.min(8,PR_DATA.media.length)));
      // Source-type chips sit in the pinned bar; position and topic sit behind one Filters toggle, which counts what is set (DESIGN.md, 2026-10-21).
      assert.equal(await page.locator('.filter-panel').isHidden(), true);
      assert.equal(await page.locator('.filter-toggle').innerText(), 'Filters');
      await page.getByRole('group',{name:'Source type',exact:true}).getByRole('button').nth(1).click();
      assert.ok(await page.locator('.media-item').count() < await page.evaluate(()=>PR_DATA.media.length));
      await page.getByRole('group',{name:'Source type',exact:true}).getByRole('button').first().click();
      await page.locator('.filter-toggle').click();
      assert.equal(await page.locator('.filter-panel').isVisible(), true);
      await page.getByRole('group',{name:'Topic',exact:true}).getByRole('button',{name:/^Data centers/}).click();
      await page.getByRole('group',{name:'Position',exact:true}).getByRole('button',{name:'Mixed',exact:true}).click();
      assert.equal(await page.locator('.media-item').count(), await page.evaluate(()=>Math.min(8,PR_DATA.media.filter(x=>x.stance==='mixed'&&x.topics.includes('data-centers')).length)));
      assert.equal(await page.locator('.filter-toggle').innerText(), 'Filters (2)');
      await page.getByRole('group',{name:'Topic',exact:true}).getByRole('button',{name:'All topics'}).click();
      await page.getByRole('group',{name:'Position',exact:true}).getByRole('button',{name:'All positions'}).click();
      // Commentary folds by position on the bill; items from before the text was public sit in their own fold, and section links route inside the site.
      await page.goto(base+'#/media');
      await page.getByRole('group',{name:'Source type',exact:true}).getByRole('button',{name:/^Commentary/}).click();
      const folds = await page.locator('details.media-fold > summary').allInnerTexts();
      assert.ok(folds.some((t)=>/^Supports the bill/.test(t)) && folds.some((t)=>/^Opposes the bill/.test(t)) && folds.some((t)=>/^Before the text/.test(t)), folds.join('|'));
      const grouped = await page.evaluate(()=>[...document.querySelectorAll('details.media-fold > summary .chip-count')].reduce((n,e)=>n+Number(e.textContent),0));
      assert.equal(grouped, await page.evaluate(()=>PR_DATA.media.filter(x=>x.type==='analysis'||x.type==='org_statement').length));
      assert.ok(await page.evaluate(()=>[...document.querySelectorAll('.secs a')].length > 50 && [...document.querySelectorAll('.secs a')].every(a=>a.getAttribute('href').startsWith('#/'))));
      // Leaf rules (DESIGN.md 2026-11-16): fold rows are touch targets, and section and claim text keep the 75-character measure of the paragraphs beside them.
      await page.locator('details.media-fold > summary').nth(1).click();
      assert.ok(await page.evaluate(()=>{ const f=document.querySelector('details.media-fold[open]'); const lead=f.querySelector('.media-item > p'); const secs=[...f.querySelectorAll('.secs p, .sec-quotes li')];
        return f.querySelector('summary').getBoundingClientRect().height>=44 && secs.length && secs.every(e=>getComputedStyle(e).maxWidth===getComputedStyle(lead).maxWidth); }), 'commentary fold: 44 px row and 75ch measure');
      await page.getByRole('group',{name:'Source type',exact:true}).getByRole('button').first().click();
      // Long views open short (2026-12-22): the first rows and one button for the rest; the full text folds, and a cite opens it.
      await page.goto(base+'#/implementation');
      await page.waitForSelector('.imp-table tbody tr');
      assert.equal(await page.locator('.imp-table tbody tr').count(), 15);
      await page.locator('.show-rest').click();
      const allRows = await page.evaluate(()=>PR_AGENCIES.workbook.length);
      assert.equal(await page.locator('.imp-table tbody tr').count(), allRows);
      assert.equal(await page.locator('.show-rest').isHidden(), true);
      // Text cut to fit must have a way to read the rest: a short statute has no control, so it shows whole.
      assert.equal(await page.evaluate(()=>[...document.querySelectorAll('span.imp-statute')].filter(e=>e.scrollHeight>e.clientHeight+1&&getComputedStyle(e).overflow==='hidden').length), 0);
      await page.goto(base+'#/agencies/ferc');
      await page.waitForSelector('#ag-ferc-lead .ag-action');
      assert.equal(await page.locator('#ag-ferc-lead .ag-action').count(), 8);
      await page.locator('#ag-ferc-lead .show-rest').click();
      assert.equal(await page.locator('#ag-ferc-lead .ag-action').count(), await page.evaluate(()=>PR_AGENCIES.index.ferc.lead.length));
      await page.goto(base+'#/bill/sec/1106');
      await page.waitForSelector('.para',{state:'attached'});
      assert.equal(await page.locator('.text-fold').evaluate(e=>e.open), false);
      await page.locator('.cite-mark').first().click();
      await page.waitForSelector('.para.target');
      assert.ok(await page.locator('.para.target').first().isVisible(), 'a cite opens the full text');
      await page.goto(base+'#/bill/sec/1107');
      await page.waitForSelector('.para',{state:'attached'});
      assert.equal(await page.locator('.text-fold').evaluate(e=>e.open), false, 'opened by a link, it does not carry over');
      await page.goto(base+'#/media');
      const mediaCount = await page.evaluate(()=>PR_DATA.media.length);
      await page.locator('.show-rest').click();
      assert.equal(await page.locator('.media-item').count(),Math.min(16,mediaCount));
      assert.equal(await page.evaluate(()=>document.activeElement.className),'media-item');
      while (await page.locator('.show-rest').count()) await page.locator('.show-rest').click();
      assert.equal(await page.locator('.media-item').count(),mediaCount);
      await page.locator('#media-filter').fill('zzzznoresult');
      await page.locator('#media-filter').fill('');
      assert.equal(await page.locator('.media-item').count(),Math.min(8,mediaCount));
      // Communities lists its parts; every row sits in exactly one part, and each part's Who filter counts that part's rows.
      await page.goto(base+'#/communities');
      const parts = await page.evaluate(()=>PR_DATA.communities.pages.map(p=>p.id));
      assert.equal(await page.locator('.part-card').count(), parts.length);
      assert.equal(await page.evaluate(()=>PR_DATA.communities.rows.filter(r=>!PR_DATA.communities.pages.some(p=>p.id===r.page)).length), 0, 'every Communities row has a part');
      await page.locator('.part-card').first().click();
      assert.equal(await page.evaluate(()=>location.hash), '#/communities/'+parts[0]);
      for (const part of parts) {
        await page.goto(base+'#/communities/'+part);
        const rows = await page.evaluate(p=>PR_DATA.communities.rows.filter(r=>r.page===p).length, part);
        assert.equal(await page.locator('.cm-row').count(), rows, 'communities part '+part);
        assert.equal(await page.locator('.part-picker a[aria-current="true"]').count(), 1, 'one current part on '+part);
        // A filter that empties a whole group must still render (regression: null group passed to foldBlock).
        for (const who of await page.evaluate(p=>Object.keys(PR_DATA.communities.who).filter(w=>PR_DATA.communities.rows.some(r=>r.page===p&&r.who.includes(w))), part)) {
          await page.goto(base+'#/communities/'+part);
          await page.getByRole('group',{name:'Who',exact:true}).getByRole('button',{name:new RegExp('^'+(await page.evaluate(w=>PR_DATA.communities.who[w],who)))}).click();
          const want=await page.evaluate(([w,p])=>PR_DATA.communities.rows.filter(r=>r.page===p&&r.who.includes(w)).length,[who,part]);
          assert.equal(await page.locator('.cm-row').count(),want,'communities filter '+part+' '+who);
        }
      }
      await page.goto(base+'#/communities/tribes');
      assert.ok(await page.locator('.cm-row').first().isVisible(), 'Communities rows are visible without opening a fold');
      assert.ok(await page.locator('.cm-row .cm-who').first().isVisible(), 'who a change affects shows on the closed card');
      await page.locator('.cm-row .event-toggle').first().click();
      assert.ok(await page.locator('.cm-row.open .cm-now').first().isVisible());
      assert.ok(await page.locator('.cm-row.open .cm-bill a').first().isVisible(), 'the bill block carries its cites');
      assert.ok(await page.locator('.cm-row.open a[href*="bill.pdf#page="]').first().isVisible());
      await page.goto(base+'#/datacenters');
      await page.getByRole('group',{name:'Affected party',exact:true}).getByRole('button',{name:/^Data center operators/}).click();
      assert.equal(await page.locator('.cm-row').count(),await page.evaluate(()=>PR_DATA.datacenters.rows.filter(r=>r.who.includes('data_centers')).length));
      assert.ok(await page.locator('.cm-row').first().isVisible(), 'Datacenters rows are visible without opening a fold');
      await page.locator('.cm-row .event-toggle').first().click();
      assert.ok(await page.locator('.cm-row.open .cm-body').first().isVisible());
      assert.ok(await page.locator('.cm-row.open a[href*="bill.pdf#page="]').first().isVisible());
      await page.getByRole('group',{name:'Affected party',exact:true}).getByRole('button',{name:/^All entities/}).click();
      for (const who of await page.evaluate(()=>Object.keys(PR_DATA.datacenters.who))) {
        await page.goto(base+'#/datacenters');
        await page.getByRole('group',{name:'Affected party',exact:true}).getByRole('button',{name:new RegExp('^'+(await page.evaluate(w=>PR_DATA.datacenters.who[w],who)))}).click();
        const want=await page.evaluate(w=>PR_DATA.datacenters.rows.filter(r=>r.who.includes(w)).length,who);
        assert.equal(await page.locator('.cm-row').count(),want,'datacenters filter '+who);
      }
      await page.goto(base+'#/compare/data-center-bills');
      assert.equal(await page.locator('.compare tbody tr').count(), await page.evaluate(()=>PR_DATA.compare.bills.rows.length));
      // Tables stack below 1024px, so phones and tablets get tap-to-open rows and one counterpart.
      if (width < 1024) {
        const row = page.locator('#row-bills-existing');
        await row.locator('.row-toggle').click();
        assert.equal(await row.locator('td:visible').count(),2);
        await page.getByRole('group',{name:'Compare BAAJA with'}).getByRole('button',{name:'Current policy',exact:true}).click();
        assert.equal(await row.locator('.row-toggle').getAttribute('aria-expanded'),'true');
        assert.ok(await row.locator('.col-policy').isVisible());
        assert.equal(await row.locator('td:visible').count(),2);
        assert.equal(await page.evaluate(()=>document.activeElement.textContent),'Current policy');
        await page.setViewportSize({width:1280,height:800});
        await page.waitForFunction(()=>Boolean(document.querySelector(".row-toggle")) === matchMedia("(max-width: 1023px)").matches);
        assert.equal(await row.locator('td:visible').count(),6);
        assert.ok(await page.locator('.versions').isVisible());
        await page.setViewportSize({width:375,height:812});
        await page.waitForFunction(()=>Boolean(document.querySelector(".row-toggle")) === matchMedia("(max-width: 1023px)").matches);
        assert.equal(await row.locator('td:visible').count(),2);
        await row.locator('.row-toggle').click();
        assert.equal(await row.locator('td:visible').count(),0);
        await row.locator('.row-toggle').focus(); await page.keyboard.press('Enter');
        assert.equal(await row.locator('td:visible').count(),2);
      } else {
        await page.setViewportSize({width:375,height:812});
        await page.waitForFunction(()=>Boolean(document.querySelector(".row-toggle")) === matchMedia("(max-width: 1023px)").matches);
        assert.equal(await page.locator('.row-toggle').count(), await page.evaluate(()=>PR_DATA.compare.bills.rows.length));
        await page.locator('.row-toggle').first().click();
        assert.equal(await page.locator('.compare tbody tr').first().locator('td:visible').count(),2);
        await page.setViewportSize({width,height:800});
        await page.waitForFunction(()=>Boolean(document.querySelector(".row-toggle")) === matchMedia("(max-width: 1023px)").matches);
        assert.equal(await page.locator('.compare tbody tr').first().locator('td:visible').count(),6);
      }
      await page.locator('.cell-source summary:visible').first().click();
      assert.ok(await page.locator('.cell-source[open] blockquote').first().isVisible());
      if (width < 1024) {
        await page.goto(base+'#/compare');
        // The main comparison tables render open on All, with rows folding on phones and tablets. The data center
        // bills and the added/left-out lists fold (2026-12-22); from 1024px each subject folds instead of its rows.
        assert.equal(await page.locator('.section-fold .compare:not(.compare-bills)').count(), 0);
        assert.equal(await page.locator('.section-fold').count(), 2);
        const first = page.locator('.view-compare > .block').first();
        await first.locator('.row-toggle').first().click();
        await page.locator('[data-comparison="main"]').getByRole('button',{name:'SPEED Act',exact:true}).click();
        assert.ok(await first.locator('.compare tbody tr').first().locator('.col-speed').isVisible());
      }
      await page.goto(base+'#/people');
      await page.getByRole('button',{name:/Outside government/}).click();
      assert.equal(await page.locator('.person').count(), await page.evaluate(()=>Math.min(8,PR_DATA.people.filter(x=>!x.inside_government).length)));
      await page.locator('.show-rest').click();
      assert.equal(await page.locator('.person').count(),await page.evaluate(()=>Math.min(16,PR_DATA.people.filter(x=>!x.inside_government).length)));
      assert.ok((await page.evaluate(()=>document.activeElement.id)).startsWith('person-'));
      await page.goto(base+'#/timeline');
      await page.locator('.more-filters > summary').click();
      await page.getByRole('button',{name:/Milestones/}).click();
      assert.equal(await page.locator('.event').count(), await page.evaluate(()=>Math.min(12,PR_DATA.timeline.filter(x=>x.milestone).length)));
      await page.getByRole('button',{name:/Milestones/}).click();
      await page.locator('.show-rest').click();
      assert.equal(await page.locator('.event').count(),24);
      // Milestone line: only milestones are marked; a mark opens its event in that month; arrows step; All events clears.
      await page.goto(base+'#/timeline');
      const ms = await page.evaluate(()=>PR_DATA.timeline.filter(e=>e.milestone).sort((a,b)=>a.date<b.date?-1:a.date>b.date?1:0).map(e=>({id:e.id,month:e.date.slice(0,7)})));
      assert.equal(await page.locator('.tl-mark').count(), ms.length);
      assert.ok(ms.length < await page.evaluate(()=>PR_DATA.timeline.length), 'the line marks some events, not all');
      const lastMs = ms[ms.length-1];
      // Every symbol, clustered or not, opens its own milestone when tapped anywhere it is drawn.
      for (const m of ms) {
        await page.locator('.tl-line').scrollIntoViewIfNeeded();
        const sym = await page.locator('.tl-mark[data-id="'+m.id+'"] .tl-sym').boundingBox();
        // Tap near the bottom edge of the drawn symbol: half of a bottom-row symbol hangs below the line.
        await page.mouse.click(sym.x+sym.width/2, sym.y+sym.height-1);
        await page.waitForSelector('.tl-mark.sel[data-id="'+m.id+'"]');
      }
      await page.getByRole('button',{name:'All events'}).click();
      await page.waitForSelector('.tl-mark.sel',{state:'detached'});
      await page.locator('.tl-line').scrollIntoViewIfNeeded();
      const lastSym = await page.locator('.tl-mark[data-id="'+lastMs.id+'"] .tl-sym').boundingBox();
      await page.mouse.click(lastSym.x+lastSym.width/2, lastSym.y+lastSym.height/2);
      await page.waitForURL(u=>u.hash==='#/timeline/'+lastMs.month+'/'+lastMs.id);
      await page.waitForSelector('#ev-'+lastMs.id+'.open');
      assert.ok(await page.locator('#ev-'+lastMs.id+' .event-body').isVisible());
      assert.equal(await page.evaluate(()=>document.activeElement.dataset.id), lastMs.id);
      assert.equal(await page.evaluate(m=>[...document.querySelectorAll('.event')].every(n=>n.querySelector('.event-body p').textContent.length>0)&&document.querySelectorAll('.event').length<=PR_DATA.timeline.filter(e=>e.date.slice(0,7)===m).length, lastMs.month), true);
      if (width === 375) assert.ok((await page.locator('.tl-caption').boundingBox()).height <= 48, 'milestone caption stays within two lines');
      // Filters still work while a milestone is picked.
      await page.locator('.filters[aria-label="Branch"] .chip').nth(1).click();
      await page.waitForSelector('.filters[aria-label="Branch"] .chip[aria-pressed="true"]:not(:first-child)');
      await page.locator('.filters[aria-label="Branch"] .chip').first().click();
      await page.waitForSelector('.filters[aria-label="Branch"] .chip:first-child[aria-pressed="true"]');
      await page.getByRole('button',{name:'Earlier milestone'}).click();
      await page.waitForSelector('.tl-mark.sel[data-id="'+ms[ms.length-2].id+'"]');
      assert.equal(await page.evaluate(()=>document.activeElement.getAttribute('aria-label')),'Earlier milestone');
      await page.getByRole('button',{name:'All events'}).click();
      await page.waitForSelector('.tl-mark.sel',{state:'detached'});
      assert.equal(await page.evaluate(()=>location.hash),'#/timeline');
      // A milestone link on Overview opens its month with the event expanded and on screen.
      await page.goto(base+'#/overview');
      const link = page.locator('a.feed-title[href^="#/timeline/"]').first();
      await link.evaluate(a=>{const d=a.closest('details'); if (d) d.open=true;});
      await link.click();
      await page.waitForSelector('.event.open');
      const box = await page.locator('.event.open').boundingBox();
      assert.ok(box.y >= 0 && box.y < page.viewportSize().height, 'linked event on screen: '+box.y);
      // A link to an event past its month's first batch of 12 still renders, opens and shows that event.
      const deep = await page.evaluate(()=>{
        const by = {};
        PR_DATA.timeline.forEach(e=>{ const k = e.date < '2025-01' ? 'early' : e.date.slice(0,7); (by[k] = by[k] || []).push(e); });
        const month = Object.keys(by).sort((a,b)=>by[b].length-by[a].length)[0];
        const list = by[month].slice().sort((a,b)=>a.date<b.date?1:a.date>b.date?-1:0);
        return {month, id:list[list.length-1].id, n:list.length};
      });
      assert.ok(deep.n > 12, 'the busiest month fills more than one batch: '+deep.n);
      await page.goto(base+'#/overview');
      await page.goto(base+'#/timeline/'+deep.month+'/'+deep.id);
      await page.waitForSelector('#ev-'+deep.id+'.open');
      const deepBox = await page.locator('#ev-'+deep.id).boundingBox();
      assert.ok(deepBox.y >= 0 && deepBox.y < page.viewportSize().height, 'event outside the batch on screen: '+deepBox.y);
      // Leaving the link for the full list starts again at one batch.
      await page.goto(base+'#/timeline');
      await page.waitForSelector('.event.open',{state:'detached'});
      assert.equal(await page.locator('.event').count(), await page.evaluate(()=>Math.min(12,PR_DATA.timeline.length)));
      // Contested provisions fold to one row per issue; opened, each shows four questions and one chip shows the rest, focusing the first of them.
      await page.goto(base+'#/positions');
      await page.waitForSelector('.pos-dispute',{state:'attached'});
      const disputes = await page.evaluate(()=>PR_DATA.positions.issues.map(i=>(i.disputes||[]).length).filter(Boolean));
      assert.equal(await page.locator('.dispute-group').count(), disputes.length);
      assert.equal(await page.locator('.pos-dispute:visible').count(), 0);
      for (const t of await page.locator('.dispute-group > h3 .event-toggle').all()) await t.click();
      assert.equal(await page.locator('.pos-dispute:visible').count(), disputes.reduce((a,n)=>a+Math.min(4,n),0));
      while (await page.locator('[aria-labelledby="h-disputes"] .show-rest').count()) {
        await page.locator('[aria-labelledby="h-disputes"] .show-rest').first().click();
        assert.ok(await page.evaluate(()=>Boolean(document.activeElement.closest('.pos-dispute'))));
      }
      assert.equal(await page.locator('.pos-dispute:visible').count(), disputes.reduce((a,n)=>a+n,0));
      const before = await page.locator('html').getAttribute('data-theme');
      await page.locator('.sh-more summary').click();
      await page.locator('#theme-toggle').click();
      assert.notEqual(await page.locator('html').getAttribute('data-theme'),before);
      await page.goto(base);
      await page.keyboard.press('Tab');
      assert.equal(await page.evaluate(()=>document.activeElement.className),'skip');
      await page.keyboard.press('Enter');
      assert.equal(await page.evaluate(()=>document.activeElement.id),'main');
      await page.close();
    }
    const textContext = await browser.newContext({javaScriptEnabled:false, viewport:{width:375,height:812}});
    const textPage = await textContext.newPage();
    await textPage.goto(root+'reading.html');
    const textSections = await textPage.locator('main section').count();
    assert.equal(textSections, JSON.parse(fs.readFileSync('site/data/core.json','utf8')).sections.length);
    assert.ok(await textPage.locator('#sec-2107').innerText().then(t=>t.includes('Ratepayer')));
    assert.ok(await textPage.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    await textPage.screenshot({path:'uat-screenshots/375-text-index.png'});
    await textPage.setViewportSize({width:1280,height:800});
    await textPage.goto(root+'reading.html');
    await textPage.evaluate(() => document.fonts.ready);
    await textPage.screenshot({path:'uat-screenshots/1280-text-index.png'});
    await textContext.close();
    // Navigate as a reader would. Each primary link opens its first child and keeps
    // focus on a sibling link after activation. Old deep links select the same group.
    const nav = await browser.newPage({viewport:{width:320,height:812},hasTouch:true});
    await nav.goto(base);
    for (const [label, pages] of [
      ['Provisions',['Sections','Amendments','Votes','Compare bills']],
      ['Key issues',['Data centers','Delays','Communities','Debate','People']]]) {
      const top = nav.locator('.tabs').getByRole('link',{name:label,exact:true});
      await top.click();
      const siblings = nav.getByRole('navigation',{name:label+' pages'});
      await siblings.getByRole('link',{name:pages[0],exact:true}).waitFor();
      assert.deepEqual(await siblings.getByRole('link').allTextContents(),pages);
      assert.equal(await siblings.locator('[aria-current="page"]').textContent(),pages[0]);
      const last = siblings.getByRole('link',{name:pages.at(-1),exact:true});
      await last.focus(); await last.press('Enter');
      await nav.waitForFunction(()=>document.activeElement?.getAttribute('aria-current')==='page');
      assert.equal(await last.evaluate(a=>a===document.activeElement),true);
      assert.equal(await top.getAttribute('aria-current'),'location');
      assert.ok(await siblings.locator('a').evaluateAll(links => links.every(a => a.scrollWidth <= a.clientWidth + 1)), label+' clips a label at 320px');
    }
    for (const [label,route] of [['Timeline','timeline'],['Coverage','media']]) {
      const link = nav.locator('.tabs').getByRole('link',{name:label,exact:true});
      await link.click();
      await nav.locator('#view.view-'+route).waitFor();
      assert.equal(await link.getAttribute('aria-current'),'page');
      assert.equal(await nav.locator('.subtabs').isVisible(),false);
    }
    await nav.goto(base+'#/people/outside/supports/trade_association');
    await nav.getByRole('navigation',{name:'Key issues pages'}).waitFor();
    await nav.locator('.sh-more summary').click();
    await nav.locator('.sh-menu').getByRole('link',{name:'Method',exact:true}).click();
    await nav.getByRole('heading',{name:'Method',exact:true}).waitFor();
    assert.equal(await nav.locator('.tabs [aria-current]').count(),0);
    assert.equal(await nav.locator('.subtabs').isVisible(),false);
    assert.ok(await nav.locator('.tabs').evaluate(n=>n.scrollWidth<=n.clientWidth+1));
    await nav.goBack(); await nav.getByRole('navigation',{name:'Key issues pages'}).waitFor();
    await nav.close();
    const race = await browser.newPage();
    await race.route('**/data/bill.js*', async route => {
      await new Promise(resolve => setTimeout(resolve, 250));
      await route.continue();
    });
    await race.goto(base+'#/bill/search/page%2054', {waitUntil:'domcontentloaded'});
    await race.locator('[data-tab="timeline"]').click();
    await race.waitForFunction(() => Boolean(window.PR_BILL));
    assert.ok(race.url().endsWith('#/timeline'), 'late search must not redirect away from the selected tab');
    await race.close();
    assert.deepEqual(errors,[]);
    fs.mkdirSync('.test-artifacts',{recursive:true});
    fs.writeFileSync('.test-artifacts/uat.json',JSON.stringify({views:results,errors},null,2));
    console.log(`${results.length} rendered states; search, filters, citations, theme and keyboard checks passed at all three widths.`);
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
