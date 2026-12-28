'use strict';
{
const $ = id => document.getElementById(id), esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const inApp = location.hostname === '127.0.0.1' && location.hash.startsWith('#app'), appKey = (location.hash.split('=')[1] || '').split('&')[0];
const TYPE = { Normal: '#8a8a68', Fighting: '#b02a22', Flying: '#7c6fd0', Poison: '#8a3589', Ground: '#b08a30', Rock: '#85732a', Bug: '#7c8c18', Ghost: '#5f4a82', Steel: '#7878a0', Fire: '#d86020', Water: '#3870d8', Grass: '#48a038', Electric: '#d0a000', Psychic: '#d83c70', Ice: '#50a8a8', Dragon: '#5a20d6', Dark: '#5c4a3d', Fairy: '#d070a0', Mystery: '#4d7a6c' };
const STAGES = { moves: ['Reading the game', .04], items: ['Reading the game', .08], species: ['Reading the game', .12], trainers: ['Finding the trainers', .2], maps: ['Looking at the maps', .3], teams: ['Building the teams', .4], writing: ['Writing the copy', .95] };
const state = { game: null, members: true, option: true, made: null };
let worker = null, all = [], big = true, shown = 40, drawn = 0;

const tell = words => { $('words').textContent = words; $('text').classList.toggle('long', words.length > 150); };
const show = id => { for (const s of ['home', 'work', 'finish', 'teams']) $(s).hidden = s !== id; $('scene').hidden = id === 'teams'; };
const mb = n => `${(n / 1048576).toFixed(0)} MB`;

function menu(ul, rows, at = 0) {
  ul.replaceChildren(); drawn = Date.now();
  rows.forEach((r, i) => {
    const li = document.createElement('li'), b = document.createElement('button'), l = document.createElement('span');
    b.type = 'button'; l.className = 'label'; l.textContent = r.label; b.append(l); b.disabled = !!r.off;
    if (r.value !== undefined) { const v = document.createElement('span'); v.className = 'value' + (r.todo ? ' todo' : ''); v.textContent = r.value; b.append(v); }
    if (r.line) li.classList.add('line');
    const choose = () => { for (const o of ul.children) o.classList.remove('on'); li.classList.add('on'); if (r.help) tell(r.help); };
    b.onfocus = choose;
    b.onpointerenter = () => { if (Date.now() - drawn > 500) choose(); };          // not the one that happens to come up under the pointer
    b.onclick = () => { choose(); r.act(); };
    b.onkeydown = e => { const s = { ArrowDown: 1, ArrowUp: -1 }[e.key]; if (s) { e.preventDefault(); const x = [...ul.querySelectorAll('button:not(:disabled)')]; x[(x.indexOf(b) + s + x.length) % x.length].focus(); } };
    li.append(b); ul.append(li); if (i === at) li.classList.add('on');
  });
}

// the picture at the top: a trainer's team on Normal and on Hard
function picture(t) {
  const dots = n => Array.from({ length: 6 }, (_, i) => `<u class="${i < n ? 'in' : ''}"></u>`).join(''), top = a => Math.max(...a.map(x => x[1]));
  $('normallv').textContent = t ? `Lv${top(t.N)}` : 'Lv25'; $('hardlv').textContent = t ? `Lv${top(t.H)}` : 'Lv28';
  $('normalteam').innerHTML = dots(t ? t.N.length : 1); $('hardteam').innerHTML = dots(t ? t.H.length : 4);
}

function home(at) {
  show('home');
  const g = state.game, rows = [
    { label: 'Your game', value: g ? g.name : 'Pick it', todo: !g, act: pick, help: g ? `${mb(g.bytes.byteLength)}. Tap to pick another.` : 'Pick a FireRed, LeafGreen, Ruby, Sapphire or Emerald game or hack. Games built on pokeemerald-expansion work too.' },
    { label: 'Teams', value: state.members ? 'Bigger' : 'Same Pokémon', act: () => { state.members = !state.members; home(1); },
      help: state.members ? 'Trainers get extra Pokémon as well as higher levels, better moves and items.' : 'No trainer gets an extra Pokémon. Only levels, moves and items go up.' },
    { label: 'Hard mode', value: state.option ? 'You choose' : 'Always on', act: () => { state.option = !state.option; home(2); },
      help: state.option ? 'The game asks when you start a new one, and you can change it in the options later. FireRed’s help screen starts out off, and Button Mode can turn it back on.' : 'The copy is always hard, and the options stay as they were.' },
    { label: 'Make it', act: make, off: !g, line: true, help: 'Takes up to a minute. You get a copy, and the game you picked stays as it is.' }];
  at ??= g ? 3 : 0;
  menu($('menu'), rows, at); tell(rows[at].help);
}

function pickFile() { return new Promise(ok => { const f = $('file'); f.value = ''; f.accept = '.gba,application/octet-stream'; f.onchange = () => ok(f.files[0] || null); f.oncancel = () => ok(null); f.click(); }); }
async function pick() {
  const f = await pickFile();
  if (!f) return;
  const bytes = await f.arrayBuffer(), b = new Uint8Array(bytes);
  if (b.length < 0x100000 || b[0xB2] !== 0x96) return tell(`${f.name} isn’t a GBA game. If it’s a .zip, unpack it first.`);
  state.game = { name: f.name.replace(/\.gba$/i, ''), bytes };
  home();
}

function bar(p) { $('bar').firstElementChild.style.width = `${p * 100}%`; $('bar').setAttribute('aria-valuenow', Math.round(p * 100)); }
function begin() { worker = new Worker('hard-worker.js', { type: 'module' }); worker.onerror = () => failed('The page could not start its helper.'); worker.onmessage = heard; }
function make() {
  if (!worker) begin();
  show('work'); $('workname').textContent = state.game.name; $('stage').textContent = 'Getting ready'; bar(.01);
  tell('Going through every trainer. Keep this open.');
  worker.postMessage({ cmd: 'make', rom: state.game.bytes, members: state.members, option: state.option });
}
function failed(why) { worker && worker.terminate(); worker = null; home(3); tell(why); }
function heard({ data }) {
  if (data.what === 'stage') { const [words, p] = STAGES[data.stage] || ['Working', .5]; $('stage').textContent = words; bar(p); }
  if (data.what === 'tick') bar(.4 + .55 * data.part);
  if (data.what === 'no') { home(0); tell(data.why.endsWith('.') ? data.why : `This game can’t be read: ${data.why}. Nothing was changed.`); }
  if (data.what === 'wrong') { console.error(data.text); failed(/memory/i.test(data.text) ? 'This device ran out of memory. Close other apps and try again.' : 'That didn’t work on this game. Nothing was changed.'); }
  if (data.what === 'done') { state.made = { name: `${state.game.name} Hard.gba`, rom: data.rom, ...JSON.parse(data.report) }; all = state.made.table.trainers; done(); }
}

async function keep() {
  const { name, rom } = state.made;
  if (inApp) {
    tell('Saving...');
    try { const r = await fetch(`net/keep?name=${encodeURIComponent(name)}&key=${appKey}`, { method: 'POST', body: rom.slice(0) }); tell(r.ok ? `Saved: ${await r.text()}.` : 'It couldn’t be saved. Is there room left?'); }
    catch (e) { tell('It couldn’t be saved. Is there room left?'); }
    return;
  }
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([rom], { type: 'application/octet-stream' })); a.download = name;
  document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  tell(`${name} is in your downloads.`);
}
function done(at = 0) {
  const how = m => !m.option ? '' : m.line === 'difficulty' ? 'This game has a difficulty setting of its own. Pick Hard there, now it has teams for it. '
    : `${m.asks ? 'A new game asks if you want Hard Mode. ' : ''}${{ own: 'It’s also in the options. ', page: 'It’s also on the first page when you open the options. ', button: 'It’s in the options where Button Mode was. ', style: 'It’s in the options where Battle Style was: On plays like Set, Off like Shift. ' }[m.line] || ''}`;
  const m = state.made, jump = all.filter(t => t.k).sort((a, b) => (b.H.length - b.N.length) - (a.H.length - a.N.length))[0] || all[0];
  picture(jump); show('finish'); $('finishname').textContent = m.name.replace(/\.gba$/, '');
  const left = Object.entries(m.skipped).filter(([k]) => k !== 'placeholder' && k !== 'Hard already').reduce((n, [, v]) => n + v, 0);
  const rows = [
    { label: 'Save the game', act: keep, help: `${how(m)}${m.trainers} trainers have Hard teams, and ${m.bigger} of them bring extra Pokémon.${left ? ` ${left} couldn’t be read, so they’re as they were.` : ''}` },
    { label: 'See the teams', act: teams, help: 'Every trainer, Normal next to Hard. Spoilers, of course.' },
    ...(m.no_option ? [{ label: 'Why always on?', act: () => {}, help: `Hard Mode couldn’t go in this game’s options: ${m.no_option}. So this copy is always hard.` }] : []),
    { label: 'About your save', act: () => tell('Your old save works with the new copy. Copy the .sav and give it the same name as the new game. Save in the game itself first, not with a save state.' + (m.line === 'button' ? ' Then check Hard Mode in the options: it’s already on if you had Button Mode on LR.' : '')), help: 'How to carry on from where you are.' },
    ...(m.scaled ? [{ label: 'About this hack', act: () => {}, help: 'This hack has its own level scaling or difficulty settings. They still apply on top, so try this with its normal setting.' }] : []),
    { label: 'Do another', act: () => { state.game = state.made = null; picture(); home(0); }, line: true, help: 'Back to the start.' }];
  menu($('finishmenu'), rows, at); tell(rows[at].help);
}

