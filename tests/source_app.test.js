// node tests/source_app.test.js: the in-app editor's rules for text and trainers (app/web/source.js)
const S = require('../app/web/source.js'), same = require('assert').deepStrictEqual;
const letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz .,!?’“”‘…é";
const m = S.metrics([...letters].map((c, i) => `'${c}' = ${(i + 1).toString(16).padStart(2, '0')}`).join('\n') + "\n'$' = FF\nPLAYER = FD 01\nPAUSE = FC 08\n", `const u8 gFontNormalLatinGlyphWidths[] = {\n${Array(256).fill(6).join(', ')}\n};`);
const file = 'A_Script::\n\tmsgbox A_Text, MSGBOX_NPC\n\tend\n\nA_Text::\n\t.string "Hello\\n"\n\t.string "there\\lyou.\\p"\n\t.string "Bye.$"\n\nB_Text::\n\t.string "Codes\\phere\\nfirst\\lone\\n$"\n';
const [a, b] = S.textsOf('f', file);
same([a.label, a.raw, b.label], ['A_Text', 'Hello\\nthere\\lyou.\\pBye.$', 'B_Text']);
same(S.plain(a.raw), 'Hello\nthere\nyou.\n\nBye.');
same([S.simple(a.raw), S.simple('a\\lb$'), S.simple('a\\pb\\p\\pc$')], [true, false, true]);
same(S.typed(S.plain(a.raw), a.raw, m).raw, a.raw);                                                    // nothing typed, nothing changed
same(S.typed(`It's "me", {PLAYER}...`, a.raw, m).raw, 'It’s “me”, {PLAYER}…$');
same(S.typed('x'.repeat(30) + ' ' + 'y'.repeat(10), a.raw, m).raw, `${'x'.repeat(30)}\\n${'y'.repeat(10)}$`);   // 216 pixels, 6 each
same(S.typed('My name is JO.', 'My name is OAK.\\p$', m).raw, 'My name is JO.\\p$');
same(S.typed('漢', a.raw, m).wrong.includes('漢'), true);
same(S.typed('{NOPE}', a.raw, m).wrong.includes('{NOPE}'), true);
same(S.typed('Codes\\phere', 'a\\lb$', m).raw, 'Codes\\phere$');
const next = S.putText(file, 'A_Text', 'New\\nwords$');
same(next, file.replace(/\t\.string "Hello[^]*?Bye\.\$"\n/, '\t.string "New\\n"\n\t.string "words$"\n'));
const party = '=== TRAINER_NONE ===\nName:\n\n=== TRAINER_A ===\nName: ANN\nClass: Lass Frlg\n\nSPECIES_ODDISH\nLevel: 5\n\nAbby (SPECIES_ABRA) @ ITEM_ORAN_BERRY\nLevel: 6\n\n=== TRAINER_B ===\nName: BOB\n\nSPECIES_MEW\n';
const t = S.trainersOf('f', party);
same([t.length, t[0].kind, t[0].name, t[0].team], [2, 'Lass', 'ANN', ['ODDISH', 'ABRA']]);
same(S.putTrainer(party, 'TRAINER_A', 'Name: ANNA\n\nSPECIES_MEW\n').includes('=== TRAINER_A ===\nName: ANNA\n\nSPECIES_MEW\n\n=== TRAINER_B ==='), true);
const { mistakes } = require('../app/web/tools.js');
same(mistakes('asm/macros/event.inc:3: Warning: hm\nasm/macros/event.inc:5: Error: no such thing\nasm/macros/event.inc:9: Info: macro invoked from here\ndata/a.inc:7: Info: macro invoked from here\nasm/macros/event.inc:3: Warning: hm\n'), 'data/a.inc:7: error: no such thing\n');
same(mistakes("src/a.c:4:2: error: what's vodi\nsrc/a.c:9:1: warning: hm\n"), "src/a.c:4:2: error: what's vodi\n");
same(mistakes('x'.repeat(2000)).length, 1500);
console.log('ok');
