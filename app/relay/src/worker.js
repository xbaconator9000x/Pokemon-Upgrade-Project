// Takes reports from the Upgrade app and makes issues of them, so that testers need no GitHub account. Runs on Cloudflare Workers; docs/RELAY.md says how to set it up.
// The app can't do this by itself: whoever has the app could read the token out of it.
const REPO = 'xbaconator9000x/Pokemon-Upgrade-Project', LABEL = 'beta report';
const BIGGEST = 100000, EACH = 6, EVERY = 600000, HOURLY = 40;  // bytes; reports from one address in ten minutes; from everybody in an hour

// ---- the same lines in app/web/report.js and app/relay/src/worker.js (tests/report.test.js looks) --------------------------------------
const WORDS = { done: 'upgraded', failed: 'didn’t finish', note: 'a problem' };
const cut = (s, n) => { s = String(s ?? '').replace(/[\u0000-\u0008\u000b-\u001f\u007f\u200b\u202a-\u202e\u2066-\u2069]/g, ''); return s.length > n ? s.slice(0, n) + ' …' : s; };
const flat = (s, n) => cut(s, n).replace(/\s+/g, ' ').trim();
// what somebody typed or a game is called is words on the page and nothing else: no links, no pictures, and nobody gets a mail from an @name
const plain = (s, n) => cut(s, n).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/[\\`*_[\]|~]/g, '\\$&').replace(/@/g, '@\u200b').replace(/#(?=\d)/g, '#\u200b').replace(/:\/\//g, ':\u200b//').replace(/www\./gi, '$&\u200b').replace(/^(\s*)([-+>#=])/gm, '$1\\$2').replace(/^(\s*\d+)([.)])(?=\s)/gm, '$1\\$2');
const line = (s, n) => plain(flat(s, n), n * 2);
const list = (all, n, of = x => line(x, 400)) => { all = Array.isArray(all) ? all : []; return all.slice(0, n).map(x => `- ${of(x)}`).join('\n') + (all.length > n ? `\n- and ${all.length - n} more` : ''); };
const fold = (title, inside) => `<details><summary>${title}</summary>\n\n${inside}\n\n</details>`;
const number = n => Number.isFinite(+n) ? +n : 0;
function issueOf(r) {
  const g = r.game || {}, kind = WORDS[r.kind] ? r.kind : 'note', parts = [];
  const name = flat(g.name, 80).replace(/[@#<>[\]`]/g, '') || 'the app';
  if (r.say) parts.push('### What they said', plain(r.say, 4000).trim().split('\n').map(l => `> ${l}`).join('\n'));
  if (r.error) parts.push('### What it stopped with', '````\n' + cut(r.error, 1500).replace(/`{3,}/g, '``') + '\n````');
  const mb = n => `${(number(n) / 1048576).toFixed(1)} MB`, facts = [];
  if (g.name) facts.push(`**Game:** ${line(g.name, 120)}${g.made ? `, made with ${line(g.made, 40)}` : ''}`);
  if (g.code) facts.push(`**In the ROM:** ${line(g.title, 20)}, ${line(g.code, 8)} revision ${number(g.rev)}, ${mb(g.bytes)}${g.base ? `, compared with ${line(g.base, 20)}` : ''}`);
  if (/^[0-9a-f]{40}$/.test(g.sha1 || '')) facts.push(`**SHA-1:** ${g.sha1}`);
  if (r.stage) facts.push(`**Got to:** ${line(r.stage, 60)}`);
  if (r.took) facts.push(`**Time:** ${number(r.took)} min${r.size ? `, and the new game uses ${mb(r.size)} of 32 MB` : ''}`);
  facts.push(`**App:** ${line(r.app, 20)}, ${line(r.device, 120)}`);
  facts.push(`**Options:** ${(r.options || []).length ? (r.options || []).slice(0, 80).map(o => line(o, 120)).join(', ') : 'standard'}`);
  parts.push('### The game', facts.map(f => `- ${f}`).join('\n'));
  if ((r.left || []).length) parts.push('### Didn’t come across', list(r.left, 60));
  else if (kind === 'done') parts.push('### Didn’t come across', 'Nothing it knows of.');
  if ((r.carried || []).length) parts.push('### Came across', list(r.carried, 80));
  if ((r.gaps || []).length) parts.push(fold('Everything the converter noted', list(r.gaps, 100, x => `**${line(x.what, 100)}** (${number(x.count)}): ${line(x.which, 400)}`)));
  if (r.log) parts.push(fold('The end of the log', '````\n' + cut(r.log, 12000).replace(/`{3,}/g, '``') + '\n````'));
  return { title: `Beta report: ${name}, ${WORDS[kind]}`, body: parts.join('\n\n') };
}
// ---- up to here ------------------------------------------------------------------------------------------------------------------------

