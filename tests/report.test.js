// node tests/report.test.js: the report a tester sends (app/web/report.js) and the worker that takes it (app/relay/src/worker.js)
const fs = require('fs'), path = require('path'), assert = require('assert'), same = assert.deepStrictEqual;
const at = p => path.join(__dirname, '..', p), R = require(at('app/web/report.js'));
const block = f => /\/\/ -+ the same lines in[^]*?\/\/ -+ up to here/.exec(fs.readFileSync(at(f), 'utf8'))[0];
same(block('app/web/report.js'), block('app/relay/src/worker.js'));
const report = { v: 1, app: '1.22', device: 'web page, Linux', kind: 'done', took: 9, size: 20e6, say: 'The door @someone in Pallet\n# is ![x](http://bad.example/p.png) <img src=x> #12',
  game: { name: 'Ash @Gray', title: 'POKEMON FIRE', code: 'BPRE', rev: 0, bytes: 16777216, sha1: 'a'.repeat(40), base: 'FireRed 1.0' },
  options: ['followers=on'], carried: ['546 maps written'], left: ['2 script commands'], gaps: [{ what: 'maps unmapped flags', count: 312, which: '2305, 2306' }], log: 'one\n````\ntwo' };
const i = R.issueOf(report);
same(i.title, 'Beta report: Ash Gray, upgraded');
for (const w of ['546 maps written', '2 script commands', 'maps unmapped flags', 'a'.repeat(40), 'followers=on', 'FireRed 1.0']) assert(i.body.includes(w), w);
assert(!/@someone|@Gray|<img|!\[x|http:\/\/|#12/.test(i.body), i.body);
same(i.body.match(/````/g).length, 2);
for (const odd of [{}, { game: null, options: null }, { game: { name: 5 }, left: 'x', gaps: [null].filter(Boolean), log: 7 }]) assert(R.issueOf(odd).title.startsWith('Beta report: '));
same(R.link(report).whole, true);
const long = { ...report, say: 'é'.repeat(4000), log: 'x\n'.repeat(9000), gaps: Array(90).fill(report.gaps[0]), carried: Array(80).fill('äöü'.repeat(40)) };
assert(R.link(long).url.length <= 7500 && !R.link(long).whole);
same(R.address('# no https://here.example\n\n https://a.b.workers.dev \n'), 'https://a.b.workers.dev');
same(R.address('# nothing\nhttp://plain.example\n'), '');

(async () => {
  const code = fs.readFileSync(at('app/relay/src/worker.js'), 'utf8'), { default: W } = await import('data:text/javascript,' + encodeURIComponent(code));
  const asked = [], env = { GITHUB_TOKEN: 'secret' };
  let old = [], fine = true;
  global.fetch = async (url, o = {}) => { asked.push([url, o]); return o.method === 'POST' ? new Response(JSON.stringify({ number: 7 }), { status: fine ? 201 : 403 }) : new Response(JSON.stringify(old), { status: fine ? 200 : 401 }); };
  const post = (body, ip = '1.1.1.1', e = env) => W.fetch(new Request('https://w.example/', { method: 'POST', body: typeof body === 'string' ? body : JSON.stringify(body), headers: { 'cf-connecting-ip': ip } }), e);
  let r = await post(report);
  same([r.status, await r.json(), r.headers.get('access-control-allow-origin')], [201, { number: 7 }, '*']);
  const sent = JSON.parse(asked.at(-1)[1].body);
  same([sent.title, sent.body, sent.labels], [i.title, i.body, ['beta report']]);
  same(asked.every(([u]) => u.startsWith('https://api.github.com/repos/xbaconator9000x/Pokemon-Upgrade-Project')), true);
  old = [{ number: 3, title: i.title, body: i.body, created_at: new Date().toISOString() }];
  r = await post(report); same([r.status, (await r.json()).number], [200, 3]);                                // twice
  old = Array(40).fill({ number: 1, title: 'x', body: '', created_at: new Date().toISOString() });
  same((await post(report, '2.2.2.2')).status, 429);                                                       // too many from everybody
  old = old.map(o => ({ ...o, created_at: '2020-01-01T00:00:00Z' }));
  same((await post(report, '2.2.2.2')).status, 201);
  for (const bad of ['', 'x', 'null', '{}', '[]', JSON.stringify({ v: 1, app: '1' }), 'x'.repeat(100001)]) same([400, 413].includes((await post(bad, '3.3.3.3')).status), true);
  same((await post(report, '4.4.4.4', {})).status, 503);
  for (let n = 0; n < 6; n++) same((await post(report, '5.5.5.5')).status, 201);
  same((await post(report, '5.5.5.5')).status, 429);
  const get = async e => (await W.fetch(new Request('https://w.example/'), e)).text();
  same((await get(env)).startsWith('Ready.'), true);
  fine = false;
  r = await post(report, '6.6.6.6'); same(r.status, 502); assert(!(await r.text()).includes('secret'));
  same((await get(env)).includes('401'), true); same((await get({})).includes('missing'), true);
  same((await W.fetch(new Request('https://w.example/', { method: 'OPTIONS' }), env)).status, 204);
  console.log('ok');
})().catch(e => { console.error(e); process.exit(1); });
