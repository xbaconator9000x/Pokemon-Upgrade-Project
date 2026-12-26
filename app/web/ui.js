'use strict';
const $ = id => document.getElementById(id);
const ENGINE = { sha: 'ENGINE_SHA', repo: 'rh-hideout/pokeemerald-expansion', mb: 60 };
ENGINE.url = `https://codeload.github.com/${ENGINE.repo}/zip/${ENGINE.sha}`;
const ORIGINALS = {
  '41cb23d8dccc8ebd7c649cd8fbb58eeace6e2fdc': ['BPRE0', 'FireRed 1.0'], 'dd5945db9b930750cb39d00c84da8571feebf417': ['BPRE1', 'FireRed 1.1'],
  '574fa542ffebb14be69902d1d36f1ec0a4afd71e': ['BPGE0', 'LeafGreen 1.0'], '7862c67bdecbe21d1d69ce082ce34327e1c6ed5e': ['BPGE1', 'LeafGreen 1.1'] };
const NAME = Object.fromEntries(Object.values(ORIGINALS));
const inApp = location.hostname === '127.0.0.1' && location.hash.startsWith('#app');
const appKey = location.hash.split('=')[1] || '';

// ---- what is kept between visits (the original game, the engine, options) --------------------------------------------------------
const store = (() => {
  const open = new Promise((ok, no) => { const r = indexedDB.open('upgrade', 1); r.onupgradeneeded = () => r.result.createObjectStore('kept'); r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); });
  const ask = async (mode, f) => { const db = await open; return new Promise((ok, no) => { const t = db.transaction('kept', mode), r = f(t.objectStore('kept')); t.oncomplete = () => ok(r.result); t.onerror = () => no(t.error); }); };
  return { get: k => ask('readonly', s => s.get(k)).catch(() => undefined), set: (k, v) => ask('readwrite', s => s.put(v, k)).catch(() => undefined) };
})();

const state = { game: null, need: null, originals: {}, engine: false, sources: false, options: {}, saves: {} };
const OPTIONS = [
  { key: 'look', label: 'Look', values: [['auto', 'The game’s own'], ['words', 'Its words only'], ['expansion', 'New engine']],
    help: ['Keeps the game’s own menus, battle screens and wording.', 'Keeps the game’s wording on the new engine’s screens.', 'Uses the new engine’s menus and wording.'] },
  { key: 'modernise', label: 'Stats', values: [[true, 'Modern'], [false, 'Original']],
    help: ['Moves and Pokémon follow the newest games, except where the hack changed them.', 'Every stat, move and price stays as it is in the game you picked.'] },
  { key: 'species', label: 'Pokémon', values: [['own', 'The game’s'], ['forms', 'Add new forms'], ['all', 'All of them']],
    help: ['Only the families your game has. Leaves the most room.', 'Also adds Mega and regional forms of your game’s Pokémon.', 'Every Pokémon the engine knows. Big hacks may not fit.'] },
  { key: 'keep_cries', label: 'Cries', values: [[false, 'The game’s'], [true, 'New engine']],
    help: ['Pokémon sound like they do in your game.', 'Uses the new engine’s cries and saves room.'] },
  { key: 'shiny_odds', label: 'Shiny', values: [[8, '1 in 8192'], [16, '1 in 4096'], [32, '1 in 2048'], [128, '1 in 512']],
    help: ['The old odds.', 'The odds in newer games.', 'Twice the newer odds.', 'Very common. Good for shiny hunters in a hurry.'] },
  { key: 'hard_generate', label: 'Hard mode', values: [[false, 'Off'], [true, 'On']],
    help: ['Trainers stay as they are.', 'New games ask for a difficulty. Hard gives trainers higher levels and better teams.'] },
  { key: 'keep_intro', label: 'Start-up', values: [[false, 'The game’s own'], [true, 'New engine']],
    help: ['Starts up like the original game.', 'Shows the engine makers’ splash screen first.'] },
];
const DEFAULTS = { look: 'auto', modernise: true, species: 'own', keep_cries: false, shiny_odds: 16, hard_generate: false, keep_intro: false };

// ---- the text box and the menus --------------------------------------------------------------------------------------------------
function tell(words) { $('words').textContent = words; }
function mb(n) { return `${(n / 1048576).toFixed(n < 10485760 ? 1 : 0)} MB`; }
function show(id) { for (const s of ['home', 'options', 'work', 'finish']) $(s).hidden = s !== id; }

