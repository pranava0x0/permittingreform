/* Every address the old single page answered (index.html#/<route>, then law.html#/<route>) still lands on a page
   that exists. The routes come from the router itself (TITLES in site/app.js), the agency keys from the registry and
   the section numbers from the built pages, so a route added later is covered without editing this file.
   Home and The law carry the same script; each is tested on its own. Run: node --test tests/redirects.test.cjs */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.join(__dirname, '..');
const SITE = path.join(ROOT, 'site');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

const titles = read('site/app.js').match(/const TITLES = \{([^}]*)\}/);
const ROUTES = [...titles[1].matchAll(/(\w+):/g)].map((m) => m[1]);
const AGENCIES = Object.keys(JSON.parse(read('data/agency_registry.json')).agencies);
const SECTIONS = fs.readdirSync(path.join(SITE, 'law')).filter((f) => f.endsWith('.html')).map((f) => f.slice(0, -5));
const DRAFT = JSON.parse(read('data/bill/sections.json')).sections.map((s) => s.number);
const PAGES = ['site/index.html', 'site/law.html'];
const scripts = Object.fromEntries(PAGES.map((p) => [p, (read(p).match(/<script>(\/\* Old addresses[\s\S]*?)<\/script>/) || [])[1]]));

/* Runs one page's redirect for one address; returns where it sends the reader, or null if it stays. */
function lander(page) {
  return (hash) => {
    let to = null;
    vm.runInNewContext(scripts[page], { location: { hash, replace: (u) => { to = u; } } });
    return to;
  };
}
function exists(url) {
  const file = url.split('#')[0].split('?')[0];
  return fs.existsSync(path.join(SITE, file)) && fs.statSync(path.join(SITE, file)).isFile();
}

test('the router, the redirects and the pages they read are all found', () => {
  assert.ok(titles, 'no TITLES in site/app.js');
  for (const p of PAGES) assert.ok(scripts[p], `no redirect script in ${p}`);
  assert.equal(scripts['site/index.html'], scripts['site/law.html'], 'Home and The law redirect differently');
  assert.ok(ROUTES.length >= 15, `only ${ROUTES.length} routes read from TITLES`);
  assert.ok(ROUTES.includes('agencies') && ROUTES.includes('deadlines'));
  assert.ok(SECTIONS.length > 80 && DRAFT.length > 60);
});

for (const page of PAGES) {
  const land = lander(page);

  test(`${page}: every route of the old page lands on a page that exists`, () => {
    let n = 0;
    for (const route of ROUTES) {
      for (const hash of ['#/' + route, '#/' + route + '/x/y']) {
        const to = land(hash);
        assert.ok(to, `${hash} stays put`);
        assert.ok(exists(to), `${hash} -> ${to}, which is not a file in site/`);
        // A view only the tracker serves keeps its whole address, so a deep link opens the same view.
        if (to.startsWith('tracker.html') && !/^#\/(agencies|implementation)\//.test(hash)) assert.equal(to, 'tracker.html' + hash);
        n += 1;
      }
    }
    assert.equal(n, ROUTES.length * 2);
  });

  test(`${page}: views with a page of their own open it`, () => {
    assert.equal(land('#/deadlines'), 'agencies.html');
    assert.equal(land('#/agencies'), 'agencies.html#by-agency');
    for (const r of ['overview', 'bill', 'implementation']) assert.equal(land('#/' + r), 'law.html', r);
    assert.equal(land('#/timeline'), 'history.html');
    // A deep timeline link names one event, which only the tracker draws.
    assert.equal(land('#/timeline/2026-12/x'), 'tracker.html#/timeline/2026-12/x');
  });

  test(`${page}: every agency address lands on its page or in the tracker`, () => {
    let pages = 0;
    for (const key of AGENCIES) {
      const to = land('#/agencies/' + key);
      assert.ok(exists(to), `#/agencies/${key} -> ${to}, which is not a file in site/`);
      if (to === `agencies/${key}.html`) pages += 1;
      else assert.equal(to, 'tracker.html#/agencies/' + key);
      // The tracker once kept agencies at #/implementation/<agency>.
      assert.equal(land('#/implementation/' + key), to, key);
    }
    const written = fs.readdirSync(path.join(SITE, 'agencies')).filter((f) => f.endsWith('.html')).length;
    assert.ok(written > 0, 'no agency pages in site/agencies');
    assert.equal(pages, written);
    assert.equal(land('#/agencies/not-an-agency'), 'tracker.html#/agencies/not-an-agency');
  });

  test(`${page}: every implementation section opens its section page`, () => {
    for (const n of SECTIONS) assert.equal(land('#/implementation/' + n), `law/${n}.html`, n);
    assert.equal(land('#/implementation/9999'), 'tracker.html#/implementation/9999');
  });

  test(`${page}: a draft section opens the signed section that carries it`, () => {
    let moved = 0;
    for (const n of DRAFT) {
      const to = land('#/bill/sec/' + n);
      assert.ok(exists(to), `#/bill/sec/${n} -> ${to}`);
      if (to.startsWith('law/')) moved += 1;
      else assert.equal(to, 'tracker.html#/bill/sec/' + n);
    }
    assert.ok(moved > 60, `only ${moved} draft sections reach a signed page`);
    // Draft 2243 (FERC personnel safety) is signed 2242; draft 2115 is signed 2118.
    assert.equal(land('#/bill/sec/2243'), 'law/2242.html');
    assert.equal(land('#/bill/sec/2115'), 'law/2118.html');
    // A passage anchor after the number is the draft's own view.
    assert.equal(land('#/bill/sec/1106/54-18'), 'tracker.html#/bill/sec/1106/54-18');
  });

  test(`${page}: a route named like an Object property goes to the tracker, not to a property of a map`, () => {
    // M[p[0]] once read inherited keys: #/constructor went to "function Object() { [native code] }".
    for (const route of ['constructor', 'toString', '__proto__', 'hasOwnProperty']) {
      assert.equal(land('#/' + route), 'tracker.html#/' + route);
      assert.equal(land('#/bill/sec/' + route), 'tracker.html#/bill/sec/' + route);
    }
  });

  test(`${page}: an anchor that is not a route stays`, () => {
    for (const hash of ['', '#', '#main', '#by-agency']) assert.equal(land(hash), null, hash);
  });
}
