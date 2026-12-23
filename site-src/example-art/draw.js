// Maintainers only: draws the pictures of the invented example family into docs/media/.
// Usage: node site-src/example-art/draw.js      (needs Playwright)
// Everything here is an illustration. The example family is fictional and no photograph of a real person is used.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const OUT = path.join(__dirname, '..', '..', 'docs', 'media');
const INK = '#1d1a17';

// ---- cut-paper silhouettes ----
function smooth(p, closed) {                       // a soft curve through every point
  const n = p.length, at = (i) => closed ? p[(i + n) % n] : p[Math.max(0, Math.min(n - 1, i))];
  let s = `M${p[0]}`;
  for (let i = 0; i < (closed ? n : n - 1); i++) {
    const [a, b, c, d] = [at(i - 1), at(i), at(i + 1), at(i + 2)], k = 6;
    s += `C${b[0] + (c[0] - a[0]) / k} ${b[1] + (c[1] - a[1]) / k} ${c[0] - (d[0] - b[0]) / k} ${c[1] - (d[1] - b[1]) / k} ${c}`;
  }
  return s + (closed ? 'Z' : '');
}
function face(o) {                                 // profile looking left
  const n = o.nose || 0, c = o.chin || 0, f = o.female;
  return smooth([[205, 96], [166, 112], [146, 146], [141, 176], [144, 192], [138, 204], [124 - n, 232], [118 - n, 243], [126, 251], [139, 253], [137, 261], [129, 269], [131, 277], [136, 281], [130, 289], [133, 299], [141, 304], [138, 316], [139 - c, 330], [152 - c / 2, 343], [178, 346], [202, 342], [212, 356], [214, 384], [208, 408],
    [f ? 176 : 160, 432], [f ? 128 : 100, 456], [f ? 98 : 66, 500], [f ? 90 : 56, 560], [380, 560], [f ? 356 : 372, 500], [f ? 336 : 350, 452], [f ? 306 : 316, 424], [f ? 288 : 296, 398], [f ? 284 : 294, 366], [296, 320], [308, 270], [314, 214], [304, 156], [272, 112], [238, 96]], true);
}
const HAIR = {
  crop: '<path d="M150 150C150 92 214 70 262 82C318 96 336 160 324 226C320 262 308 296 296 318C290 300 286 280 270 262C250 240 262 214 244 190C226 168 176 172 150 150Z"/>',
  part: '<path d="M138 158C128 112 172 72 236 74C304 74 340 128 326 214C322 262 308 300 296 326L280 250L262 176C226 160 176 170 138 158Z"/>',
  bun: '<path d="M150 158C140 104 196 74 246 80C304 86 330 130 322 200C318 250 306 300 286 330L262 200Z"/><ellipse cx="336" cy="214" rx="42" ry="46"/><path d="M296 180L340 172L344 250L300 260Z"/>',
  topknot: '<path d="M146 162C138 104 196 74 250 82C308 92 330 140 318 210C314 260 304 300 288 330L262 200Z"/><ellipse cx="270" cy="72" rx="48" ry="34"/>',
  bob: '<path d="M144 172C128 108 184 68 246 74C322 80 350 150 340 230C336 288 330 322 306 338C278 350 250 336 246 312C262 268 238 236 222 206C200 186 164 190 144 172Z"/>',
  waves: '<path d="M142 168C124 112 180 66 244 72C318 74 352 130 344 196C364 224 356 262 350 286C358 320 344 356 318 372C288 384 262 368 262 340C264 290 240 250 224 206C200 186 164 188 142 168Z"/>',
};
const EXTRA = {
  beard: '<path d="M139 262C128 268 126 276 132 284C122 300 126 330 140 356C158 388 200 372 214 340L228 262C200 292 168 268 139 262Z"/>',
  moustache: '<path d="M140 252C124 252 108 262 104 274C120 276 138 270 150 262Z"/>',
  flat: '<path d="M120 152C112 146 116 138 130 136C140 92 214 62 284 78C330 90 340 130 324 152C262 146 180 148 120 152Z"/>',
  cloche: '<path d="M132 186C126 96 196 56 256 62C330 70 346 146 330 214C280 204 200 196 132 186Z"/><path d="M118 192C160 184 270 196 336 220L334 236C262 216 180 204 120 204Z"/>',
  brim: '<path d="M92 156C150 142 300 140 358 160C362 168 356 172 346 172C290 160 160 160 104 170C92 170 86 160 92 156Z"/><path d="M150 152C150 96 172 72 236 74C304 74 316 104 316 154Z"/>',
  collar: '<path d="M166 420L206 384L292 384L322 420L240 470Z" fill="#cdbf9f"/>',
  tie: '<path d="M172 424L212 396L222 440L196 520L170 520Z" fill="#cdbf9f"/>',
  lace: '<path d="M150 440C180 410 280 396 322 430" fill="none" stroke="#cdbf9f" stroke-width="7" stroke-dasharray="2 9" stroke-linecap="round"/>',
  pearls: '<path d="M196 404C226 424 270 420 296 396" fill="none" stroke="#cdbf9f" stroke-width="9" stroke-dasharray="0 12" stroke-linecap="round"/>',
};
const PEOPLE = {
  harold: { nose: 3, chin: 5, hair: 'part', extra: ['tie'] },
  ruth: { female: 1, hair: 'waves', extra: ['pearls'] },
  pearl: { female: 1, nose: 3, hair: 'bob', extra: ['lace'] },
  miguel: { nose: 5, chin: 2, hair: 'crop', extra: ['tie', 'moustache'] },
  clara: { female: 1, nose: -3, hair: 'waves', extra: ['lace'] },
  thomas: { nose: 6, chin: 4, hair: 'crop', extra: ['tie', 'moustache', 'brim'] },
  ada: { female: 1, nose: 2, hair: 'bun', extra: ['lace'] },
  walter: { nose: 1, chin: 7, hair: 'crop', extra: ['tie', 'flat'] },
  nora: { female: 1, nose: -4, hair: 'topknot', extra: ['lace'] },
  lillian: { female: 1, nose: 1, hair: 'bob', extra: ['cloche', 'pearls'] },
  edwin: { nose: 7, chin: 0, hair: 'crop', extra: ['tie', 'beard', 'moustache'] },
};
const bust = (o) => `<g fill="${INK}"><path d="${face(o)}"/>${HAIR[o.hair]}${o.extra.map((e) => EXTRA[e]).join('')}</g>`;
const card = `position:relative;width:640px;height:800px;background:radial-gradient(circle at 50% 42%,#efe4cb,#dccba6 72%,#c5b088);overflow:hidden;`;
const oval = `<svg viewBox="0 0 640 800" style="position:absolute;inset:0"><defs><radialGradient id="p" cx="45%" cy="38%"><stop offset="0" stop-color="#fbf4e2"/><stop offset="1" stop-color="#e6d8b8"/></radialGradient><clipPath id="o"><ellipse cx="320" cy="385" rx="232" ry="292"/></clipPath></defs><ellipse cx="320" cy="385" rx="252" ry="312" fill="none" stroke="#8b7443" stroke-width="2"/><ellipse cx="320" cy="385" rx="240" ry="300" fill="none" stroke="#8b7443" stroke-width="7"/><ellipse cx="320" cy="385" rx="232" ry="292" fill="url(#p)"/><g clip-path="url(#o)"><g transform="translate(34 72) scale(1.22)">BUST</g></g></svg>`;
const portrait = (k) => `<div style="${card}">${oval.replace('BUST', bust(PEOPLE[k]))}${GRAIN}</div>`;
const GRAIN = `<svg style="position:absolute;inset:0;width:100%;height:100%;mix-blend-mode:multiply;opacity:.35"><filter id="n"><feTurbulence type="fractalNoise" baseFrequency=".8" numOctaves="3"/><feColorMatrix values="0 0 0 0 .45 0 0 0 0 .36 0 0 0 0 .2 0 0 0 .55 -.12"/></filter><rect width="100%" height="100%" filter="url(#n)"/></svg>`;