// rows: {label, value, todo, help, act, off, line, pick(step)}
function menu(ul, rows, at = 0) {
  ul.replaceChildren();
  rows.forEach((r, i) => {
    const li = document.createElement('li'), b = document.createElement('button');
    b.type = 'button';
    const label = document.createElement('span');
    label.className = 'label'; label.textContent = r.label; b.append(label);
    if (r.value !== undefined) {
      const v = document.createElement('span');
      v.className = 'value' + (r.todo ? ' todo' : ''); v.textContent = r.value;
      if (r.pick) { const p = document.createElement('span'); p.className = 'picker'; p.append(document.createElement('i'), v, document.createElement('i')); b.append(p); } else b.append(v);
    }
    b.disabled = !!r.off;
    if (r.line) li.className = 'line';
    const choose = () => { for (const o of ul.children) o.classList.remove('on'); li.classList.add('on'); tell(typeof r.help === 'function' ? r.help() : r.help); };
    b.onfocus = b.onpointerenter = choose;
    b.onclick = e => {
      choose();
      if (!r.pick) return r.act && r.act();
      const left = e.detail && e.clientX < b.querySelector('.picker').getBoundingClientRect().left + 24;
      r.pick(left ? -1 : 1);
    };
    b.onkeydown = e => {
      const step = { ArrowDown: 1, ArrowUp: -1 }[e.key];
      if (step) { e.preventDefault(); const all = [...ul.querySelectorAll('button:not(:disabled)')]; all[(all.indexOf(b) + step + all.length) % all.length].focus(); }
      if (r.pick && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) { e.preventDefault(); r.pick(e.key === 'ArrowLeft' ? -1 : 1); }
    };
    li.append(b); ul.append(li);
    if (i === at) { li.classList.add('on'); }
  });
}

function askFile(accept) {
  return new Promise(ok => { const f = $('file'); f.value = ''; f.accept = accept; f.onchange = () => ok(f.files[0] || null); f.oncancel = () => ok(null); f.click(); });
}
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, '0')).join('');

// ---- home ------------------------------------------------------------------------------------------------------------------------------
const need = () => state.need || 'BPRE0';
function home(at) {
  show('home'); Route.mood('idle');
  const g = state.game, base = state.originals[need()], ready = g && base && state.engine && state.sources;
  const rows = [
    { label: 'Your game', value: g ? g.name : 'Pick it', todo: !g, act: pickGame, help: g ? `${g.title}, ${mb(g.bytes.byteLength)}. Tap to pick another.` : 'Pick the FireRed or LeafGreen hack you want to upgrade. It has to be a .gba file.' },
    { label: NAME[need()], value: base ? 'Ready' : 'Pick it', todo: !base, act: pickBase, help: base ? 'The untouched original. Remembered on this device.' : `Your own untouched copy of ${NAME[need()]}. Your game gets compared with it. You only pick it once.` },
    { label: 'New engine', value: state.engine && state.sources ? 'Ready' : `Get it, ${ENGINE.mb} MB`, todo: !(state.engine && state.sources), act: getEngine, help: state.engine && state.sources ? 'pokeemerald-expansion by RHH. Remembered on this device.' : 'The new engine comes straight from its makers on GitHub. You only get it once.' },
    { label: 'Options', act: () => options(0), help: 'How modern the upgraded game should be.' },
    { label: 'Convert a save', act: chooseSave, off: !Object.keys(state.saves).length, help: 'Moves an old save file over to a game you upgraded here.' },
    { label: 'Start', act: start, off: !ready, line: true, help: 'Takes 10 to 40 minutes. Nothing you picked gets changed or sent anywhere.' },
  ];
  if (at === undefined) at = !g ? 0 : !base ? 1 : !(state.engine && state.sources) ? 2 : 5;
  menu($('menu'), rows, at);
  tell(typeof rows[at].help === 'function' ? rows[at].help() : rows[at].help);
}

async function pickGame() {
  const f = await askFile('.gba,application/octet-stream');
  if (!f) return;
  const bytes = await f.arrayBuffer(), b = new Uint8Array(bytes), code = String.fromCharCode(...b.subarray(0xAC, 0xB0));
  if (b.length < 0x100000 || b[0xB2] !== 0x96) return tell(`${f.name} isn’t a GBA game. If it’s a .zip, unpack it first.`);
  if (!/^BP[RG]E$/.test(code)) return tell(code.startsWith('BPE') ? 'That’s an Emerald hack. This only does FireRed and LeafGreen for now.' : `That game’s code is ${code}. This only does English FireRed, LeafGreen and their hacks.`);
  const sum = hex(await crypto.subtle.digest('SHA-1', bytes));
  state.need = code + (b[0xBC] ? 1 : 0);
  state.game = { name: f.name.replace(/\.gba$/i, ''), bytes, title: ORIGINALS[sum] ? `The original ${ORIGINALS[sum][1]}` : `A hack of ${NAME[state.need]}` };
  home();
}

