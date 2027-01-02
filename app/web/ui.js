'use strict';
const $ = id => document.getElementById(id);
const ENGINE = { sha: 'ENGINE_SHA', repo: 'rh-hideout/pokeemerald-expansion', mb: 60 };
ENGINE.url = `https://codeload.github.com/${ENGINE.repo}/zip/${ENGINE.sha}`;
const ORIGINALS = {
  '41cb23d8dccc8ebd7c649cd8fbb58eeace6e2fdc': ['BPRE0', 'FireRed 1.0'], 'dd5945db9b930750cb39d00c84da8571feebf417': ['BPRE1', 'FireRed 1.1'],
  '574fa542ffebb14be69902d1d36f1ec0a4afd71e': ['BPGE0', 'LeafGreen 1.0'], '7862c67bdecbe21d1d69ce082ce34327e1c6ed5e': ['BPGE1', 'LeafGreen 1.1'], 'f3ae088181bf583e55daf962a92bb46f4f1d07b7': ['BPEE0', 'Emerald'],
  'f28b6ffc97847e94a6c21a63cacf633ee5c8df1e': ['AXVE0', 'Ruby 1.0'], '610b96a9c9a7d03d2bafb655e7560ccff1a6d894': ['AXVE1', 'Ruby 1.1'], '5b64eacf892920518db4ec664e62a086dd5f5bc8': ['AXVE2', 'Ruby 1.2'],
  '3ccbbd45f8553c36463f13b938e833f652b793e4': ['AXPE0', 'Sapphire 1.0'], '4722efb8cd45772ca32555b98fd3b9719f8e60a9': ['AXPE1', 'Sapphire 1.1'], '89b45fb172e6b55d51fc0e61989775187f6fe63c': ['AXPE2', 'Sapphire 1.2'] };
const SKIP_SWITCHES = 'SWITCHES_LEFT_OUT'.split(' ');
const NAME = Object.fromEntries(Object.values(ORIGINALS));
const inApp = location.hostname === '127.0.0.1' && location.hash.startsWith('#app');
const APP = 'APP_VERSION', PAGES = 'https://xbaconator9000x.github.io/Pokemon-Upgrade-Project/', FILES = 'https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/raw/downloads/';
const appKey = (location.hash.split('=')[1] || '').split('&')[0], again = location.hash.endsWith('&again');          // again: Android closed the page in the middle of a game

// ---- what is kept between visits (the original game, the engine, options) --------------------------------------------------------
const store = (() => {
  const open = new Promise((ok, no) => { const r = indexedDB.open('upgrade', 1); r.onupgradeneeded = () => r.result.createObjectStore('kept'); r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); });
  const ask = async (mode, f) => { const db = await open; return new Promise((ok, no) => { const t = db.transaction('kept', mode), r = f(t.objectStore('kept')); t.oncomplete = () => ok(r.result); t.onerror = () => no(t.error); }); };
  return { get: k => ask('readonly', s => s.get(k)).catch(() => undefined), set: (k, v) => ask('readwrite', s => s.put(v, k)).catch(() => undefined) };
})();

const state = { going: null, last: null, game: null, need: null, originals: {}, engine: false, sources: {}, choices: {}, switches: {}, saves: {} };
let STYLES = [];
let SECTIONS = [];                                              // options.json, the converter's own list

// ---- the text box and the menus --------------------------------------------------------------------------------------------------
function tell(words) { $('words').textContent = words; $('text').classList.toggle('long', words.length > 150); $('words').scrollTop = 0; }
function mb(n) { return `${(n / 1048576).toFixed(n < 10485760 ? 1 : 0)} MB`; }
function show(id) { for (const s of ['home', 'news', 'options', 'work', 'finish', 'change', 'edit', 'report']) $(s).hidden = s !== id; }

