// A report about one upgrade, for the project's issues on GitHub: what it holds, how it reads and the two ways there.
'use strict';
const Report = (() => {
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
const REPO = 'https://github.com/xbaconator9000x/Pokemon-Upgrade-Project', WHERE = 'https://raw.githubusercontent.com/xbaconator9000x/Pokemon-Upgrade-Project/main/app/relay.txt';
const LONGEST = 7500;                                           // GitHub answers "URI too long" from about 8,000
const soon = ms => AbortSignal.timeout ? AbortSignal.timeout(ms) : undefined;
const address = text => (String(text).split('\n').map(l => l.trim()).find(l => /^https:\/\/[^\s/]+\.[^\s]+$/.test(l)) || '');
// who takes reports without an account: the address is in the repository, so it can change without a new version of the app
async function relay() { try { const r = await fetch(`${WHERE}?${Math.floor(Date.now() / 300000)}`, { signal: soon(8000) }); return r.ok ? address(await r.text()) : ''; } catch (e) { return ''; } }
async function send(to, report) {                               // the issue's address, or an error with words for the player
  let r, said = {};
  try { r = await fetch(to, { method: 'POST', headers: { 'content-type': 'text/plain' }, body: JSON.stringify(report), signal: soon(30000) }); said = await r.json().catch(() => ({})); } catch (e) { throw new Error('It didn’t go through. Check your connection and try again.'); }
  if (r.ok && said.number) return { number: said.number, url: `${REPO}/issues/${said.number}` };
  throw new Error(r.status === 429 ? 'That’s a lot of reports at once. Try again in an hour.' : 'The report box isn’t answering. Try again later, or tap Send on GitHub.');
}
// GitHub's own page for a new issue with everything filled in. Only so much fits into a link, so the long parts go first
function link(report) {
  const url = r => { const i = issueOf(r); return `${REPO}/issues/new?title=${encodeURIComponent(i.title)}&body=${encodeURIComponent(i.body)}`; }, r = { ...report };
  for (const less of [() => {}, () => { r.log = (r.log || '').slice(-1500); }, () => { delete r.log; }, () => { r.gaps = (r.gaps || []).slice(0, 12); }, () => { delete r.gaps; }, () => { r.carried = []; }, () => { r.error = cut(r.error, 400); r.left = (r.left || []).slice(0, 10); r.options = (r.options || []).slice(0, 10); }]) {
    less();
    if (url(r).length <= LONGEST) return { url: url(r), whole: less.toString() === '() => {}' };
  }
  while (url(r).length > LONGEST && r.say) r.say = r.say.slice(0, Math.floor(r.say.length * .8));
  return { url: url(r), whole: false };
}
return { issueOf, relay, send, link, address };
})();
if (typeof module !== 'undefined') module.exports = Report;