async function pickBase() {
  const f = await askFile('.gba,application/octet-stream');
  if (!f) return;
  const bytes = await f.arrayBuffer(), known = ORIGINALS[hex(await crypto.subtle.digest('SHA-1', bytes))];
  if (!known) return tell(`${f.name} isn’t an untouched original. Look for a clean English ${NAME[need()]}, unzipped.`);
  state.originals[known[0]] = true;
  await store.set('original ' + known[0], bytes);
  home();
  if (known[0] !== need()) tell(`That’s ${known[1]}. It’s remembered, but this hack was built on ${NAME[need()]}.`);
}

async function download(url, step) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(r.status);
  const all = [], reader = r.body.getReader();
  let n = 0;
  for (;;) { const { done, value } = await reader.read(); if (done) break; all.push(value); n += value.length; step(n); }
  return new Blob(all).arrayBuffer();
}
const rightEngine = bytes => new TextDecoder('latin1').decode(new Uint8Array(bytes.slice(-40))) === ENGINE.sha;

async function getEngine() {
  if (state.engine && state.sources) return;
  try {
    if (!state.engine) {
      let bytes = null;
      if (inApp) {
        tell('Getting the engine.');
        bytes = await download('net/engine.zip', n => tell(`Getting the engine. ${mb(n)} of about ${ENGINE.mb} MB.`));
      } else bytes = await engineByHand();
      if (!bytes) return;
      if (!rightEngine(bytes)) return tell('That’s not the zip this needs. It has to be the exact version from the link.');
      await store.set('engine', bytes);
      state.engine = true;
      navigator.storage && navigator.storage.persist && navigator.storage.persist();
    }
    const list = await (await fetch('base/list.json')).json(), files = {};
    let next = 0, done = 0;
    await Promise.all(Array.from({ length: 10 }, async () => {
      while (next < list.files.length) {
        const p = list.files[next++];
        for (let go = 0; ; go++) {
          const r = await fetch(`https://raw.githubusercontent.com/pret/pokefirered/${list.commit}/${p}`).catch(() => null);
          if (r && r.ok) { files[p] = await r.text(); break; }
          if (go > 3) throw new Error(p);
          await new Promise(w => setTimeout(w, 700 * (go + 1)));
        }
        tell(`Getting the notes on ${NAME[need()]}. ${++done} of ${list.files.length}.`);
      }
    }));
    await store.set('sources', JSON.stringify(files));
    state.sources = true;
    home();
  } catch (e) { home(2); tell('The download stopped. Check your connection and try again.'); }
}

// GitHub doesn't let a web page fetch the zip, so the browser downloads it and the person picks it
function engineByHand() {
  return new Promise(ok => {
    menu($('menu'), [
      { label: 'Download the zip', act: () => { const a = document.createElement('a'); a.href = ENGINE.url; a.click(); tell('Once it’s finished, tap Pick the zip.'); }, help: `Saves the engine’s zip from GitHub, about ${ENGINE.mb} MB. Don’t unpack it.` },
      { label: 'Pick the zip', act: async () => { const f = await askFile('.zip,application/zip'); if (f) { home(2); ok(await f.arrayBuffer()); } }, help: 'Pick the zip you just downloaded.' },
      { label: 'Back', act: () => { home(2); ok(null); }, help: 'Back to the menu.' },
    ]);
    tell('Your browser has to download this one. Two steps, only once.');
  });
}

function options(at) {
  show('options');
  const rows = OPTIONS.map((o, i) => {
    const n = Math.max(0, o.values.findIndex(v => v[0] === state.options[o.key]));
    return { label: o.label, value: o.values[n][1], help: o.help[n], pick: d => { state.options[o.key] = o.values[(n + d + o.values.length) % o.values.length][0]; store.set('options', state.options); options(i); } };
  });
  rows.push({ label: 'Back', act: () => home(3), help: 'Back to the menu. Your choices are remembered.', line: true });
  menu($('choices'), rows, at);
  tell(rows[at].help);
  $('choices').querySelectorAll('button')[at].focus({ preventScroll: true });
}

// ---- the work ----------------------------------------------------------------------------------------------------------------------------
const STAGES = { tools: ['Packing', 'Getting the tools ready.'], convert: ['Moving in', 'Reading your game and moving maps, trainers, scripts and music across.'],
  pictures: ['Pictures and sound', 'Getting every picture and song ready for the new engine.'], compile: ['Building', 'Building the new game. This is the long part.'], link: ['Last bits', 'Putting the ROM together.'] };