const seen = new Map();                                         // only as long as this copy of the worker lives, which is enough for somebody tapping twice
function often(who) {
  const now = Date.now(), mine = (seen.get(who) || []).filter(t => now - t < EVERY);
  mine.push(now); seen.set(who, mine);
  if (seen.size > 5000) seen.clear();
  return mine.length > EACH;
}
const answer = (status, said) => new Response(JSON.stringify(said), { status, headers: { 'content-type': 'application/json', 'access-control-allow-origin': '*', 'cache-control': 'no-store' } });
const github = (env, path, more = {}) => fetch(`https://api.github.com/repos/${REPO}${path}`, { ...more, headers: { authorization: `Bearer ${env.GITHUB_TOKEN}`, accept: 'application/vnd.github+json', 'x-github-api-version': '2022-11-28', 'user-agent': 'upgrade-project-reports' } });

async function check(env) {                                     // open the address in a browser to see whether it's set up
  if (!env.GITHUB_TOKEN) return 'The GITHUB_TOKEN secret is missing.';
  const r = await github(env, '/issues?per_page=1');
  return r.ok ? `Ready. Reports go to github.com/${REPO}.` : `GitHub said no (${r.status}). The token is wrong, too old or not for this repo.`;
}

async function take(request, env) {
  if (+request.headers.get('content-length') > BIGGEST) return answer(413, { error: 'too big' });
  const text = await request.text();
  if (text.length > BIGGEST) return answer(413, { error: 'too big' });
  let report;
  try { report = JSON.parse(text); } catch (e) { return answer(400, { error: 'not a report' }); }
  if (!report || report.v !== 1 || typeof report.app !== 'string' || !(report.game || report.say)) return answer(400, { error: 'not a report' });
  if (!env.GITHUB_TOKEN) return answer(503, { error: 'not set up' });
  if (often(request.headers.get('cf-connecting-ip') || '')) return answer(429, { error: 'too many' });
  let issue;
  try { issue = issueOf(report); } catch (e) { return answer(400, { error: 'not a report' }); }
  issue.body = issue.body.slice(0, 60000);
  const hour = new Date(Date.now() - 3600000).toISOString();
  const late = await github(env, `/issues?state=all&per_page=100&sort=created&direction=desc&labels=${encodeURIComponent(LABEL)}&since=${hour}`);
  if (!late.ok) return answer(502, { error: 'GitHub said no' });
  const recent = (await late.json()).filter(i => i.created_at > hour);
  const same = recent.find(i => i.title === issue.title && (i.body || '').replace(/\r/g, '').trim() === issue.body.trim());      // sent twice
  if (same) return answer(200, { number: same.number });
  if (recent.length >= HOURLY) return answer(429, { error: 'too many' });
  const made = await github(env, '/issues', { method: 'POST', body: JSON.stringify({ ...issue, labels: [LABEL] }) });
  if (!made.ok) return answer(502, { error: 'GitHub said no' });
  return answer(201, { number: (await made.json()).number });
}

export default {
  async fetch(request, env) {
    try {
      if (request.method === 'OPTIONS') return new Response(null, { status: 204, headers: { 'access-control-allow-origin': '*', 'access-control-allow-methods': 'POST', 'access-control-allow-headers': 'content-type' } });
      if (request.method === 'POST') return await take(request, env);
      return new Response(await check(env), { headers: { 'content-type': 'text/plain; charset=utf-8', 'cache-control': 'no-store' } });
    } catch (e) { return answer(500, { error: 'went wrong' }); }
  },
};