// ---- scenes, in the manner of a tinted postcard ----
const scene = (w, h, body) => `<div style="position:relative;width:${w}px;height:${h}px;background:#efe6d0;padding:26px"><svg viewBox="0 0 ${w - 52} ${h - 52}" width="${w - 52}" height="${h - 52}" style="display:block">${body}</svg>${GRAIN}</div>`;
const sky = (w, h) => `<defs><linearGradient id="s" x2="0" y2="1"><stop offset="0" stop-color="#8f9a8c"/><stop offset=".7" stop-color="#e6d3a5"/><stop offset="1" stop-color="#efdfb8"/></linearGradient></defs><rect width="${w}" height="${h}" fill="url(#s)"/>`;
function ship() {
  const W = 1148, H = 748; let win = '', wave = '';
  for (let i = 0; i < 30; i++) win += `<circle cx="${250 + i * 22}" cy="${478 + (i % 2)}" r="4.4" fill="#e6d3a5"/>`;
  for (let r = 0; r < 7; r++) { let d = `M-40 ${575 + r * 27}`; for (let x = -40; x < W + 40; x += 64) d += `q16 ${-9 - r * 2} 32 0t32 0`; wave += `<path d="${d}V${H}H-40Z" fill="${['#54695f', '#4c6158', '#445950', '#3c5048', '#344740', '#2c3e38', '#243530'][r]}"/>`; }
  const fun = (x) => `<path d="M${x} 250l58 0 6 138h-58z" fill="#3a3129"/><path d="M${x} 250l58 0 1 26h-58z" fill="#a3743c"/>`;
  return scene(1200, 800, sky(W, H) + `<circle cx="900" cy="300" r="62" fill="#f6ecd0"/><g fill="#6e7468" opacity=".55"><path d="M330 236C250 200 180 214 90 170C30 150 -20 160 -40 150V110C60 108 140 140 210 160C270 176 320 190 368 238Z"/><path d="M480 236C400 180 330 196 260 150C200 120 140 130 100 116C200 90 270 110 340 150C410 180 470 190 520 238Z"/></g>
  ${fun(320)}${fun(455)}${fun(590)}<g stroke="#3a3129" stroke-width="5"><path d="M215 442V150M890 442V170"/></g><path d="M215 156L890 176M215 156L110 440M890 176L1010 440" stroke="#3a3129" stroke-width="1.6" fill="none"/>
  <path d="M190 388H860V446H170Z" fill="#efe6d0"/><path d="M250 366H760V390H250Z" fill="#d9caa4"/><g fill="#3a3129">${Array.from({ length: 26 }, (_, i) => `<rect x="${212 + i * 24}" y="406" width="12" height="17"/>`).join('')}</g>
  <path d="M96 440H1040L984 610H176Z" fill="#26211c"/><path d="M96 440H1040L1035 455H102Z" fill="#a3743c"/>${win}${wave}
  <g fill="#1d1a17"><path d="M0 690H380V748H0Z"/><g stroke="#1d1a17" stroke-width="5">${Array.from({ length: 10 }, (_, i) => `<path d="M${14 + i * 40} 640V700"/>`).join('')}<path d="M0 644H380"/></g><g transform="translate(150 470) scale(.45)"><path d="${face({ female: 1, nose: -4 })}" transform="translate(0 0)"/>${HAIR.topknot}</g><path d="M176 690L198 640H306L330 690Z"/></g>`);
}
function street() {
  const W = 1148, H = 748, b = (x, w, y, c, r, sign) => { let s = `<path d="M${x} ${y}H${x + w}V560H${x}Z" fill="${c}"/><path d="M${x - 6} ${y - 14}H${x + w + 6}V${y + 4}H${x - 6}Z" fill="#4b4034"/>`; for (let j = 0; j < r; j++) for (let i = 0; i < Math.floor(w / 46); i++) s += `<rect x="${x + 14 + i * 46}" y="${y + 26 + j * 66}" width="22" height="40" fill="#2e2a24"/><path d="M${x + 11 + i * 46} ${y + 24 + j * 66}h28" stroke="#efe6d0" stroke-width="4"/>`; return s + `<path d="M${x} 484H${x + w}L${x + w + 8} 512H${x - 8}Z" fill="#7d3f2c"/><rect x="${x + 10}" y="514" width="${w - 20}" height="46" fill="#37312a"/>` + (sign ? `<text x="${x + w / 2}" y="477" font-family="Georgia" font-size="19" letter-spacing="3" text-anchor="middle" fill="#efe6d0">${sign}</text>` : ''); };
  return scene(1200, 800, sky(W, H) + `<path d="M0 420C220 330 420 380 620 350C840 320 980 370 1148 330V560H0Z" fill="#9aa184"/>` + b(20, 200, 250, '#a4674a', 3, 'HARDWARE') + b(226, 170, 300, '#b89a68', 2, 'GAZETTE') + b(402, 214, 230, '#8d5a41', 3, 'DRUGS') + b(820, 150, 296, '#a98a5a', 2, 'BAKERY') + b(976, 172, 246, '#96583f', 3, 'BANK') +
  `<g><path d="M656 300H782V560H656Z" fill="#e6dabb"/><path d="M646 304L719 236L792 304Z" fill="#4b4034"/><path d="M700 236V150L719 84L738 150V236Z" fill="#efe6d0"/><path d="M690 152L719 74L748 152Z" fill="#4b4034"/><circle cx="719" cy="196" r="15" fill="#2e2a24"/><path d="M698 560V452A21 24 0 0 1 740 452V560Z" fill="#2e2a24"/></g>
  <path d="M0 560H1148V748H0Z" fill="#c8b182"/><path d="M0 560H1148V578H0Z" fill="#9c8a66"/><path d="M0 660H1148M0 682H1148" stroke="#6b5d45" stroke-width="4"/>
  ${[90, 520, 1010].map((x) => `<g stroke="#2e2a24" stroke-width="6"><path d="M${x} 566V376"/></g><path d="M${x - 14} 352h28l-6 28h-16z" fill="#2e2a24"/><circle cx="${x}" cy="348" r="7" fill="#2e2a24"/>`).join('')}
  <g transform="translate(560 572)" fill="#1f1c18"><path d="M0 62C0 42 18 40 46 38L70 8H156L182 40C214 42 224 48 224 70H0Z"/><path d="M76 38L90 16H112V38ZM120 16H148L164 38H120Z" fill="#c8b182"/><circle cx="48" cy="72" r="24"/><circle cx="178" cy="72" r="24"/><circle cx="48" cy="72" r="10" fill="#c8b182"/><circle cx="178" cy="72" r="10" fill="#c8b182"/></g>
  <g fill="#1f1c18"><path d="M300 600c0-14 24-14 24 0l8 60h-10l2 40h-22l2-40h-12z"/><circle cx="312" cy="580" r="11"/><path d="M294 574h36v4h-36zM302 562h20v14h-20z"/><path d="M350 604c0-12 20-12 20 0l16 72h-52z"/><circle cx="360" cy="584" r="10"/><path d="M346 580q14-20 28 0z"/></g>`);
}
function wedding() {
  return scene(1200, 900, sky(1148, 848) + `<path d="M0 600H1148V848H0Z" fill="#8b8f6c"/><path d="M280 180H868V700H280Z" fill="#d9c9a4"/><path d="M240 196L574 20L908 196Z" fill="#5a4c3c"/><path d="M400 700V360A174 190 0 0 1 748 360V700Z" fill="#40372d"/><path d="M424 700V366A150 166 0 0 1 724 366V700Z" fill="#6d5638"/><path d="M574 206V700" stroke="#40372d" stroke-width="7"/><g fill="none" stroke="#40372d" stroke-width="5"><path d="M450 700V390M548 700V250M600 700V250M698 700V390M424 470H724M424 590H724"/></g>
  <path d="M340 700H808V730H310ZM280 730H868V766H240Z" fill="#b7a47c"/><path d="M180 766H968V848H140Z" fill="#a4926d"/>
  ${[170, 1000].map((x) => `<path d="M${x - 8} 690h22v110h-22z" fill="#4c4030"/><ellipse cx="${x}" cy="560" rx="112" ry="176" fill="#58694b"/><ellipse cx="${x - 24}" cy="500" rx="70" ry="90" fill="#6a7b58"/>`).join('')}
  <g fill="${INK}"><g transform="translate(395 330) scale(.98)"><g transform="translate(400 0) scale(-1 1)"><path d="${face({ nose: 3, chin: 5 })}"/>${HAIR.part}${EXTRA.tie}</g></g><g transform="translate(560 356) scale(.94)"><path d="${face({ female: 1 })}"/>${HAIR.waves}</g></g>
  <path d="M680 446C790 400 900 470 930 640C950 760 952 820 960 860H846C846 720 800 560 680 446Z" fill="#fbf5e6" opacity=".88"/><path d="M684 440C720 404 800 402 846 450" fill="none" stroke="#fbf5e6" stroke-width="16" stroke-dasharray="0 22" stroke-linecap="round"/><g fill="#f3ead4">${[[610, 830], [645, 812], [586, 806], [622, 790], [655, 842], [580, 838]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="24"/>`).join('')}</g>`);
}

// ---- facsimiles of the invented records ----
const paper = (w, h, css, body) => `<div style="position:relative;width:${w}px;height:${h}px;box-sizing:border-box;background:radial-gradient(circle at 40% 30%,#f7efdb,#e9dcbb 75%,#d3c094);color:#2b2620;font-family:Georgia,serif;${css}">${body}${GRAIN}</div>`;
const HAND = "font-family:'Fraunces';font-style:italic;color:#26365a";
const table = (head, rows, hl) => `<table style="width:100%;border-collapse:collapse;font-size:17px">${'<tr>' + head.map((x) => `<th style="border:1px solid #6b5d45;padding:7px 6px;font-size:13px;font-weight:400">${x}</th>`).join('') + '</tr>'}${rows.map((r, i) => `<tr style="${i === hl ? 'background:#d8b55c40' : ''}">${r.map((x) => `<td style="border:1px solid #9c8a66;padding:9px 8px;${HAND};font-size:19px">${x}</td>`).join('')}</tr>`).join('')}</table>`;
const stamp = `<div style="position:absolute;right:26px;bottom:18px;font:12px sans-serif;color:#7c4335;border:1.5px solid #7c4335;padding:3px 9px;letter-spacing:1px">INVENTED EXAMPLE</div>`;
const DOCS = {
  'birth-register-1921': [1200, 560, paper(1200, 560, 'padding:44px', `<div style="text-align:center;font-size:30px;letter-spacing:5px">REGISTER OF BIRTHS</div><div style="display:flex;justify-content:space-between;margin:12px 0 20px;font-size:16px"><span>County of Fairhaven</span><span>Volume 7</span><span>Page 112</span></div>` +
    table(['No.', 'Date of birth', 'Name of child', 'Sex', 'Place', 'Father', 'Mother, maiden name'], [['342', 'April 6', 'Doris May Albright', 'F', 'Fairhaven', 'Carl Albright', 'Edna Voss'], ['343', 'April 8', 'Raymond Tull', 'M', 'Milbrook', 'Amos Tull', 'Bertha Crane'], ['344', 'April 9', 'Harold Edwin Marlowe', 'M', 'Fairhaven', 'Thomas Marlowe', 'Ada Finch'], ['345', 'April 11', 'Irene Sable', 'F', 'Fairhaven', 'John Sable', 'Mary Orr'], ['346', 'April 12', 'Eugene Pratt', 'M', 'Fairhaven', 'Lewis Pratt', 'Ida Lamb'], ['347', 'April 15', 'Helen Rusk', 'F', 'Milbrook', 'Peter Rusk', 'Anna Dove']], 2) + stamp)],
  'passenger-list-1914': [1200, 560, paper(1200, 560, 'padding:44px', `<div style="text-align:center;font-size:25px;letter-spacing:3px">LIST OR MANIFEST OF PASSENGERS</div><div style="display:flex;justify-content:space-between;margin:12px 0 20px;font-size:16px"><span>S.S. Carinthia (invented voyage)</span><span>Arriving at New York, May 3, 1914</span><span>List 14</span></div>` +
    table(['Line', 'Name in full', 'Age', 'Sex', 'Occupation', 'Last residence', 'Going to join'], [['20', 'Michael Hanlon', '24', 'M', 'Labourer', 'County Mayo', 'Brother, Boston'], ['21', 'Honora Tighe', '31', 'F', 'Wife', 'County Galway', 'Husband, Chicago'], ['22', 'Nora Byrne', '18', 'F', 'Domestic servant', 'County Clare', 'Aunt, Fairhaven, Ohio'], ['23', 'Patrick Shea', '20', 'M', 'Farm hand', 'County Kerry', 'Uncle, New York'], ['24', 'Bridget Roe', '22', 'F', 'Seamstress', 'County Clare', 'Sister, Albany'], ['25', 'James Coyne', '27', 'M', 'Carpenter', 'County Sligo', 'Cousin, Buffalo']], 2) + stamp)],
  'marriage-register-1946': [1000, 1200, paper(1000, 1200, 'padding:70px', `<div style="border:3px double #6b5d45;padding:52px;height:1060px;box-sizing:border-box;text-align:center"><div style="font-size:20px;letter-spacing:4px">COUNTY OF FAIRHAVEN</div><div style="font-size:46px;margin:22px 0 6px">Marriage Register</div><div style="font-size:17px">Volume 22 &nbsp;·&nbsp; Page 87</div><div style="text-align:left;margin-top:52px;font-size:20px;line-height:2.55">${[['Groom', 'Harold Edwin Marlowe, machinist'], ['Son of', 'Thomas Marlowe and Ada Finch'], ['Bride', 'Ruth Ellison, teacher'], ['Born', 'August 30, 1924, Fairhaven'], ['Daughter of', 'Walter Ellison and Nora Byrne'], ['Married on', 'May 18, 1946'], ['At', 'Fairhaven, Ohio'], ['Witnesses', 'Pearl Marlowe, Joseph Dunn']].map(([a, b]) => `<div style="display:flex;border-bottom:1px solid #9c8a66"><span style="width:170px">${a}</span><span style="${HAND};font-size:26px">${b}</span></div>`).join('')}</div></div>` + stamp)],
};

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1200, height: 1200 } });
  const font = fs.readFileSync(path.join(__dirname, '..', 'fraunces-italic.woff2')).toString('base64');
  const jobs = Object.keys(PEOPLE).map((k) => ['portrait-' + k, portrait(k)]).concat([['ship-1914', ship()], ['main-street', street()], ['wedding-1946', wedding()]], Object.entries(DOCS).map(([k, v]) => [k, v[2]]));
  for (const [name, html] of jobs) {
    await p.setContent(`<style>@font-face{font-family:Fraunces;font-style:italic;src:url(data:font/woff2;base64,${font})}*{box-sizing:border-box}body{margin:0;display:inline-block}</style>${html}`);
    await p.evaluate(() => document.fonts.ready);
    await p.locator('body > div').first().screenshot({ path: path.join(OUT, name + '.jpg'), type: 'jpeg', quality: 74 });
  }
  await b.close();
  console.log('drew', jobs.length, 'pictures');
})();
