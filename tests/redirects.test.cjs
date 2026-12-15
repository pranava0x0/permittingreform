/* Every address the old single page answered (index.html#/<route>) still lands on a page that exists.
   The routes come from the router itself (TITLES in site/app.js) and the agency keys from the registry,
   so a route added later is covered without editing this file. Run: node --test tests/redirects.test.cjs */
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
const home = read('site/index.html');
const script = home.match(/<script>(\/\* Old addresses[\s\S]*?)<\/script>/);

/* Runs Home's redirect for one address; returns where it sends the reader, or null if it stays. */
function land(hash) {
  let to = null;
  vm.runInNewContext(script[1], { location: { hash, replace: (u) => { to = u; } } });
  return to;
}
function exists(url) {
  const file = url.split('#')[0].split('?')[0];
  return fs.existsSync(path.join(SITE, file)) && fs.statSync(path.join(SITE, file)).isFile();
}

test('the router and the redirect are both found', () => {
  assert.ok(titles, 'no TITLES in site/app.js');
  assert.ok(script, 'no redirect script in site/index.html');
  assert.ok(ROUTES.length >= 15, `only ${ROUTES.length} routes read from TITLES`);
  assert.ok(ROUTES.includes('agencies') && ROUTES.includes('deadlines'));
});

test('every route of the old page lands on a page that exists', () => {
  let n = 0;
  for (const route of ROUTES) {
    for (const hash of ['#/' + route, '#/' + route + '/x/y']) {
      const to = land(hash);
      assert.ok(to, `${hash} stays on Home`);
      assert.ok(exists(to), `${hash} -> ${to}, which is not a file in site/`);
      // A route The law still serves keeps its whole address, so a deep link opens the same view.
      if (to.startsWith('law.html')) assert.equal(to, 'law.html' + hash);
      n += 1;
    }
  }
  assert.equal(n, ROUTES.length * 2);
});

test('the deadline routes open the new Agencies page', () => {
  assert.equal(land('#/deadlines'), 'agencies.html');
  assert.equal(land('#/agencies'), 'agencies.html#by-agency');
});

test('every agency address lands on its page or on The law', () => {
  let pages = 0;
  for (const key of AGENCIES) {
    const to = land('#/agencies/' + key);
    assert.ok(exists(to), `#/agencies/${key} -> ${to}, which is not a file in site/`);
    if (to === `agencies/${key}.html`) pages += 1;
    else assert.equal(to, 'law.html#/agencies/' + key);
  }
  // Every agency page the generator wrote is reachable from its old address.
  const written = fs.readdirSync(path.join(SITE, 'agencies')).filter((f) => f.endsWith('.html')).length;
  assert.ok(written > 0, 'no agency pages in site/agencies');
  assert.equal(pages, written);
  assert.equal(land('#/agencies/not-an-agency'), 'law.html#/agencies/not-an-agency');
});

test('a route named like an Object property goes to The law, not to a property of the map', () => {
  // M[p[0]] once read inherited keys: #/constructor went to "function Object() { [native code] }".
  for (const route of ['constructor', 'toString', '__proto__', 'hasOwnProperty']) {
    assert.equal(land('#/' + route), 'law.html#/' + route);
  }
});

test('an anchor that is not a route stays on Home', () => {
  for (const hash of ['', '#', '#main', '#by-agency']) assert.equal(land(hash), null, hash);
});