const PART = { tools: [0, .01], convert: [.01, .33], build: [.33, 1] };
let host = null, lock = null, timer = 0;

function helper() { if (!host) host = new Worker('host.js', { type: 'module' }); return host; }
function away(on) {
  if (inApp) fetch(`net/working?on=${on ? 1 : 0}&key=${appKey}`).catch(() => {});
  else if (on && navigator.wakeLock) navigator.wakeLock.request('screen').then(l => { lock = l; }).catch(() => {}); else if (lock) { lock.release(); lock = null; }
}
document.addEventListener('visibilitychange', () => { if (timer && !inApp && document.visibilityState === 'visible') away(true); });
addEventListener('beforeunload', e => { if (timer) e.preventDefault(); });

async function start() {
  const g = state.game, o = state.options, began = Date.now(), lines = [];
  let stage = 'tools', part = 0;
  show('work');
  $('workname').textContent = g.name; $('log').hidden = true; $('log').textContent = '';
  const progress = p => { part = Math.max(part, p); const n = Math.floor(part * 100); $('bar').firstElementChild.style.width = `${part * 100}%`; $('bar').setAttribute('aria-valuenow', n); Route.go(part * .97); if (inApp && n !== progress.last) { progress.last = n; fetch(`net/progress?part=${n}&key=${appKey}`).catch(() => {}); } };
  progress(0); Route.mood('walk');
  const words = () => `${STAGES[stage][1]} ${inApp ? 'You can use other apps meanwhile.' : 'Keep this page open.'}`;
  const rows = [
    { label: 'Show what it’s doing', act: () => { $('log').hidden = !$('log').hidden; $('log').scrollTop = 1e9; }, help: words },
    { label: 'Stop', act: () => { if (rows.sure) { finish(); home(5); } else { rows.sure = true; tell('Tap Stop again to give up on this upgrade.'); } }, help: () => rows.sure ? 'Tap Stop again to give up on this upgrade.' : 'Gives up on this upgrade. You’d have to start over.' },
  ];
  menu($('workmenu'), rows); tell(words());
  const clock = () => { const s = Math.floor((Date.now() - began) / 1000); $('clock').textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
  const finish = () => { clearInterval(timer); timer = 0; away(false); if (host) host.terminate(); host = null; };
  timer = setInterval(clock, 1000); clock(); away(true);
  const cores = navigator.hardwareConcurrency || 2, memory = navigator.deviceMemory || 4, workers = Math.max(1, Math.min(memory <= 2 ? 1 : memory <= 4 ? 2 : 4, cores - 1 || 1));
  const [base, engineZip, sources] = await Promise.all([store.get('original ' + need()), store.get('engine'), store.get('sources')]);
  const w = helper();
  w.onerror = e => wrong(e.message, '');
  const wrong = (text, log) => { finish(); trouble(g.name, text, (log || lines.join('\n')) + `\n${text}`); };
  w.onmessage = ({ data }) => {
    if (data.what === 'stage') { stage = data.stage; $('stage').textContent = STAGES[stage][0]; if (!rows.sure) tell(words()); if (stage === 'convert') progress(PART.convert[0]); if (stage === 'pictures' && part < .33) progress(.33); }
    if (data.what === 'step') { const [a, b] = stage === 'convert' ? PART.convert : PART.build; progress(a + (b - a) * data.done / data.total); }
    if (data.what === 'line') { lines.push(data.line); $('log').textContent += data.line + '\n'; if (!$('log').hidden) $('log').scrollTop = 1e9; }
    if (data.what === 'savemap') { state.saves[g.name] = data.savemap; store.set('saves', state.saves); }
    if (data.what === 'wrong') wrong(data.text, data.log);
    if (data.what === 'done') {
      const took = Math.round((Date.now() - began) / 60000);
      if (!inApp) { finish(); done(g.name, data, took); return; }
      keep(`${g.name} upgraded.gba`, data.rom).then(said => { finish(); done(g.name, data, took, said); });      // Android may close the app before anyone looks: save first
    }
  };
  const { species, ...rest } = o;
  w.postMessage({ cmd: 'upgrade', hack: g.bytes.slice(0), base, engineZip, sources, workers, options: { ...rest, keep_all_species: species === 'all', include_forms: species === 'forms' ? 'regional,mega' : '' } });
}

// ---- after it --------------------------------------------------------------------------------------------------------------------------------
async function keep(name, bytes) {
  if (inApp) {
    const r = await fetch(`net/keep?name=${encodeURIComponent(name)}&key=${appKey}`, { method: 'POST', body: bytes });
    return r.ok ? `Saved as ${await r.text()}.` : 'Android wouldn’t save the file. Check there’s room left.';
  }
  const a = document.createElement('a'), url = URL.createObjectURL(new Blob([bytes], { type: 'application/octet-stream' }));
  a.href = url; a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(url), 60000);
  return `Saving ${name}.`;
}
function details(blocks) {
  const d = $('details');
  d.replaceChildren();
  for (const [title, lines] of blocks) { const h = document.createElement('h3'); h.textContent = title; d.append(h); for (const l of lines) { const p = document.createElement('p'); p.textContent = l; d.append(p); } }
}
function done(name, r, took, said) {
  show('finish'); Route.mood('done');
  $('finishname').textContent = name; $('details').hidden = true;
  const file = `${name} upgraded.gba`, lead = l => l[0].toUpperCase() + l.slice(1);
  details([['Came across', r.summary.carried.map(lead)], ['Didn’t', r.summary.left.filter(l => !l.startsWith('custom code')).map(lead)]]);
  const all = `It’s done! It took ${took} ${took === 1 ? 'minute' : 'minutes'} and uses ${mb(r.summary.size)} of 32 MB.${said ? ' ' + said : ''}`;
  menu($('finishmenu'), [
    { label: said ? 'Save it again' : 'Save the game', act: async () => tell(await keep(file, r.rom)), help: `Saves ${file}. Play it in any GBA emulator.` },
    { label: 'Convert a save', act: () => convertSave(name), off: !state.saves[name], help: 'Brings your old save along. Pick the .sav from the old game.' },
    { label: 'What came across', act: () => { $('details').hidden = !$('details').hidden; }, help: 'What was moved, and what the new engine has no place for.' },
    { label: 'Upgrade another', act: () => { state.game = null; home(0); }, line: true, help: 'Save this one first. It isn’t kept here.' },
  ]);
  tell(all);
}
function trouble(name, text, log) {
  show('finish'); Route.mood('idle');
  $('finishname').textContent = name; $('details').hidden = true;
  const memory = /memory|allocation/i.test(text);
  details([['What happened', [text]]]);
  menu($('finishmenu'), [
    { label: 'Back', act: () => home(5), help: memory ? 'Your device ran out of memory. Close other apps and try again.' : 'Back to the menu. Your files are still picked.' },
    { label: 'What happened', act: () => { $('details').hidden = !$('details').hidden; }, help: 'The message it stopped with.' },
    { label: 'Save the report', act: async () => tell(await keep(`${name} report.txt`, new TextEncoder().encode(log))), help: 'A text file to send along when you ask for help.' },
  ]);
  tell(memory ? 'It ran out of memory. Close other apps and try again.' : 'It couldn’t finish this one. Save the report if you want to ask about it.');
}