// ---- the teams ----
const kind = s => state.made.table.types[s] || ['Normal'], dot = s => { const [a, b] = kind(s); return `<i class="dot" style="background:linear-gradient(90deg,${TYPE[a]} 50%,${TYPE[b || a]} 50%)"></i>`; };
const line = (m, extra) => `<p>${dot(m[0])}<span class="${extra ? 'new' : ''}">${esc(m[0])}</span><em>${m[1]}</em></p>`, top = a => Math.max(...a.map(x => x[1]));
function card(t) {
  return `<details class="t" data-i="${all.indexOf(t)}"><summary><div class="head"><span>${esc([t.c, t.n].filter(Boolean).join(' '))}</span><em>Lv${top(t.N)} ▸ <b>Lv${top(t.H)}</b></em></div>
<div class="two"><div>${t.N.map(m => line(m)).join('')}</div><div>${t.H.map(m => line(m, m[6] == null)).join('')}</div></div></summary></details>`;
}
function mon([s, lv, item, moves, ability, nature, old, , , evs]) {
  return `<div class="mon"><h3><span>${esc(s)}</span><span>${old == null ? '<b class="new">New</b> ' : ''}Lv${lv}</span></h3><small>${kind(s).join(' and ')}</small>
<div class="moves">${moves.map(x => `<span style="border-color:${TYPE[state.made.table.moves[x]] || '#888'}">${esc(x)}</span>`).join('')}</div>${[item && `Holds ${esc(item)}`, ability && esc(ability), nature && `${esc(nature)} nature`].filter(Boolean).join(', ')}${evs ? `<p>EVs ${esc(evs)}</p>` : ''}</div>`;
}
$('list').addEventListener('toggle', e => {
  const d = e.target;
  if (!d.open || d.dataset.full) return;
  d.dataset.full = 1; const t = all[d.dataset.i];
  d.insertAdjacentHTML('beforeend', t.H.map(mon).join('') + (t.b.length ? `<p class="fine">Uses in battle: ${esc(t.b.join(', '))}</p>` : ''));
}, true);
function draw() {
  const q = $('q').value.trim().toLowerCase().split(/\s+/).filter(Boolean), some = all.filter(t => (!big || q.length || t.k) && q.every(x => (t.s ??= [t.n, t.c, ...t.N.map(m => m[0]), ...t.H.flatMap(m => [m[0], m[2], ...m[3]])].join(' ').toLowerCase()).includes(x)));
  $('which').textContent = big ? 'Big fights' : 'Everyone';
  $('list').innerHTML = some.length ? some.slice(0, shown).map(card).join('') + (some.length > shown ? '<button type="button" id="more">Show more</button>' : '') : '<p>Nobody like that.</p>';
}
function teams() {
  show('teams'); draw(); scrollTo(0, 0);
  menu($('teamsmenu'), [{ label: 'Back', act: () => done(1), line: true }]);
  tell('Normal on the left, Hard on the right. Tap one for moves and items.');
}
$('q').oninput = () => { shown = 40; draw(); };
$('which').onclick = () => { big = !big; shown = 40; draw(); };
$('list').addEventListener('click', e => { if (e.target.id === 'more') { shown += 60; draw(); } });

picture(); home(); begin();
if (!inApp && 'serviceWorker' in navigator && location.protocol === 'https:') navigator.serviceWorker.register('sw.js');
}