// rows: {label, value, todo, help, act, off, line, pick(step)}
function menu(ul, rows, at = 0) {
  ul.replaceChildren();
  rows.forEach((r, i) => {
    const li = document.createElement('li'), b = document.createElement('button');
    if (r.text !== undefined) {
      const l = document.createElement('label'), s = document.createElement('span'), f = document.createElement('input');
      l.className = 'typed'; s.className = 'label'; s.textContent = r.label; f.type = 'text'; f.value = r.text; f.placeholder = r.hint || 'Nobody'; f.autocomplete = 'off'; f.spellcheck = false;
      f.onfocus = () => { for (const o of ul.children) o.classList.remove('on'); li.classList.add('on'); tell(r.help); };
      f.onchange = () => r.set(f.value.trim());
      if (r.live) { f.enterKeyHint = 'search'; f.oninput = () => r.live(f.value); }
      if (r.enter) f.onkeydown = e => { if (e.key === 'Enter') r.enter(); };
      l.append(s, f); li.append(l); ul.append(li); if (i === at) li.classList.add('on');
      return;
    }
    if (r.small) li.classList.add('small');
    b.type = 'button';
    const label = document.createElement('span');
    label.className = 'label'; label.textContent = r.label; b.append(label);
    if (r.value !== undefined) {
      const v = document.createElement('span');
      v.className = 'value' + (r.todo ? ' todo' : ''); v.textContent = r.value;
      if (r.pick) { const p = document.createElement('span'); p.className = 'picker'; p.append(document.createElement('i'), v, document.createElement('i')); b.append(p); } else b.append(v);
    }
    b.disabled = !!r.off;
    if (r.line) li.classList.add('line');
    const choose = () => { for (const o of ul.children) o.classList.remove('on'); li.classList.add('on'); tell(typeof r.help === 'function' ? r.help() : r.help); };
    b.onfocus = choose;
    b.onpointermove = () => { if (!li.classList.contains('on')) choose(); };      // not pointerenter: a list that appears under a resting mouse isn't a choice
    b.onclick = e => {
      choose();
      if (!r.pick) return r.act && r.act();
      const x = b.querySelector('.picker').getBoundingClientRect().left, left = e.detail && e.clientX > x - 15 && e.clientX < x + 24;      // on the left arrow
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
const small = (navigator.deviceMemory || 4) <= 2;
const going = () => state.going && state.game && state.going.name === state.game.name && state.going.bytes.byteLength === state.game.bytes.byteLength;
const need = () => state.need || 'BPRE0';
const red = () => /^AX/.test(need());                                  // Ruby or Sapphire
const emerald = () => need() === 'BPEE0' || red();                      // they move into Emerald's side of the engine
const notes = () => red() ? 'sources ruby' : emerald() ? 'sources emerald' : 'sources';          // the original's source, which the converter reads names from
const gotEngine = () => state.engine && state.sources[notes()];
function home(at) {
  show('home'); Route.mood('idle');
  const g = state.game, base = state.originals[need()], ready = g && base && gotEngine();
  const rows = g && g.made ? rulesRows(g) : [
    { label: 'Your game', value: g ? g.name : 'Pick it', todo: !g, act: pickGame, help: g ? `${g.title}, ${mb(g.bytes.byteLength)}. Tap to pick another.` : 'Pick the FireRed, LeafGreen, Ruby, Sapphire or Emerald hack you want to upgrade. It has to be a .gba file.' },
    { label: NAME[need()], value: base ? 'Ready' : 'Pick it', todo: !base, act: pickBase, help: base ? 'The untouched original. Remembered on this device.' : `Your own untouched copy of ${NAME[need()]}. Your game gets compared with it. You only pick it once.` },
    { label: 'New engine', value: gotEngine() ? 'Ready' : state.engine ? 'Get the notes' : `Get it, ${ENGINE.mb} MB`, todo: !gotEngine(), act: getEngine, help: gotEngine() ? 'pokeemerald-expansion by RHH. Remembered on this device.' : state.engine ? `The engine is here. This game also needs the notes on ${NAME[need()]}, a few MB, once.` : 'The new engine comes straight from its makers on GitHub. You only get it once.' },
    { label: 'Options', value: styleNow() >= 0 ? STYLES[styleNow()].label : changed() ? `${changed()} changed` : 'Standard', act: () => options(0), help: 'Day and night, followers, battle rules and more, or a whole Heart & Soul style at once.' },
    { label: 'Convert a save', act: chooseSave, off: !Object.keys(state.saves).length, help: 'Moves an old save file over to a game you upgraded here.' },
    { label: going() ? 'Carry on' : 'Start', act: () => start(), off: !ready, line: true, help: () => (going() ? 'This one was cut off. It goes on from where it stopped.' : 'Takes 5 to 30 minutes. Nothing you picked gets changed or sent anywhere.') + (small ? ' This device is short on memory, so close other apps first.' : '') },
  ];
  if (state.source) rows.push({ label: 'Change the game', value: state.source, act: () => change(state.source), help: 'Change what people say, trainers, scripts or anything else in the last game you upgraded, and build it again right here.' });
  else rows.push({ label: 'Build a source zip', act: buildZip, help: 'For the source of an upgraded game that you changed somewhere else. Pick the zip and this builds the game from it.' });
  if (state.last) rows.push({ label: 'Last game', value: state.last.name, act: () => done(state.last.name, state.last, state.last.took), help: 'The last one you upgraded here. Save it again or see what came across.' });
  rows.push({ label: 'Report a problem', act: () => toDev('home'), help: 'Found something broken, or something that should have come across? Tell the dev here.' });
  rows.push({ label: 'App version', value: fresh ? `${fresh.app} is out` : APP, todo: !!fresh, act: checkNow, help: fresh ? `You have ${APP}. Tap to see what’s new.` : 'Tap to check for a newer version.' });
  if (at === undefined) at = g && g.made ? (state.sources[kept(g.made)] ? 2 : 1) : !g ? 0 : !base ? 1 : !gotEngine() ? 2 : 5;
  menu($('menu'), rows, at);
  tell(typeof rows[at].help === 'function' ? rows[at].help() : rows[at].help);
}

async function pickGame() {
  const f = await askFile('.gba,application/octet-stream');
  if (!f) return;
  const bytes = await f.arrayBuffer(), b = new Uint8Array(bytes), code = String.fromCharCode(...b.subarray(0xAC, 0xB0));
  if (b.length < 0x100000 || b[0xB2] !== 0x96) return tell(`${f.name} isn’t a GBA game. If it’s a .zip, unpack it first.`);
  const made = madeWith(b), name = f.name.replace(/\.gba$/i, '');
  if (made) {
    if (find(b, 'Mirror Thief') >= 0) return tell(`${f.name} has the play rules already. If it was upgraded here, pick the game it was made from.`);
    const own = Object.values(OWN).find(o => o[0] === made);
    if (!own && !RULES.includes(minor(made))) return tell(`${f.name} was made with pokeemerald-expansion ${made}. The play rules only go into games made with ${RULES[0]} to ${RULES[RULES.length - 1]} so far.`);
    state.need = null;
    state.game = { name, bytes, made, title: own ? `${own[1]}, which has an engine of its own` : `Made with pokeemerald-expansion ${made}`, own: own && own[1] };
    state.sources[kept(made)] = !!await store.get(kept(made));
    Route.town(Scene.read(bytes));
    return home();
  }
  const own = !/^(BP[RGE]|AX[VP])E$/.test(code), said = new TextDecoder('latin1').decode(b.subarray(0x108, 0x128)).split('\0')[0];
  const source = own && { 'pokemon emerald version': 'BPEE', 'pokemon red version': 'BPRE', 'pokemon green version': 'BPGE' }[said];       // compiled from source, with a code of its own
  if (own && !source) return tell(`That game’s code is ${code}. This only does English FireRed, LeafGreen, Ruby, Sapphire, Emerald and their hacks.`);
  const sum = hex(await crypto.subtle.digest('SHA-1', bytes));
  state.need = source ? source + (source !== 'BPEE' && b[0xBC] === 1 ? 1 : 0) : code + Math.min(b[0xBC], code[0] === 'A' ? 2 : 1);
  state.game = { name, bytes, title: ORIGINALS[sum] ? `The original ${ORIGINALS[sum][1]}` : `A hack of ${NAME[state.need]}` };
  Route.town(Scene.read(bytes));
  home();
}

// ---- games that have the engine already: they get the play rules (upc/graft.py) ------------------------------------------------------------
const RULES = ['1.7', '1.8', '1.9', '1.10', '1.11', '1.12', '1.13', '1.14', '1.15', '1.16', '1.17', '1.18'];
const BUILDS = { BPEE: 'pokeemerald', BPRE: 'pokefirered', BPGE: 'pokeleafgreen', AXVE: 'pokeruby', AXPE: 'pokesapphire' };
const PRINTS = ['https://raw.githubusercontent.com/xbaconator9000x/Pokemon-Upgrade-Project/engines/', 'https://cdn.jsdelivr.net/gh/xbaconator9000x/Pokemon-Upgrade-Project@engines/'];
const OWN = { MONE: ['monomyth', 'Pokémon Monomyth'] };         // games with an engine of their own (upc/graft_emerald.py)
const kept = made => `engine ${made}`, minor = made => made.split('.').slice(0, 2).join('.');
function find(b, words, from = 0, to = b.length) {              // words the way the games write them
  const code = [...words].map(c => c === ' ' ? 0 : c >= 'a' ? c.charCodeAt(0) + 0x74 : c.charCodeAt(0) + 0x7A);
  for (let i = b.indexOf(code[0], from); i >= 0 && i < to; i = b.indexOf(code[0], i + 1)) { let k = 1; while (k < code.length && b[i + k] === code[k]) k++; if (k === code.length) return i; }
  return -1;
}
function madeWith(b) {                                          // as graft.version, or who has an engine of its own
  const own = OWN[String.fromCharCode(...b.subarray(0xAC, 0xB0))];
  if (own) return own[0];
  const head = new TextDecoder('latin1').decode(b.subarray(0, 0x1000)), i = head.indexOf('RHHEXP');
  if (i > 0) return `${b[i + 6]}.${b[i + 7]}.${b[i + 8]}`;
  if (head.slice(0xAC, 0xAF) !== 'BPE' || find(b, 'Poison Puppeteer') < 0) return null;
  const one = find(b, 'Bulbasaur');                             // 1.11 doesn't say so
  return one > 0 && find(b, 'Ivysaur', one, one + 0x400) > 0 ? '1.11.4' : null;
}
function rulesRows(g) {
  const got = state.sources[kept(g.made)];
  return [
    { label: 'Your game', value: g.name, act: pickGame, help: `${g.title}, ${mb(g.bytes.byteLength)}. Tap to pick another.` },
    { label: 'Notes on its engine', value: got ? 'Ready' : 'Get them', todo: !got, act: () => getPrint(g.made), help: got ? `For ${g.own || `games made with ${g.made}`}. Remembered on this device.` : `What the app has to know about ${g.own || `version ${g.made}`}, about 3 MB. You only get it once.` },
    { label: 'Add the rules', act: addRules, off: !got, line: true, help: `This game ${g.own ? 'keeps its own engine' : 'has the new engine already'}, so nothing gets converted. It gets the randomiser, Nuzlocke and challenge settings. Takes a minute or two.` },
  ];
}
async function fromOne(places, path) {
  for (let go = 0; go < 6; go++) {
    const r = await fetch(places[go % places.length] + path).catch(() => null);
    if (r && r.ok) return r;
    await new Promise(w => setTimeout(w, 400 * go));
  }
  throw new Error(path);
}
async function getPrint(made) {
  if (state.sources[kept(made)]) return;
  try {
    tell('Getting the notes.');
    const print = await (await fromOne(PRINTS, `${minor(made)}.gz`)).arrayBuffer();
    const all = new Uint8Array(await new Response(new Blob([print]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()), n = new DataView(all.buffer).getUint32(0, true);
    const more = JSON.parse(new TextDecoder().decode(all.subarray(4, 4 + n))).more, files = {};
    const every = await (await fromOne(PRINTS, 'headers.json')).json(), [commit, less, also] = every[made] || [more.commit, [], []];      // each release has its own headers
    const wanted = more.files.filter(p => !less.includes(p)).concat(also), left = [...wanted];
    const repo = more.repo || ENGINE.repo, places = [`https://raw.githubusercontent.com/${repo}/${commit}/`, `https://cdn.jsdelivr.net/gh/${repo}@${commit}/`];
    await Promise.all(Array.from({ length: 10 }, async () => { while (left.length) { const p = left.pop(); files[p] = await (await fromOne(places, p)).text(); tell(`Getting the notes. ${Object.keys(files).length} of ${wanted.length}.`); } }));
    await store.set(kept(made), { print, files: JSON.stringify(files) });
    state.sources[kept(made)] = true;
    home();
  } catch (e) { home(1); tell('The download stopped. Check your connection and try again.'); }
}
async function addRules() {
  const g = state.game, about = await facts(g), began = Date.now(), lines = [], { print, files } = await store.get(kept(g.made));
  show('work'); $('workname').textContent = g.name; $('log').hidden = true; $('log').textContent = ''; $('stage').textContent = 'Adding the rules';
  const progress = p => { $('bar').firstElementChild.style.width = `${p * 100}%`; $('bar').setAttribute('aria-valuenow', Math.floor(p * 100)); Route.go(p * .97); };
  const finish = () => { clearInterval(timer); timer = 0; away(false); if (host) host.terminate(); host = null; }, words = 'Finding everything in your game and adding the rules. Keep this open.';
  progress(.05); Route.mood('walk');
  menu($('workmenu'), [
    { label: 'Show what it’s doing', act: () => { $('log').hidden = !$('log').hidden; }, help: words },
    { label: 'Stop', act: () => { finish(); home(2); }, help: 'Stops it. Nothing has been changed.' },
  ]);
  tell(words);
  const clock = () => { const s = Math.floor((Date.now() - began) / 1000); $('clock').textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
  timer = setInterval(clock, 1000); clock(); away(true);
  const w = helper(), wrong = (text, log) => { finish(); noteDown(about, { kind: 'failed', stage: 'Adding the rules', error: text, log: log || lines.join('\n') }); trouble(g.name, text, `${log || lines.join('\n')}\n${text}`); };
  w.onerror = e => wrong(e.message);
  w.onmessage = ({ data }) => {
    if (data.what === 'line') { lines.push(data.line); $('log').textContent += data.line + '\n'; const m = /^\[(\d)\/4\]/.exec(data.line); if (m) progress([0, .2, .3, .6, .95][m[1]]); }
    if (data.what === 'wrong') wrong(data.text, data.log);
    if (data.what !== 'done') return;
    const took = Math.max(1, Math.round((Date.now() - began) / 60000)), last = { name: g.name, rom: data.rom, rules: data.rules, log: data.log, took };
    state.last = last; store.set('last', last);
    noteDown(about, { kind: 'done', stage: 'Adding the rules', took, left: data.rules.off.map(o => `greyed out: ${o}`), log: data.log });
    if (!inApp) { finish(); return done(g.name, last, took); }
    keep(`${g.name} with rules.gba`, data.rom).then(said => { finish(); done(g.name, last, took, said); });
  };
  w.postMessage({ cmd: 'rules', hack: g.bytes.slice(0), print: print.slice(0), files });
}

// a game compiled from source has next to none of the original's code in place
function compiled(game, base) {
  const a = new Uint32Array(game, 0x10000, 0x8000), b = new Uint32Array(base, 0x10000, 0x8000);
  let same = 0;
  for (let i = 0; i < a.length; i++) same += a[i] === b[i];
  return same < a.length / 4;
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
  if (gotEngine()) return;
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
    const kept = notes(), from = red() ? 'pokeruby' : emerald() ? 'pokeemerald' : 'pokefirered', list = await (await fetch(red() ? 'base/list-ruby.json' : emerald() ? 'base/list-emerald.json' : 'base/list.json')).json();
    const files = JSON.parse(await store.get(kept + ' so far') || '{}'), left = list.files.filter(p => !(p in files));
    // GitHub turns a phone away for a while when it asks for a lot of small files; the same files are at jsDelivr
    const places = [`https://raw.githubusercontent.com/pret/${from}/${list.commit}/`, `https://cdn.jsdelivr.net/gh/pret/${from}@${list.commit}/`];
    let next = 0, done = list.files.length - left.length, place = 0, stop = null;
    await Promise.all(Array.from({ length: 10 }, async () => {
      while (next < left.length && !stop) {
        const p = left[next++];
        for (let go = 0; ; go++) {
          const at = place, r = await fetch(places[at] + p).catch(() => null);
          if (r && r.ok) { files[p] = await r.text(); break; }
          if (go > 5) { stop = p; return; }
          if (place === at) place = 1 - at;
          await new Promise(w => setTimeout(w, 500 * go));
        }
        tell(`Getting the notes on ${NAME[need()]}. ${++done} of ${list.files.length}.`);
      }
    }));
    if (stop) { await store.set(kept + ' so far', JSON.stringify(files)); throw new Error(stop); }
    await store.set(kept, JSON.stringify(files));
    await store.set(kept + ' so far', undefined);
    state.sources[kept] = true;
    home();
  } catch (e) { home(2); tell('The download stopped. Check your connection and try again. It goes on from where it was.'); }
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

// ---- options -----------------------------------------------------------------------------------------------------------------------------
const changed = () => Object.keys(state.choices).length + Object.keys(state.switches).length;
const chosen = o => o.many ? state.choices[o.key] || [] : o.text ? state.choices[o.key] || '' : Math.max(0, o.choices.findIndex(c => c.value === state.choices[o.key]));
const ownScreens = () => !emerald() && !state.choices.look;                   // the game keeps its own summary screen
function choose(key, value, standard) {                         // only what differs from the standard is kept
  if (standard) delete state.choices[key]; else state.choices[key] = value;
  store.set('choices', state.choices);
}
function page(title, rows, at, back) {
  const other = $('options').hidden || $('optionsname').textContent !== title;
  show('options'); $('optionsname').textContent = title;
  rows.push({ label: 'Back', act: back, help: 'Your choices are remembered.', line: true });
  menu($('choices'), rows, at);
  tell(typeof rows[at].help === 'function' ? rows[at].help() : rows[at].help);
  const b = $('choices').querySelectorAll('button, input')[at];
  if (b && b.tagName === 'BUTTON') b.focus({ preventScroll: !at });
  if (other && !at) scrollTo(0, 0);
}

// a style is many choices at once: none, one of the list, or whatever somebody put together
function styleNow() {
  const mine = state.choices, n = Object.keys(mine).length, same = s => n === Object.keys(s.choices).length && Object.entries(s.choices).every(([k, v]) => mine[k] === v);
  return Object.keys(state.switches).length ? -2 : !n ? -1 : Math.max(-2, (i => i < 0 ? -2 : i)(STYLES.findIndex(same)));
}
function pickStyle(step) {
  const now = styleNow(), count = STYLES.length + 1;
  if (now === -2 && pickStyle.sure !== true) { pickStyle.sure = true; setTimeout(() => { pickStyle.sure = false; }, 6000); return tell('That replaces the choices you made yourself. Tap again to do it.'); }
  pickStyle.sure = false;
  const next = now === -2 ? 0 : (now + 1 + step + count) % count - 1;
  state.choices = next < 0 ? {} : { ...STYLES[next].choices }; state.switches = {};
  store.set('choices', state.choices); store.set('switches', {});
  options(0);
}
function options(at) {
  const style = styleNow();
  const rows = [{ label: 'Style', value: style === -2 ? 'Your own' : style < 0 ? 'Standard' : STYLES[style].label, pick: pickStyle,
    help: style === -2 ? 'You’ve picked your own mix. This goes back to a ready-made one.' : style < 0 ? 'The newest engine as it comes, with your game’s own look. There’s also a Heart & Soul style.' : STYLES[style].help + ' You can still change anything below.' }];
  rows.push(...SECTIONS.map((s, i) => {
    const n = s.options.filter(o => state.choices[o.key] !== undefined).length;
    return { label: s.label, value: n ? `${n} changed` : 'Standard', act: () => section(i, 0), help: s.help };
  }));
  const n = Object.keys(state.switches).length;
  rows.push({ label: 'Every switch', value: n ? `${n} changed` : 'Standard', act: () => switches(0), line: true,
    help: state.engine ? 'All the engine’s own settings, for people who know them.' : 'All the engine’s own settings. Get the new engine first.' });
  rows.push({ label: 'Back to standard', off: !changed(), help: 'Undoes every choice.', act: () => { state.choices = {}; state.switches = {}; store.set('choices', {}); store.set('switches', {}); options(0); tell('Everything is back to standard.'); } });
  page('Options', rows, at, () => home(3));
}

function section(s, at) {
  const rows = SECTIONS[s].options.map((o, i) => {
    if (o.many) return { label: o.label, value: chosen(o).length ? chosen(o).map(v => o.many.find(m => m[0] === v)[1].replace(' forms', '')).join(', ') : 'Nothing', act: () => several(s, i, 0), help: o.help };
    if (o.text) return { label: o.label, text: chosen(o), set: v => choose(o.key, v, !v), help: o.help };
    if (o.screens && ownScreens()) return { label: o.label, value: 'Needs Look', todo: true, act: () => {}, help: 'Your game keeps its own summary screen. Change Look under The game to use this.' };
    if (o.key === 'look' && emerald()) return { label: o.label, value: 'New engine', todo: true, act: () => {}, help: 'The new engine is built on Emerald, so its menus are close to your game’s already. Other looks are for FireRed games.' };
    const n = chosen(o);
    return { label: o.label, value: o.choices[n].label, help: o.choices[n].help,
      pick: d => { const m = (n + d + o.choices.length) % o.choices.length; choose(o.key, o.choices[m].value, m === 0); section(s, i); } };
  });
  page(SECTIONS[s].label, rows, at, () => options(s + 1));
}

function several(s, i, at) {
  const o = SECTIONS[s].options[i], have = chosen(o);
  const rows = o.many.map(([value, label], k) => ({ label, value: have.includes(value) ? 'Yes' : 'No', help: o.help,
    pick: () => { const now = o.many.map(m => m[0]).filter(v => v === value ? !have.includes(v) : have.includes(v)); choose(o.key, now, !now.length); several(s, i, k); } }));
  page(o.label, rows, at, () => section(s, i));
}

// The engine's own switches, read out of the headers in its zip
const HEADERS = [['battle', 'Battles'], ['overworld', 'The world'], ['pokemon', 'Pokémon'], ['item', 'Items'], ['summary_screen', 'Summary screen']];
let found = null;
async function readSwitches() {
  if (found) return found;
  const zip = await store.get('engine'), v = new DataView(zip), b = new Uint8Array(zip), out = {};
  const taken = new Set(SKIP_SWITCHES);
  for (const s of SECTIONS) for (const o of s.options) for (const c of o.choices || []) for (const n of Object.keys(c.set || {})) taken.add(n);
  let end = b.length - 22;
  while (v.getUint32(end, true) !== 0x06054b50) end--;
  for (let at = v.getUint32(end + 16, true), n = v.getUint16(end + 10, true); n--;) {
    const long = v.getUint16(at + 28, true), name = new TextDecoder().decode(b.subarray(at + 46, at + 46 + long)), hit = /\/include\/config\/(\w+)\.h$/.exec(name);
    if (hit && HEADERS.some(h => h[0] === hit[1])) {
      const from = v.getUint32(at + 42, true), data = from + 30 + v.getUint16(from + 26, true) + v.getUint16(from + 28, true), bytes = b.slice(data, data + v.getUint32(at + 20, true));
      const text = v.getUint16(at + 10, true) ? await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).text() : new TextDecoder().decode(bytes);
      out[hit[1]] = [...text.matchAll(/^#define[ \t]+([A-Z]\w+)[ \t]+(TRUE|FALSE|GEN_LATEST|GEN_\d)[ \t]*(?:\/\/[ \t]*(.*))?$/gm)].filter(m => !taken.has(m[1]) && !m[1].startsWith('GEN_') && !/_FLAG_|_VAR_/.test(m[1]))
        .map(m => ({ name: m[1], now: m[2], help: (m[3] || 'The engine says nothing about this one.').trim() }));
    }
    at += 46 + long + v.getUint16(at + 30, true) + v.getUint16(at + 32, true);
  }
  return found = out;
}
async function switches(at) {
  if (!state.engine) return tell('Get the new engine first. The list is in there.');
  tell('Reading the engine’s settings.');
  const all = await readSwitches();
  const rows = HEADERS.map(([key, label], i) => { const n = all[key].filter(x => state.switches[x.name] !== undefined).length; return { label, value: n ? `${n} changed` : `${all[key].length}`, act: () => switchList(key, label, i, 0), help: 'These go straight to the engine. Not every mix has been tried, and some can stop the build.' }; });
  page('Every switch', rows, at, () => options(SECTIONS.length + 1));
}
function switchList(key, label, i, at) {
  const rows = found[key].map((x, k) => {
    const flag = x.now === 'TRUE' || x.now === 'FALSE', values = [undefined, ...(flag ? ['TRUE', 'FALSE'] : [3, 4, 5, 6, 7, 8, 9].map(n => `GEN_${n}`))], n = Math.max(0, values.indexOf(state.switches[x.name]));
    const word = v => v === undefined ? 'Auto' : v === 'TRUE' ? 'On' : v === 'FALSE' ? 'Off' : v.replace('GEN_', 'Gen ');
    return { label: x.name, small: true, value: word(values[n]), help: x.help,
      pick: d => { const v = values[(n + d + values.length) % values.length]; if (v === undefined) delete state.switches[x.name]; else state.switches[x.name] = v; store.set('switches', state.switches); switchList(key, label, i, k); } };
  });
  page(label, rows, at, () => switches(i));
}

// ---- a newer version of this app --------------------------------------------------------------------------------------------------------
let fresh = null, touched = false;                              // fresh: {app, news} when there is a newer one
addEventListener('pointerdown', () => { touched = true; }, true); addEventListener('keydown', () => { touched = true; }, true);
const newer = (a, b) => { const x = a.split('.').map(Number), y = b.split('.').map(Number); for (let i = 0; i < Math.max(x.length, y.length); i++) if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0); return false; };
async function look() {                                        // true: there is one; false: there isn't; null: nobody answered
  try {
    const late = new AbortController(), t = setTimeout(() => late.abort(), 10000);
    const r = await fetch(`${PAGES}version.json?${Date.now()}`, { cache: 'no-store', signal: late.signal }), v = r.ok ? await r.json() : null;
    clearTimeout(t);
    if (!v || !/^\d+(\.\d+)*$/.test(v.app || '')) return null;
    fresh = newer(v.app, APP) ? { app: v.app, news: String(v.news || '').slice(0, 400) } : null;
    return !!fresh;
  } catch (e) { return null; }
}
async function checkAtStart() {
  if (!await look() || $('home').hidden) return;
  if (touched || await store.get('skipped') === fresh.app) { if (!touched) home(); return; }
  offer();
}
async function checkNow() {
  tell('Checking for a newer version.');
  const found = await look();
  if ($('home').hidden) return;
  if (found) return offer();
  tell(found === null ? 'Couldn’t reach GitHub. Try again when you’re online.' : `You have the newest version, ${APP}.`);
}
function offer() {
  show('news'); $('newsname').textContent = `Version ${fresh.app} is out`;
  const skip = async () => { await store.set('skipped', fresh.app); home(); };
  menu($('newsmenu'), [
    { label: 'Update', act: update, help: () => `${fresh.news || 'There’s a newer version of this app.'} ${inApp ? 'Downloads in your browser. Open it to install it over this one.' : ''}`.trim() },
    { label: 'Not now', act: () => home(), help: 'Asks again next time you open the app.' },
    { label: 'Skip this version', act: skip, help: 'Stays quiet until the next one. You can still get it from the menu.' },
  ]);
  tell(`${fresh.news || 'There’s a newer version of this app.'} You have ${APP}.`);
}
async function update() {
  if (inApp) { location.href = `${FILES}Upgrade-Project.apk`; return tell('Your browser is getting it. Open the file when it’s done and Android installs it over this one. Your games and options stay.'); }
  if (!PAGES.startsWith(location.origin)) { location.href = `${FILES}Upgrade-Project-web.zip`; return tell('Getting the zip. Unpack it over the folder this page runs from.'); }
  tell('Getting the new version.');
  const s = 'serviceWorker' in navigator && await navigator.serviceWorker.getRegistration();
  if (s) {
    try {
      await s.update();
      const w = s.installing || s.waiting;
      if (w) await new Promise(ok => { const see = () => { if (/activated|redundant/.test(w.state)) ok(); }; w.onstatechange = see; see(); });
    } catch (e) { return tell('Couldn’t get it. Try again when you’re online.'); }
  }
  location.reload();
}

// ---- the work ----------------------------------------------------------------------------------------------------------------------------
const STAGES = { tools: ['Packing', 'Getting the tools ready.'], convert: ['Moving in', 'Reading your game and moving maps, trainers, scripts and music across.'],
  pictures: ['Pictures and sound', 'Getting every picture and song ready for the new engine.'], compile: ['Building', 'Building the new game. This is the long part.'], link: ['Last bits', 'Putting the ROM together.'] };
const PART = { tools: [0, .01], convert: [.01, .33], build: [.33, 1] };
let host = null, lock = null, timer = 0;

const remember = g => { state.going = g; return store.set('going', g); };
function helper() { if (!host) host = new Worker('host.js', { type: 'module' }); return host; }
function away(on) {
  if (inApp) fetch(`net/working?on=${on ? 1 : 0}&key=${appKey}`).catch(() => {});
  else if (on && navigator.wakeLock) navigator.wakeLock.request('screen').then(l => { lock = l; }).catch(() => {}); else if (lock) { lock.release(); lock = null; }
}
document.addEventListener('visibilitychange', () => { if (timer && !inApp && document.visibilityState === 'visible') away(true); });
addEventListener('beforeunload', e => { if (timer) e.preventDefault(); });

async function start(tries = 0) {
  const old = state.source && Object.keys(await editsOf(state.source)).length;
  if (old && !start.sure) { start.sure = true; setTimeout(() => { start.sure = false; }, 8000); return tell(`Your changes to ${state.source} go when this starts. Save its source first, under Change the game, or tap Start again.`); }
  start.sure = false; store.set('edits', null);
  const g = state.game, began = Date.now(), lines = [];
  let stage = 'tools', part = 0, full = false;
  show('work');
  $('workname').textContent = g.name; $('log').hidden = true; $('log').textContent = '';
  const progress = p => { part = Math.max(part, p); const n = Math.floor(part * 100); $('bar').firstElementChild.style.width = `${part * 100}%`; $('bar').setAttribute('aria-valuenow', n); Route.go(part * .97); if (inApp && n !== progress.last) { progress.last = n; fetch(`net/progress?part=${n}&key=${appKey}`).catch(() => {}); } };
  progress(0); Route.mood('walk');
  const words = () => `${STAGES[stage][1]} ${inApp ? 'You can use other apps meanwhile, but it’s quickest with this one open.' : 'Keep this page open.'}${full ? ' There’s hardly any room left on this device, so if it gets cut off it starts over.' : ''}`;
  const rows = [
    { label: 'Show what it’s doing', act: () => { $('log').hidden = !$('log').hidden; $('log').scrollTop = 1e9; }, help: words },
    { label: 'Stop', act: () => { if (rows.sure) { finish(); remember(null); home(5); } else { rows.sure = true; tell('Tap Stop again to give up on this upgrade.'); } }, help: () => rows.sure ? 'Tap Stop again to give up on this upgrade.' : 'Stops this upgrade. The finished pieces are kept, so the next try is quicker.' },
  ];
  menu($('workmenu'), rows); tell(words());
  const clock = () => { const s = Math.floor((Date.now() - began) / 1000); $('clock').textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
  const finish = () => { clearInterval(timer); timer = 0; away(false); if (host) host.terminate(); host = null; };
  timer = setInterval(clock, 1000); clock(); away(true);
  const cores = navigator.hardwareConcurrency || 2, memory = navigator.deviceMemory || 4, workers = Math.max(1, Math.min(memory <= 2 ? 1 : memory <= 4 ? 2 : 4, cores - 1 || 1) >> tries);
  const [base, engineZip, sources] = await Promise.all([store.get('original ' + need()), store.get('engine'), store.get(notes())]);
  state.source = null; store.set('source', null); if (state.last) state.last.source = false;      // the next one takes its room
  await remember({ name: g.name, bytes: g.bytes, title: g.title, need: need(), choices: { ...state.choices }, switches: { ...state.switches }, tries });
  const room = await (navigator.storage && navigator.storage.estimate ? navigator.storage.estimate().catch(() => null) : null);
  if (room && room.quota - room.usage < 250e6) { full = true; tell(words()); }
  let modern = null;
  if (compiled(g.bytes, base)) {
    const file = `${BUILDS[need().slice(0, 4)]}${+need()[4] ? `_rev${need()[4]}` : ''}-modern.gz`;
    modern = await store.get(file);
    if (!modern) { modern = await fromOne(PRINTS, file).then(r => r.arrayBuffer()).catch(() => null); if (modern) store.set(file, modern); }
  }
  const about = await facts(g, NAME[need()]);
  if (!timer) return;                                                                   // stopped meanwhile
  const w = helper();
  w.onerror = e => wrong(e.message, '');
  const wrong = (text, log) => { finish(); remember(null); noteDown(about, { kind: 'failed', stage: STAGES[stage][0], took: Math.round((Date.now() - began) / 60000), error: text, log: log || lines.join('\n') }); trouble(g.name, text, (log || lines.join('\n')) + `\n${text}`); };
  w.onmessage = ({ data }) => {
    if (data.what === 'stage') { stage = data.stage; $('stage').textContent = STAGES[stage][0]; if (!rows.sure) tell(words()); if (stage === 'convert') progress(PART.convert[0]); if (stage === 'pictures' && part < .33) progress(.33); }
    if (data.what === 'step') { const [a, b] = stage === 'convert' ? PART.convert : PART.build; progress(a + (b - a) * data.done / data.total); }
    if (data.what === 'line') { lines.push(data.line); $('log').textContent += data.line + '\n'; if (!$('log').hidden) $('log').scrollTop = 1e9; }
    if (data.what === 'savemap') { state.saves[g.name] = data.savemap; store.set('saves', state.saves); }
    if (data.what === 'wrong') wrong(data.text, data.log);
    if (data.what === 'done') {
      const took = Math.max(1, Math.round((Date.now() - began) / 60000));
      remember(null); noteDown(about, { kind: 'done', took, size: data.summary.size, carried: data.summary.carried, left: data.summary.left.filter(l => !l.startsWith('custom code')), gaps: data.summary.gaps, log: data.log });
      state.source = data.source ? g.name : null; store.set('source', state.source);
      if (!inApp) { finish(); state.last = { name: g.name, rom: data.rom, summary: data.summary, log: data.log, source: data.source, took }; store.set('last', state.last); done(g.name, data, took); return; }
      keep(`${g.name} upgraded.gba`, data.rom).then(said => { finish(); done(g.name, data, took, said); });      // Android may close the app before anyone looks: save first
    }
  };
  w.postMessage({ cmd: 'upgrade', hack: g.bytes.slice(0), base, engineZip, sources, modern, workers, options: { choices: state.choices, switches: state.switches } });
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
  if (r.rules) return ruled(name, r, took, said);
  const file = `${name} upgraded.gba`, lead = l => l[0].toUpperCase() + l.slice(1);
  const left = r.summary.left.filter(l => !l.startsWith('custom code')).map(l => lead(l.replace(/ \((see|listed in) [^)]*\)/, '')));
  details([['Came across', r.summary.carried.map(lead)], ['Didn’t', left.length ? left : ['Nothing it knows of.']]]);
  const all = `It’s done! It took ${took} ${took === 1 ? 'minute' : 'minutes'} and uses ${mb(r.summary.size)} of 32 MB.${said ? ' ' + said : ''}`;
  menu($('finishmenu'), [
    { label: said ? 'Save it again' : 'Save the game', act: async () => tell(await keep(file, r.rom)), help: `Saves ${file}. Play it in any GBA emulator.` },
    devRow(name, () => done(name, r, took, said)),
    { label: 'Convert a save', act: () => convertSave(name), off: !state.saves[name], help: 'Brings your old save along. Pick the .sav from the old game.' },
    { label: 'Change the game', act: () => change(name), off: !r.source, help: 'Change what people say, trainers, scripts or anything else, and build it again right here.' },
    { label: 'Save the source', act: () => saveSource(name), off: !r.source, help: 'The game as files you can open and change, with names and notes. A zip of about 60 MB, for a computer.' },
    { label: 'Put it on GitHub', act: () => onGitHub(name), off: !r.source, help: 'Change the game’s source on your phone, and GitHub builds the new game for you.' },
    { label: 'What came across', act: () => { $('details').hidden = !$('details').hidden; }, help: 'What was moved, and what the new engine has no place for.' },
    { label: 'Save the report', act: async () => tell(await keep(`${name} report.txt`, new TextEncoder().encode(r.log || ''))), off: !r.log, help: 'Everything it did, as a text file. Send it along if something’s wrong with the game.' },
    { label: 'Upgrade another', act: () => { state.game = null; Route.town(null); home(0); }, line: true, help: inApp ? 'It’s in Downloads.' : 'This one stays here, under Last game, until the next is done.' },
  ]);
  tell(all + asks(name, left.length));
}
function ruled(name, r, took, said) {
  const file = `${name} with rules.gba`, lead = l => l[0].toUpperCase() + l.slice(1);
  details([['Greyed out in this game', r.rules.off.length ? r.rules.off.map(lead) : ['Nothing.']]]);
  menu($('finishmenu'), [
    { label: said ? 'Save it again' : 'Save the game', act: async () => tell(await keep(file, r.rom)), help: `Saves ${file}. Your old save works with it, just give it the same name.` },
    devRow(name, () => done(name, r, took, said)),
    { label: 'What’s greyed out', act: () => { $('details').hidden = !$('details').hidden; }, help: 'Rules that don’t work in this game.' },
    { label: 'Save the report', act: async () => tell(await keep(`${name} report.txt`, new TextEncoder().encode(r.log || ''))), help: 'What it did, as a text file. Send it along if something’s wrong with the game.' },
    { label: 'Upgrade another', act: () => { state.game = null; Route.town(null); home(0); }, line: true, help: 'Back to the start.' },
  ]);
  tell(`It’s done! A new game asks for the rules, and SELECT on the options screen opens them later.${said ? ' ' + said : ''}${asks(name)}`);
}
function trouble(name, text, log, mine) {
  show('finish'); Route.mood('idle');
  $('finishname').textContent = name; $('details').hidden = true;
  const memory = /memory|allocation/i.test(text);
  details([['What happened', [text]]]);
  menu($('finishmenu'), [
    mine ? { label: 'Back to your changes', act: () => change(name), help: 'They’re all still there.' } : { label: 'Back', act: () => home(5), help: memory ? 'Close other apps and start it again. The finished pieces are kept.' : 'Back to the menu. Your files are still picked.' },
    devRow(name, () => trouble(name, text, log, mine)),
    { label: 'What happened', act: () => { $('details').hidden = !$('details').hidden; }, help: 'The message it stopped with.' },
    { label: 'Save the report', act: async () => tell(await keep(`${name} report.txt`, new TextEncoder().encode(log))), help: 'A text file to send along when you ask for help.' },
  ]);
  tell(memory ? 'It ran out of memory. Close other apps and start it again. It keeps what was finished.' : 'It couldn’t finish this one. Send it to the dev so they can take a look.');
}

// ---- changing the last game: its source is here, and so is everything that was built from it (source.js, and rebuild in host.js) ----------------------
const KINDS = [['texts', 'What people say', 'A few words somebody says, or a place'], ['trainers', 'Trainers', 'A name, a class or a Pokémon'], ['scripts', 'Scripts', 'A place'], ['files', 'Any file', 'Part of its name, like species_info']];
const edit = { w: null, n: 0, waits: new Map(), kind: 0, words: '', edits: {}, name: '' };
function ask(cmd, more = {}) {
  return new Promise((ok, no) => { const n = ++edit.n; edit.waits.set(n, [ok, no]); edit.w.postMessage({ n, cmd, ...more }); });
}
function closeEditor() { if (edit.w) edit.w.terminate(); edit.w = null; edit.waits.clear(); }
const keepEdits = edits => { edit.edits = edits; return store.set('edits', { name: edit.name, files: edits }); };
async function editsOf(name) { const e = await store.get('edits'); return e && e.name === name ? e.files : {}; }
async function change(name) {
  if (!edit.w || edit.name !== name) {
    closeEditor();
    tell('Opening the source.');
    edit.name = name; edit.words = '';
    edit.w = new Worker('source.js');
    edit.w.onmessage = ({ data }) => { const [ok, no] = edit.waits.get(data.n) || []; edit.waits.delete(data.n); if (ok) data.error ? no(new Error(data.error)) : ok(data.got); };
    edit.w.onerror = () => { for (const [, no] of edit.waits.values()) no(new Error('stopped')); };
    try { edit.edits = await editsOf(name); edit.size = await ask('open', { engineZip: await store.get('engine'), edits: edit.edits }); } catch (e) {
      closeEditor();
      return tell(/no source here/.test(e.message) ? 'The source of this one isn’t here any more. Upgrade it again to change it.' : 'That didn’t work. Close other apps and try again.');
    }
  }
  show('change'); Route.mood('idle'); $('changename').textContent = name;
  lookFor(); await search();
  tell(`Pick what to change. There are ${edit.size.texts.toLocaleString('en-AU')} things people say and ${edit.size.trainers} trainers in here.`);
}
function lookFor() {
  const [, label, hint] = KINDS[edit.kind], n = Object.keys(edit.edits).length;
  menu($('changemenu'), [
    { label: 'Look in', value: label, pick: s => { edit.kind = (edit.kind + s + KINDS.length) % KINDS.length; lookFor(); search(); tell(KINDS[edit.kind][2] + ' finds it.'); }, help: `${hint} finds it.` },
    { label: 'Find', text: edit.words, hint: 'Type here', set: () => {}, live: v => { edit.words = v; clearTimeout(lookFor.soon); lookFor.soon = setTimeout(search, 250); }, help: `${hint} finds it.` },
    { label: 'Build the game', value: n ? `${n} ${n === 1 ? 'file' : 'files'} changed` : 'Nothing changed', act: () => rebuild(edit.name), off: !n, help: 'Makes a new ROM with your changes. Only what’s different gets built, so it’s much quicker than the upgrade was.' },
  ]);
  menu($('changeend'), [
    { label: 'Undo everything', act: undoAll, off: !n, help: 'Back to how the game was when it was upgraded.' },
    { label: 'Save the source', act: () => saveSource(edit.name), help: 'The whole project with your changes, as a zip of about 60 MB. Keep one: the source here goes when you upgrade another game.' },
    { label: 'Put it on GitHub', act: () => { closeEditor(); onGitHub(edit.name); }, help: 'Keeps the source in a private repo of yours, and GitHub can build it too.' },
    { label: 'Build a source zip', act: buildZip, help: 'For a source you changed somewhere else, like on a computer. Pick the zip and this builds the whole game from it.' },
    { label: 'Back', act: () => { closeEditor(); home(); }, line: true, help: 'Your changes are kept.' },
  ], -1);
}
async function undoAll() {
  if (!undoAll.sure) { undoAll.sure = true; setTimeout(() => { undoAll.sure = false; }, 6000); return tell('Tap Undo everything again to throw all your changes away.'); }
  undoAll.sure = false; await keepEdits({}); closeEditor(); await change(edit.name); tell('All your changes are gone.');
}
async function search(quiet = false) {
  const kind = KINDS[edit.kind][0], words = edit.words.trim(), mine = search.last = {};
  const got = words || kind === 'trainers' || kind === 'scripts' ? await ask('find', { kind, q: words }).catch(() => null) : { total: 0, rows: [] };
  if (!got || mine !== search.last) return;
  menu($('found'), got.rows.map(r => ({ label: r.label, value: r.value || undefined, todo: false, act: () => openFile(kind, r.id), help: r.value ? `${r.value}. Tap to change it.` : 'Tap to change it.' })), -1);
  if (quiet === true) return;
  if (words && !got.total) tell(`Nothing with “${words}” in it.`);
  else if (words) tell(got.total > got.rows.length ? `${got.total.toLocaleString('en-AU')} found. These are the first ${got.rows.length}.` : `${got.total} found.`);
}
const HOW = {
  texts: 'Each line here is a line on the screen, and an empty line starts a new box. {PLAYER} is the player’s name.',
  trainers: 'Pokémon are written like SPECIES_PIKACHU @ ITEM_ORAN_BERRY, with a level and up to four moves. Leave an empty line between them.',
  scripts: 'The place’s scripts. A mistake in here shows when you build, with the line it’s on.',
  files: 'The file as it is. A mistake in here shows when you build, with the line it’s on.',
};
const SHOWN = 250;                                                 // lines at a time: a phone can't type in a box with a whole big file in it
async function openFile(kind, id, at) {
  const it = await ask('show', { kind, id }).catch(() => null), box = $('typed');
  if (!it) return tell('That one can’t be opened.');
  show('edit'); box.classList.toggle('code', kind !== 'texts');
  const long = kind === 'files' || kind === 'scripts';
  let lines = it.text.split('\n'), from = 0, to = lines.length;
  const typed = () => { if (!long) return box.value; lines.splice(from, to - from, ...box.value.split('\n')); to = from + box.value.split('\n').length; return lines.join('\n'); };
  const part = n => {                                              // the part line n is in
    typed();
    from = Math.max(0, Math.min(n - 20, lines.length - SHOWN)); to = Math.min(lines.length, from + SHOWN);
    if (lines.length <= SHOWN * 1.5) { from = 0; to = lines.length; }
    box.value = lines.slice(from, to).join('\n'); box.scrollTop = 0; head();
  };
  const mark = (n, a = 0, b = lines[n].length) => {               // line n, letters a to b
    if (n < from || n >= to) part(n);
    const start = lines.slice(from, n).join('\n').length + (n > from ? 1 : 0);
    box.focus({ preventScroll: true }); box.setSelectionRange(start + a, start + b);
    box.scrollTop = Math.max(0, box.scrollHeight * (n - from - 3) / (to - from)); box.scrollLeft = 0;
  };
  let words = '', last = -1;
  const next = () => {
    typed();
    const w = words.trim().toLowerCase();
    if (!w) return tell('Type what to look for first.');
    for (let k = 1; k <= lines.length; k++) { const n = (last + k) % lines.length, x = lines[n].toLowerCase().indexOf(w); if (x >= 0) { last = n; mark(n, x, x + w.length); return tell(`Line ${n + 1}.`); } }
    tell(`There’s no “${words.trim()}” in this file.`);
  };
  function head() {
    $('editname').textContent = it.title;
    menu($('editfind'), !long ? [] : [
      { label: 'Find', text: words, hint: 'In this file', set: () => {}, live: v => { words = v; last = -1; }, enter: next, help: 'Type a few letters, then tap Next.' },
      { label: 'Next', act: next, help: 'The next line with that in it.' },
      ...(to - from < lines.length ? [{ label: 'Lines', value: `${from + 1} to ${to} of ${lines.length}`, pick: s => { part(s > 0 ? to >= lines.length ? 0 : to + 20 : from ? from - SHOWN + 20 : lines.length - 1); tell(`Lines ${from + 1} to ${to}.`); }, help: 'It’s a long file, so you get it in parts. What you type in one part is kept when you go to another.' }] : []),
    ], -1);
  }
  if (long && lines.length > SHOWN * 1.5) to = SHOWN;
  box.value = long ? lines.slice(from, to).join('\n') : it.text; head();
  box.scrollTop = 0; scrollTo(0, 0);
  const back = () => { show('change'); lookFor(); search(true); }, same = () => typed() === it.text;
  const rows = sure => [
    { label: 'Save', act: async () => {
      if (same()) return back();
      const r = await ask('put', { kind, id, text: typed() }).catch(() => ({ wrong: 'That couldn’t be put back. Is its name still there?' }));
      if (r.wrong) return tell(r.wrong);
      await keepEdits(r.edits); back(); tell(`${r.told ? r.told + ' ' : ''}Saved. Tap Build the game when you’re done changing things.`);
    }, help: 'Keeps this change. The game stays as it is until you build it.' },
    { label: 'Undo my change', off: !it.changed, act: async () => { const r = await ask('undo', { kind, id }).catch(() => null); if (!r) return tell('That didn’t work. Undo everything still does.'); await keepEdits(r.edits); await openFile(kind, id); tell('It’s back to how it was.'); }, help: 'Back to how it was when the game was upgraded.' },
    { label: 'Back', act: () => { if (same() || sure) return back(); menu($('editmenu'), rows(true), 2); tell('You changed something. Tap Back again to leave without saving it.'); }, line: true, help: 'Without saving.' },
  ];
  menu($('editmenu'), rows(false), -1);
  if (at) mark(Math.min(at, lines.length) - 1);
  tell(at ? `This is line ${at}.` : it.codes ? 'This one has codes in it: \\n is a new line, \\l one more, \\p a new box.' : HOW[kind]);
}
async function buildZip() {
  const f = await askFile('.zip,application/zip');
  if (!f) return;
  closeEditor(); rebuild(f.name.replace(/( source| github)?( ?\(\d+\))?\.zip$/i, ''), await f.arrayBuffer());
}
async function rebuild(name, zip = null) {
  const edits = zip ? {} : edit.edits, began = Date.now(), lines = [];
  closeEditor(); await new Promise(r => setTimeout(r, 50));
  show('work'); $('workname').textContent = name; $('log').hidden = true; $('log').textContent = ''; $('stage').textContent = STAGES.tools[0];
  const words = zip ? 'Building the whole game from your source. That takes a while the first time.' : 'Building your game with the changes in it. Keep this open.';
  const progress = p => { const n = Math.floor(p * 100); $('bar').firstElementChild.style.width = `${p * 100}%`; $('bar').setAttribute('aria-valuenow', n); Route.go(p * .97); if (inApp && n !== progress.last) { progress.last = n; fetch(`net/progress?part=${n}&key=${appKey}`).catch(() => {}); } };
  const finish = () => { clearInterval(timer); timer = 0; away(false); if (host) host.terminate(); host = null; }, back = () => zip ? home() : change(name);
  progress(0); Route.mood('walk');
  menu($('workmenu'), [
    { label: 'Show what it’s doing', act: () => { $('log').hidden = !$('log').hidden; }, help: words },
    { label: 'Stop', act: () => { finish(); back(); }, help: 'Stops it. Your changes are kept.' },
  ]);
  tell(words);
  const clock = () => { const s = Math.floor((Date.now() - began) / 1000); $('clock').textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
  timer = setInterval(clock, 1000); clock(); away(true);
  const cores = navigator.hardwareConcurrency || 2, memory = navigator.deviceMemory || 4, workers = Math.max(1, Math.min(memory <= 2 ? 1 : memory <= 4 ? 2 : 4, cores - 1 || 1));
  const w = helper(), wrong = (text, log) => { finish(); noteDown({ name }, { kind: 'failed', stage: zip ? 'Building a source zip' : 'Building a changed game', error: text, log: log || lines.join('\n') }); broke(name, text, `${log || lines.join('\n')}\n${text}`, !zip); };
  w.onerror = e => wrong(e.message);
  w.onmessage = ({ data }) => {
    if (data.what === 'stage') $('stage').textContent = STAGES[data.stage][0];
    if (data.what === 'step') progress(.05 + .95 * data.done / data.total);
    if (data.what === 'line') { lines.push(data.line); $('log').textContent += data.line + '\n'; }
    if (data.what === 'wrong') wrong(data.text, data.log);
    if (data.what !== 'done') return;
    const secs = Math.round((Date.now() - began) / 1000), file = `${name} changed.gba`;
    finish(); show('finish'); Route.mood('done'); $('finishname').textContent = name; $('details').hidden = true;
    const rows = said => [
      { label: said ? 'Save it again' : 'Save the game', act: async () => tell(await keep(file, data.rom)), help: `Saves ${file}. Saves of the upgraded game work with it.` },
      { label: zip ? 'Back' : 'Change more', act: back, help: zip ? 'Back to the menu.' : 'Back to the source. Your changes are still there.' },
      { label: 'Back to the menu', act: () => home(), line: true, help: 'Your changes are kept.' },
    ].filter((r, i) => !zip || i < 2);
    const said = `It’s done! It took ${secs < 90 ? `${secs} seconds` : `${Math.round(secs / 60)} minutes`} and uses ${mb(data.size)} of 32 MB.`;
    menu($('finishmenu'), rows('')); tell(said);
    if (inApp) keep(file, data.rom).then(s => { menu($('finishmenu'), rows(s)); tell(`${said} ${s}`); });
  };
  w.postMessage({ cmd: 'rebuild', engineZip: zip ? null : await store.get('engine'), edits, zip, workers });
}
// a mistake in the source: the compiler says where
function broke(name, text, log, mine) {
  const all = [...text.matchAll(/^(?:\w+ \S*: )?([\w./-]+\.\w+):(\d+)(?::\d+)?:\s*(?:fatal )?(?:error|Error|ERROR):?\s*(.*)$/gm)].map(m => ({ file: m[1].replace(/^\.?\/?(game|work\/game)\//, ''), line: +m[2], said: m[3] }));
  if (/no source in this zip/.test(text)) { home(); return tell('There’s no game source in that zip. It has to be one from Save the source, or a repo made from it.'); }
  if (!all.length) return trouble(name, text, log, mine);
  show('finish'); Route.mood('idle'); $('finishname').textContent = name; $('details').hidden = true;
  details([['What the compiler said', all.slice(0, 8).map(e => `${e.file}, line ${e.line}: ${e.said}`)]]);
  $('details').hidden = false;
  const one = all.find(e => edit.edits[e.file] !== undefined) || all[0];
  menu($('finishmenu'), [
    { label: 'Show me', off: !mine, act: async () => { await change(name); await openFile('files', [one.file], one.line); }, help: 'Opens the file at that line.' },
    { label: 'Back to your changes', off: !mine, act: () => change(name), help: 'They’re all still there.' },
    { label: 'Save the report', act: async () => tell(await keep(`${name} report.txt`, new TextEncoder().encode(log))), help: 'A text file to send along when you ask for help.' },
    devRow(name, () => broke(name, text, log, mine)),
    { label: 'Back to the menu', act: () => home(), line: true, help: 'Your changes are kept.' },
  ]);
  tell(`It didn’t build. Something’s wrong in ${one.file.split('/').slice(-2).join('/')}, line ${one.line}.`);
}

// ---- telling the dev (report.js): what was tried, what came across and what didn't, and what the player has to say. Nothing goes anywhere before Send ----
async function facts(g, base) {
  const b = new Uint8Array(g.bytes), text = (a, n) => String.fromCharCode(...b.subarray(a, a + n)).replace(/\0.*$/, '');
  return { name: g.name, title: text(0xA0, 12), code: text(0xAC, 4), rev: b[0xBC], bytes: b.length, sha1: hex(await crypto.subtle.digest('SHA-1', g.bytes)), base, made: g.made };
}
function device() {
  const u = navigator.userAgent, browser = (/(Firefox|Edg|Chrome|Version)\/(\d+)/.exec(u) || []).slice(1).join(' ').replace('Version', 'Safari').replace('Edg ', 'Edge '), system = (/Android \d+|Windows|iPhone|iPad|Mac OS|Linux/.exec(u) || [''])[0];
  return [inApp ? 'Android app' : 'web page', system, browser, `${navigator.hardwareConcurrency || '?'} cores`, navigator.deviceMemory ? `${navigator.deviceMemory} GB or more` : ''].filter(Boolean).join(', ');
}
function noteDown(game, more) {                                 // kept until the next upgrade: most problems turn up while playing
  const { choices, switches } = state, log = more.log || '';
  state.report = { v: 1, app: APP, device: device(), game, options: [...Object.entries(choices), ...Object.entries(switches)].map(([k, v]) => `${k}=${v}`), ...more, error: more.error && more.error.slice(-1500), log: log.slice(more.kind === 'failed' ? -12000 : -4000) };
  store.set('report', state.report);
}
const reportOf = name => state.report && state.report.game.name === name ? state.report : null;
function devRow(name, back) {
  const r = reportOf(name);
  return { label: 'Send to dev', value: r && r.sent ? 'Sent' : undefined, off: !r, act: () => toDev(back), help: r && r.sent ? 'You sent this one. Tap to add something.' : 'Sends the dev how this one went, so what’s missing can get fixed. You see it first.' };
}
const asks = (name, n = 0) => { const r = reportOf(name); return r && !r.sent ? ` ${n ? `${n} ${n === 1 ? 'thing' : 'things'} didn’t come across. ` : ''}Want to send the dev how it went?` : ''; };
async function toDev(back) {
  const fromHome = back === 'home', leave = fromHome ? () => home() : back, box = $('said');
  let game = state.report && !(fromHome && toDev.other) ? state.report : null, to = null, busy = false, stuck = false;
  const report = () => {
    const say = box.value.trim(), { sent, ...rest } = game || { v: 1, app: APP, device: device() };
    return { ...rest, ...(say ? { say } : {}), ...(!game || sent || fromHome ? { kind: 'note' } : {}) };
  };
  const draw = at => menu($('reportmenu'), [
    ...(fromHome && state.report ? [{ label: 'About', value: game ? game.game.name : 'Something else', pick: () => { toDev.other = !!game; game = game ? null : state.report; draw(0); look(); tell(game ? 'The notes on that upgrade go along.' : 'Only what you write goes along, and which device you have.'); }, help: 'The last game you upgraded here, or something else.' }] : []),
    { label: to || to === null ? 'Send' : 'Send on GitHub', act: () => to === '' ? byHand() : send(), help: to || to === null ? 'Sends it. It shows up on the project’s GitHub page, where anyone can read it.' : 'Opens GitHub with it all filled in. You need an account there.' },
    ...(stuck ? [{ label: 'Send on GitHub', act: byHand, help: 'Opens GitHub with it all filled in. You need an account there.' }] : []),
    { label: 'See what gets sent', act: () => { $('sends').hidden = !$('sends').hidden; look(); if (!$('sends').hidden) $('sends').scrollIntoView({ block: 'start' }); }, help: 'Everything that goes along. Never the ROM or a save.' },
    { label: 'Back', act: () => { store.set('said', box.value); leave(); }, line: true, help: 'Doesn’t send anything.' },
  ], at);
  const look = () => { const i = Report.issueOf(report()); $('sends').textContent = `${i.title}\n\n${i.body.replace(/<\/?(details|summary)>/g, '').replace(/&lt;/g, '<').replace(/&amp;/g, '&').replace(/\\([\\`*_[\]|~\-+>#=.)])/g, '$1').replace(/\*\*/g, '').replace(/^`{4}\n?/gm, '').replace(/\u200b/g, '').replace(/\n{3,}/g, '\n\n')}`; };
  const ready = () => { if (game && !fromHome && !game.sent || box.value.trim()) return true; tell('Write what went wrong first.'); box.focus(); return false; };
  const sent = async words => { if (game) { game.sent = true; await store.set('report', game); } box.value = ''; store.set('said', ''); leave(); tell(words); };
  async function byHand() {
    if (!ready()) return;
    const r = report(), { url, whole } = Report.link(r);
    if (!whole && navigator.clipboard) navigator.clipboard.writeText(Report.issueOf(r).body).catch(() => {});
    if (inApp) location.href = url; else window.open(url, '_blank', 'noopener');
    await sent('Now tap Create on GitHub, and that’s it. Thanks!');
  }
  async function send() {
    if (busy || !ready()) return;
    if (to === null) { busy = true; tell('Sending it.'); to = await Report.relay(); busy = false; }
    if (!to) { draw(-1); return tell('Tap Send on GitHub. It opens with everything filled in, and you need an account there.'); }
    busy = true; tell('Sending it.');
    try { const r = await Report.send(to, report()); await sent(`Sent, it’s report ${r.number}. Thanks!`); } catch (e) { busy = false; stuck = true; draw(-1); tell(e.message); }
  }
  show('report'); Route.mood('idle'); scrollTo(0, 0);
  $('reportname').textContent = fromHome ? 'Report a problem' : 'Send to dev';
  $('sends').hidden = true; box.value = await store.get('said') || ''; box.oninput = () => { if (!$('sends').hidden) look(); };
  draw(-1);
  tell('This goes on the project’s public GitHub page. The ROM doesn’t. Leave your GitHub name if you want to hear back.');
  Report.relay().then(a => { if (to === null) { to = a; if (!busy && !$('report').hidden) draw(-1); } });
}

// a private repo on GitHub that holds the source and builds the game: upc/data/github. Everything there is done by the person, this only opens the right pages
async function onGitHub(name, at = 0) {
  const kept = { who: '', repo: {}, ...await store.get('github') }, repo = kept.repo[name] || name.replace(/[^A-Za-z0-9._-]+/g, '-').replace(/^[-.]+|[-.]+$/g, '').toLowerCase() || 'my-game';
  const save = async more => { Object.assign(kept, more); await store.set('github', kept); onGitHub(name, 2); };
  const clean = s => s.replace(/^.*github\.com\//, '').replace(/^@/, '').replace(/[^A-Za-z0-9._-]+/g, '-');
  const go = (url, said) => { if (inApp) location.href = url; else window.open(url, '_blank', 'noopener'); tell(said); };
  const builder = await (await fetch('build.yml')).text();                    // before the tap: a page may only open another one right away
  const there = `https://github.com/${kept.who}/${repo}`, off = !kept.who;
  show('home'); Route.mood('idle');
  const rows = [
    { label: 'Your GitHub name', hint: 'Type it here', text: kept.who, set: v => save({ who: clean(v) }), help: 'The name you sign in to GitHub with. It only goes into the links below.' },
    { label: 'Name of the repo', text: repo, set: v => save({ repo: { ...kept.repo, [name]: clean(v) || undefined } }), help: 'What the repo for this game is called.' },
    { label: '1. Make the repo', off, act: () => go(`https://github.com/new?name=${encodeURIComponent(repo)}&visibility=private`, 'Leave it on Private and don’t add a README. Tap Create repository, then come back.'), help: 'Opens GitHub with the name filled in. It has to be private, because the source has the game’s own maps, text and art in it.' },
    { label: '2. Add the builder', off, act: () => go(`${there}/new/main?filename=.github%2Fworkflows%2Fbuild.yml&value=${encodeURIComponent(builder)}`, 'It’s all filled in. Tap Commit changes, then come back.'), help: 'A short file that tells GitHub how to build the game.' },
    { label: '3. Save the package', act: () => saveSource(name, true), help: 'What makes this game different from the engine, about 10 MB. GitHub gets the rest itself.' },
    { label: '4. Upload it', off, act: () => go(`${there}/upload/main`, 'Tap choose your files, pick the one that ends in github.zip, wait for it to load, then tap Commit changes.'), help: 'Opens the page where you put the package in.' },
    { label: '5. Get the game', off, act: () => go(`${there}/releases`, 'It’s here once the build is done. Under Actions you can see how far it is.'), help: 'The first build takes a while. After that there’s a new one whenever you change something.' },
    { label: 'Back', act: () => home(4), line: true, help: 'Back to the menu.' },
  ];
  menu($('menu'), rows, at);
  tell(rows[at].help);
}
async function saveSource(name, github = false) {
  if (saveSource.on) return tell('Still putting it together.');
  saveSource.on = true;
  tell('Naming things and writing the notes. This takes a minute or two.');
  const w = new Worker('host.js', { type: 'module' }), over = said => { saveSource.on = false; w.terminate(); tell(said); };      // its own, so that a save can be converted meanwhile
  w.onerror = () => over('That didn’t work. Close other apps and try again.');
  w.onmessage = async ({ data }) => {
    if (data.what === 'wrong') over(/no source here/.test(data.text) ? 'The source of this one isn’t here any more. Upgrade it again to get it.' : 'That didn’t work. Close other apps and try again.');
    if (data.what === 'source') over(github ? `${await keep(`${name} github.zip`, data.zip)} Now upload it.` : `${await keep(`${name} source.zip`, data.zip)} Unpack it on a computer and start with SOURCE_GUIDE.md.`);
  };
  w.postMessage({ cmd: 'source', name, github, edits: await editsOf(name), engineZip: await store.get('engine') });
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
  SECTIONS = await (await fetch('options.json')).json(); STYLES = await (await fetch('styles.json')).json();
  const listed = new Map(SECTIONS.flatMap(s => s.options.map(o => [o.key, o])));
  for (const [k, v] of Object.entries(await store.get('choices') || {})) { const o = listed.get(k); if (o && (!o.choices || o.choices.some(c => c.value === v))) state.choices[k] = v; }      // a newer version may have dropped some
  state.switches = await store.get('switches') || {};
  state.saves = await store.get('saves') || {};
  for (const k of Object.keys(NAME)) if (await store.get('original ' + k)) state.originals[k] = true;
  state.engine = !!await store.get('engine'); for (const n of ['sources', 'sources emerald', 'sources ruby']) state.sources[n] = !!await store.get(n);
  state.last = await store.get('last') || null; state.report = await store.get('report') || null;
  state.source = await store.get('source') || null;
  if (state.last && !state.source) state.last.source = false;
  const cut = await store.get('going');
  if (cut) {
    state.going = cut; state.game = { name: cut.name, bytes: cut.bytes, title: cut.title }; state.need = cut.need; state.choices = cut.choices; state.switches = cut.switches;
    Route.town(Scene.read(cut.bytes));
    if (again && cut.tries < 3) { start(cut.tries + 1); return; }
    if (again) fetch(`net/working?on=0&key=${appKey}`).catch(() => {});
  }
  home();
  checkAtStart();
  if (!inApp && 'serviceWorker' in navigator && location.protocol === 'https:') navigator.serviceWorker.register('sw.js');
})();