function chooseSave() {
  const names = Object.keys(state.saves);
  if (names.length === 1) return convertSave(names[0]);
  menu($('menu'), [...names.map(n => ({ label: n, act: () => convertSave(n), help: 'Pick the .sav from the old version of this game.' })), { label: 'Back', act: () => home(4), help: 'Back to the menu.', line: true }]);
  tell('Which game is the save for?');
}
async function convertSave(name) {
  const f = await askFile('.sav,.srm,application/octet-stream');
  if (!f) return;
  tell('Converting the save. This takes a few seconds.');
  const w = helper();
  w.onmessage = async ({ data }) => {
    if (data.what === 'wrong') return tell(/expected a 128 KB/.test(data.text) ? 'That file isn’t a 128 KB save. Use the .sav, not a save state.' : 'That save couldn’t be read. Make sure it’s from the old version of this game.');
    if (data.what !== 'save') return;
    const said = await keep(f.name.replace(/\.\w+$/, '') + ' upgraded.sav', data.save);
    const lost = /WARNING: (\d+)/.exec(data.said);
    tell(lost ? `${said} ${lost[1]} Pokémon didn’t fit in the 14 boxes, so keep the old save.` : `${said} Give it the same name as the new game so your emulator finds it.`);
  };
  w.postMessage({ cmd: 'save', save: await f.arrayBuffer(), map: state.saves[name] });
}

(async () => {
  state.options = Object.assign({}, DEFAULTS, await store.get('options'));
  state.saves = await store.get('saves') || {};
  for (const k of Object.keys(NAME)) if (await store.get('original ' + k)) state.originals[k] = true;
  state.engine = !!await store.get('engine'); state.sources = !!await store.get('sources');
  home();
  if (!inApp && 'serviceWorker' in navigator && location.protocol === 'https:') navigator.serviceWorker.register('sw.js');
})();
