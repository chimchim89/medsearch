const $ = (s) => document.querySelector(s),
  $$ = (s) => [...document.querySelectorAll(s)];
const esc = (s) =>
  String(s).replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
let MODE = 'dense',
  DIM = 768,
  FIELD = 'cap',
  POINTS = [],
  META = null,
  TAB = 'search',
  searched = false,
  seq = 0;
const BYID = new Map();
async function api(url, opt) {
  const r = await fetch(url, opt);
  if (!r.ok) throw new Error(r.status);
  return r.json();
}
const fail = (e) =>
  `<span class="err">${e instanceof TypeError ? 'MedSearch has stopped. Start it again, then try again.' : 'That didn’t work. Try again, or use a JPG or PNG image.'}</span>`;

// ---------- tabs ----------
function tab(v) {
  TAB = v;
  $$('nav button').forEach((x) => x.classList.toggle('on', x.dataset.v === v));
  $$('.view').forEach((x) => x.classList.toggle('on', x.id === 'v-' + v));
  document.body.classList.toggle('home', v === 'search' && !searched);
  scrollTo(0, 0);
  if (v === 'score') loadScore();
  if (v === 'search') {
    resize();
    animate();
  }
  if (v === 'compare' && !$('#cq').value && $('#q').value) {
    $('#cq').value = $('#q').value;
    compare();
  }
}
$$('nav button').forEach((b) => (b.onclick = () => tab(b.dataset.v)));
$('#brand').onclick = () => {
  seq++;
  searched = false;
  query = null;
  links = [];
  reset();
  $('#q').value = '';
  $('#stats').innerHTML = '';
  mark();
  tab('search');
  $('#q').focus();
};
const seg = (id, set) =>
  $$(id + ' button').forEach(
    (b) =>
      (b.onclick = () => {
        set(b.dataset);
        $$(id + ' button').forEach((x) => x.classList.toggle('on', x === b));
        settings();
        if ($('#q').value) run();
      }),
  );
function settings() {
  const on = [
    MODE !== 'dense' && { bm25: 'BM25', hybrid: 'Hybrid' }[MODE],
    FIELD === 'img' && 'images by pixels',
    DIM !== 768 && `${DIM} numbers`,
  ].filter(Boolean);
  $('#advNow').textContent = on.length ? ': ' + on.join(', ') : '';
}
seg('#mode', (d) => (MODE = d.m));
seg('#field', (d) => (FIELD = d.f));
seg('#dim', (d) => (DIM = +d.d));
const EXAMPLES = [
  'fluid around the lungs',
  'blood clot in the lung',
  'bleeding in the brain',
  'fluid around the heart',
  'broken hip',
  'jaw x-ray showing teeth',
];
function chips(box, list, input, go) {
  list.forEach((e) => {
    const c = document.createElement('button');
    c.className = 'chip';
    c.textContent = e;
    c.onclick = () => {
      $(input).value = e;
      go();
    };
    $(box).appendChild(c);
  });
}
chips('#chips', EXAMPLES, '#q', run);
chips('#cchips', EXAMPLES.slice(0, 4), '#cq', compare);
function mark() {
  for (const [b, i] of [
    ['#chips', '#q'],
    ['#cchips', '#cq'],
  ])
    $$(b + ' .chip').forEach((c) => c.classList.toggle('on', c.textContent === $(i).value.trim()));
}

// ---------- privacy badge: server sockets + browser requests to any other origin ----------
const browserExternal = () =>
  performance
    .getEntriesByType('resource')
    .filter((r) => /^https?:/.test(r.name) && !r.name.startsWith(location.origin)).length;
async function privacy() {
  try {
    const p = await api('/api/privacy'),
      ext = p.external_connections + browserExternal();
    $('#badge').className = 'badge ' + (ext ? 'bad' : p.laptop_online ? '' : 'off');
    $('#badgeText').textContent = ext
      ? `${ext} external connection(s)`
      : p.laptop_online
        ? 'Private, 0 internet connections'
        : 'Laptop is offline, search still works';
  } catch {
    $('#badge').className = 'badge bad';
    $('#badgeText').textContent = 'MedSearch has stopped';
  }
}
privacy();
setInterval(privacy, 2000);

// ---------- search ----------
$('#go').onclick = run;
$('#q').onkeydown = (e) => {
  if (e.key === 'Enter') run();
};
async function guard(wait, job) {
  // only the newest request may draw
  const n = ++seq;
  $('#stats').innerHTML = `<span class="spin"></span> ${wait}`;
  mark();
  try {
    const done = await job();
    if (n === seq) await done(n);
  } catch (e) {
    console.error(e);
    if (n === seq) $('#stats').innerHTML = fail(e);
  }
}
function run() {
  const q = $('#q').value.trim();
  if (!q) return $('#q').focus();
  guard('Reading your query on this laptop', async () => {
    const r = await api(`/api/search?q=${encodeURIComponent(q)}&mode=${MODE}&dim=${DIM}&field=${FIELD}`);
    return (n) =>
      show(
        { ...r, via: FIELD, asked: { q, dim: DIM, field: FIELD } },
        n,
        '',
        r.mode === 'bm25'
          ? `Matched keywords across ${r.n_docs.toLocaleString()} documents in <b>${r.ms_search} ms</b>`
          : `Understood in <b>${r.ms_embed} ms</b>, searched ${r.n_docs.toLocaleString()} documents in <b>${r.ms_search} ms</b>`,
      );
  });
}
const card = (src, t, d) => `<div class="qimg"><img src="${src}" alt=""><div><b>${t}</b>${d}</div></div>`;
function upload(f) {
  if (!f || !f.type.startsWith('image/')) return;
  if (TAB !== 'search') tab('search');
  guard('Reading your image on this laptop, a few seconds', async () => {
    const fd = new FormData();
    fd.append('file', f);
    const r = await api('/api/search_image', { method: 'POST', body: fd });
    return (n) => {
      $('#q').value = '';
      mark();
      return show(
        r,
        n,
        card(URL.createObjectURL(f), 'Your image', 'It never left this laptop.'),
        `Image read in <b>${(r.ms_embed / 1000).toFixed(1)} s</b>, compared with ${r.n_docs.toLocaleString()} documents`,
      );
    };
  });
}
$('#file').onchange = (e) => {
  upload(e.target.files[0]);
  e.target.value = '';
};
addEventListener('paste', (e) => upload([...e.clipboardData.files][0]));
let dragN = 0;
const dz = (on) => $('#drop').classList.toggle('on', on);
addEventListener('dragenter', (e) => {
  if (e.dataTransfer.types.includes('Files')) {
    dragN++;
    dz(true);
  }
});
addEventListener('dragleave', () => {
  if (dragN && !--dragN) dz(false);
});
addEventListener('dragover', (e) => e.preventDefault());
addEventListener('drop', (e) => {
  e.preventDefault();
  dragN = 0;
  dz(false);
  upload(e.dataTransfer.files[0]);
});
function byImage(i) {
  guard('Finding similar scans', async () => {
    const r = await api(`/api/image/${i}`);
    return (n) => {
      $('#q').value = '';
      mark();
      scrollTo({ top: 0, behavior: calm ? 'auto' : 'smooth' });
      return show(
        r,
        n,
        card(r.query_image.thumb, 'More like this scan', esc(r.query_image.caption)),
        'Ranked by comparing the images themselves',
      );
    };
  });
}
const ratio = (src) =>
  new Promise((ok) => {
    const im = new Image();
    im.onload = () => ok(Math.min(2.2, Math.max(0.6, im.naturalWidth / im.naturalHeight)));
    im.onerror = () => ok(1);
    im.src = src;
  });
async function show(r, n, head, stats) {
  const ar = await Promise.all(r.images.map((h) => ratio(h.thumb)));
  if (n !== seq) return;
  const first = !searched;
  searched = true;
  if (TAB === 'search') document.body.classList.remove('home');
  $('#stats').innerHTML = stats;
  $('#qimg').innerHTML = head;
  const weak = r.good === false;
  $('#results').hidden = weak;
  $('#weak').innerHTML = weak
    ? `<div class="weak"><h2>No good match</h2><p>Nothing in this collection is close to “${esc(r.asked.q)}”. It covers radiology scans and NIH health articles.</p><button>Show the nearest results anyway</button></div>`
    : '';
  if (weak)
    $('#weak button').onclick = () => {
      $('#results').hidden = false;
      $('#weak button').remove();
    };
  // justified rows: films share a height and keep their shape, so nothing is cropped away
  let i = 0,
    html = '';
  const plan = innerWidth < 760 ? [2, 2, 2, 2] : [2, 3, 3];
  for (const c of plan) {
    const row = r.images.slice(i, i + c);
    if (!row.length) break;
    html +=
      `<div class="row">` +
      row
        .map(
          (h, k) =>
            `<div class="cell" style="flex:${ar[i + k]} 1 0"><button class="film" style="animation-delay:${(i + k) * 45}ms" data-id="${h.id}" title="${esc(h.caption)}"><span class="p" style="aspect-ratio:${ar[i + k]}"><span class="n">${i + k + 1}</span><img src="${h.thumb}" alt=""></span><span class="c">${esc(h.caption)}</span></button>${r.asked ? whyBtn('img', h.id) : ''}</div>`,
        )
        .join('') +
      '</div><div class="whybox" hidden></div>';
    i += c;
  }
  $('#imgs').innerHTML = html || '<p class="note">No scans matched.</p>';
  $$('#imgs .film').forEach((b) => {
    b.onclick = () => byImage(+b.dataset.id);
    b.onmouseenter = b.onfocus = () => {
      hover = matchPoint(+b.dataset.id);
      paint();
    };
    b.onmouseleave = b.onblur = () => {
      hover = null;
      paint();
    };
  });
  $('#psgs').innerHTML =
    r.passages
      .slice(0, 5)
      .map((p, k) => psg(p, k, '', r.asked ? whyBtn('psg', p.id) + '<div class="whybox" hidden></div>' : ''))
      .join('') || '<p class="note">No passages matched.</p>';
  $$('#v-search .why').forEach((b) => (b.onclick = () => explain(b, r.asked)));
  if (first) {
    resize();
    offX = $('#mapwrap').getBoundingClientRect().left;
    leave = 1;
  }
  land(r);
}
const whyBtn = (t, id) =>
  `<button class="why" data-t="${t}" data-id="${id}" aria-expanded="false">Why this result?</button>`;
const lit = (text, words) => {
  const w = new Set(words);
  return esc(text).replace(/&[#\w]+;|[A-Za-z0-9]+/g, (x) =>
    w.has(x.toLowerCase()) ? `<mark>${x}</mark>` : x,
  );
}; // highlight shared words
async function explain(b, asked) {
  const box = b.dataset.t === 'psg' ? b.nextElementSibling : b.closest('.row').nextElementSibling,
    open = b.getAttribute('aria-expanded') === 'true';
  (b.dataset.t === 'psg' ? [b] : [...b.closest('.row').querySelectorAll('.why')]).forEach((x) =>
    x.setAttribute('aria-expanded', 'false'),
  );
  box.hidden = true;
  const n = (box.dataset.n = +(box.dataset.n || 0) + 1);
  if (open) return;
  b.setAttribute('aria-expanded', 'true');
  box.hidden = false;
  box.innerHTML = '<span class="spin"></span> Looking for the evidence';
  const psg = b.dataset.t === 'psg',
    url = `/api/why/${b.dataset.t}/${b.dataset.id}?q=${encodeURIComponent(asked.q)}&dim=${asked.dim}&field=${asked.field}`;
  for (const fast of psg ? [1, 0] : [0]) {
    // articles: ranks first, the closest sentence when it is ready
    let w;
    try {
      w = await api(url + (fast ? '&fast=1' : ''));
    } catch (e) {
      if (+box.dataset.n === n) box.innerHTML = fail(e);
      return;
    }
    if (+box.dataset.n !== n) return;
    const of = w.n.toLocaleString(),
      what = psg ? 'articles' : 'scans';
    box.innerHTML =
      (psg
        ? `<b>Closest sentence</b><blockquote>${fast ? '<span class="spin"></span> Reading the article' : lit(w.sentence, w.shared)}</blockquote>`
        : `<b>${asked.field === 'img' ? 'Matched on the picture. Its caption:' : 'Matched on this caption'}</b><blockquote>${lit(META.images[b.dataset.id], w.shared)}</blockquote>`) +
      `<dl><dt>By meaning</dt><dd>${w.rank.toLocaleString()} of ${of} ${what}</dd><dt>By keywords</dt><dd>${w.keyword_rank ? `${w.keyword_rank.toLocaleString()} of ${of} ${what}` : 'Not found: no words in common'}</dd><dt>Shared words</dt><dd>${w.shared.length ? esc(w.shared.join(', ')) : 'None'}</dd></dl>` +
      (psg && !fast
        ? `<small>The whole article was ranked. This sentence was compared with your question separately.${w.read < w.total ? ` Checked the first ${w.read} of ${w.total} sentences.` : ''}</small>`
        : '');
  }
}
const psg = (p, k, extra = '', after = '') =>
  `<div class="psg" style="animation-delay:${k * 50}ms"><span class="k">${k + 1}</span><div><h3>${esc(p.title)}</h3>${extra}<p>${esc(p.text)}</p>${after}</div></div>`;

// ---------- compare ----------
$('#cgo').onclick = compare;
$('#cq').onkeydown = (e) => {
  if (e.key === 'Enter') compare();
};
let cseq = 0;
async function compare() {
  const q = $('#cq').value.trim();
  if (!q) return;
  const n = ++cseq;
  mark();
  $('#cmp').innerHTML = '<div class="empty"><span class="spin"></span> Running both</div>';
  let r;
  try {
    r = await api(`/api/compare?q=${encodeURIComponent(q)}`);
  } catch (e) {
    if (n === cseq) $('#cmp').innerHTML = `<p>${fail(e)}</p>`;
    return;
  }
  if (n !== cseq) return;
  const off = r.good
    ? ''
    : '<p class="note"><b>No good match.</b> Nothing in this collection is close to this question, so these are only the nearest results.</p>';
  const kw = new Set(r.bm25.passages.map((p) => p.id)),
    both = r.dense.passages.filter((p) => kw.has(p.id)).length;
  const col = (cls, name, sub, d) =>
    `<div class="col ${cls}"><h2>${name}</h2><div class="s">${sub}</div><div class="mini">${d.images.map((h) => `<img src="${h.thumb}" alt="" title="${esc(h.caption)}">`).join('')}</div>${d.passages.map((p, k) => psg(p, k, cls && !kw.has(p.id) ? '<span class="only">Not in BM25’s top 5</span>' : '')).join('') || '<p class="note">No keyword matches.</p>'}</div>`;
  $('#cmp').innerHTML =
    `<div class="verdict">${both ? `They agree on ${both} of 5 passages.` : 'They agree on none of the top 5 passages.'}</div>${off}<div class="cmp">` +
    col('', 'BM25', 'Matches your exact words', r.bm25) +
    col('dark', 'Dense', 'Matches your meaning', r.dense) +
    '</div>';
}

// ---------- scoreboard ----------
let scored = false;
async function loadScore() {
  if (scored) return;
  let R, F;
  try {
    [R, F] = await Promise.all([api('/api/results'), api('/api/fields')]);
  } catch (e) {
    $('#v-score').innerHTML = `<div class="empty">${fail(e)}</div>`;
    return;
  }
  scored = true;
  const avg = (a) => a.reduce((x, y) => x + y, 0) / a.length,
    pc = (x) => (x * 100).toFixed(1) + '%';
  const T = R.text,
    X = R.cross_modal,
    E = R.efficiency,
    ex = R.examples,
    best = T['Dense 768d'],
    gen = T['General EmbeddingGemma 768d'];
  const bar = (n, w, v, hi) =>
    `<div class="b ${hi ? 'hi' : ''}"><div>${esc(n)}</div><div class="t"><div class="f" data-w="${w}"></div></div><div class="v">${v}</div></div>`;
  const NAME = {
    'Dense 768d': 'Biomedical model, 768 (this app)',
    'Dense 512d': 'Biomedical model, 512',
    'Dense 256d': 'Biomedical model, 256',
    'Hybrid (BM25 + dense, RRF)': 'BM25 + biomedical (RRF)',
    'General EmbeddingGemma 768d': 'General EmbeddingGemma, 768',
    BM25: 'BM25 keywords',
  };
  const FN = {
    image: 'Pixels only',
    caption: 'Caption vectors (this app)',
    'image+caption': 'Pixels + captions',
    bm25: 'BM25 on captions',
    'caption (Document)': 'Captions, Document prompt',
  };
  const rows = Object.entries(T).sort((a, b) => b[1]['R@1'] - a[1]['R@1']);
  $('#v-score').innerHTML =
    `<div class="stage"><div class="page"><h1>Right answer first, ${(best['R@1'] * 100).toFixed(0)}% of the time</h1>
    <p class="lead">Keyword search manages ${(T.BM25['R@1'] * 100).toFixed(0)}%. Measured on ${R.meta.n_eval_queries} questions with one correct answer each among ${R.meta.n_passages.toLocaleString()} NIH passages (Recall@1).</p>
    <div class="bars">${rows.map(([n, m]) => bar(NAME[n] || n, m['R@1'] * 100, pc(m['R@1']), n === 'Dense 768d')).join('')}</div>
    ${gen ? '<p class="note">The biomedical and general models are statistically tied here (95% interval of the gap: −1.0 to +6.4 points for the general model). Only the biomedical model can also search the scans.</p>' : ''}
    <p class="note">Equal-weight fusion scores below dense alone because the weaker BM25 ranking pulls good results down. Weighted fusion was not tested.</p></div></div>
  <div class="page two light">
    <div><h2>Ranking quality across the top 10</h2><p class="d">nDCG@10, same questions. Higher means the right answer sits nearer the top.</p><div class="bars">${rows.map(([n, m]) => bar(NAME[n] || n, m['nDCG@10'] * 100, m['nDCG@10'].toFixed(3), n === 'Dense 768d')).join('')}</div></div>
    <div><h2>Finding the exact scan</h2><p class="d">Recall@10 among ${R.meta.n_images.toLocaleString()} image and caption pairs. Only the paired item counts, even when others also fit.</p><div class="bars">${Object.entries(
      X,
    )
      .flatMap(([d, v]) =>
        Object.entries(v).map(([k, m]) =>
          bar(
            `${k.replace('→', ' → ')}, ${d.replace('d', '')}`,
            m['R@10'] * 100,
            pc(m['R@10']),
            d === '768d',
          ),
        ),
      )
      .join('')}</div></div>
    <div><h2>Short queries for scans</h2><p class="d">Average relevant scans in the top 8, over ${F.queries.length} concepts. A small test: “relevant” means the caption mentions the concept, which favours caption-based methods.</p>${[
      ['lay', 'Everyday words'],
      ['clinical', 'Clinical words'],
    ]
      .map(
        ([w, t]) =>
          `<h3>${t}</h3><div class="bars">${Object.entries(F.scores[w])
            .map(([k, v]) => bar(FN[k] || k, (avg(v) / 8) * 100, avg(v).toFixed(1), k === 'caption'))
            .join('')}</div>`,
      )
      .join('')}</div>
    <div><h2>Smaller vectors, smaller index</h2><p class="d">Matryoshka truncation keeps the first numbers of each vector. Going from 768 to 256 costs ${((best['R@1'] - T['Dense 256d']['R@1']) * 100).toFixed(1)} points of Recall@1.</p><div class="bars">${Object.entries(
      E,
    )
      .filter(([k]) => k !== 'BM25')
      .map(([k, v]) =>
        bar(
          `${k.replace('d', '')} numbers, ${v.search_ms} ms`,
          (v.index_MB / E['768d'].index_MB) * 100,
          v.index_MB + ' MB',
          k === '768d',
        ),
      )
      .join('')}</div></div>
    <div class="wide"><h2>Where meaning beats keywords</h2><p class="d">In ${ex.counts.dense_only_top1_bm25_missed} of ${ex.counts.n_queries} questions, dense search put the answer first while BM25 left it out of the top 10. The reverse happened ${ex.counts.bm25_top1_dense_missed} times.</p>${ex.dense_wins
      .slice(0, 4)
      .map(
        (e) =>
          `<div class="ex"><b>${esc(e.query)}</b><span>BM25 rank: ${e.bm25_rank ?? 'not in the top 100'}. Dense rank: 1.</span></div>`,
      )
      .join('')}</div>
  </div>`;
  requestAnimationFrame(() =>
    requestAnimationFrame(() => $$('.f').forEach((f) => (f.style.width = f.dataset.w + '%'))),
  );
}

// ---------- vector space (canvas, no libraries) ----------
// "3D map": UMAP sketch of the 768-number space, one scale on all axes, drag to turn.
// "True distance": flat, star in the middle, every dot at its exact cosine distance from the query.
const cv = $('#map'),
  ctx = cv.getContext('2d'),
  base = document.createElement('canvas'),
  bx = base.getContext('2d');
const AREAS = {
  Brain: '#a08cff',
  'Head and neck': '#5f9dff',
  Teeth: '#f6ecd4',
  'Heart and vessels': '#ff5f74',
  Lungs: '#4fd0fa',
  'Digestive system': '#ffc24d',
  'Kidneys and bladder': '#c3e35c',
  'Pregnancy and reproductive': '#ff8fd0',
  'Bones and spine': '#ff9a5c',
  Cancer: '#d58cff',
  Infections: '#8fd694',
  'NIH reference pages': '#3fc9a4',
  'Between groups': '#59646e',
};
const palette = () => AREAS,
  groupOf = (p) => p.f,
  colour = (p) => AREAS[p.f],
  hidden = new Set(),
  CAM = 2.7;
let view,
  W = 0,
  H = 0,
  D = 1,
  hover = null,
  query = null,
  links = [],
  pulse = 0,
  anim = 0,
  stale = true;
let LAYOUT = 'map',
  mix = 0,
  dist = null,
  via = 'cap',
  POS = new Float32Array(0),
  SCR = new Float32Array(0),
  order = [];
function reset() {
  view = { s: 1, x: 0, y: 0, yaw: -0.5, pitch: -0.32 };
}
reset();
const matchPoint = (id) => BYID.get((via === 'cap' ? 'cap' : 'img') + id); // the vector that was really compared
const THUMBS = new Map();
function thumb(id) {
  let im = THUMBS.get(id);
  if (!im) {
    im = new Image();
    im.onload = () => {
      stale = true;
      paint();
    };
    im.src = `/thumbs/${id}.jpg`;
    THUMBS.set(id, im);
  }
  return im.complete && im.naturalWidth ? im : null;
}
function resize() {
  const r = $('#mapwrap').getBoundingClientRect();
  if (!r.width) return;
  W = r.width;
  H = r.height;
  D = Math.min(2, devicePixelRatio || 1);
  for (const c of [cv, base]) {
    c.width = W * D;
    c.height = H * D;
  }
  PAD = [$('.mt').offsetHeight || 96, ($('#legend').offsetHeight || 60) + 24];
  stale = true;
  if (!searched) layFloats();
  paint();
}
function sortByColour() {
  const k = Object.keys(palette());
  order = POINTS.map((_, i) => i).sort(
    (a, b) => k.indexOf(groupOf(POINTS[a])) - k.indexOf(groupOf(POINTS[b])),
  );
  SCR = new Float32Array(POINTS.length * 3);
}
let RMAX = 0.5,
  ANG = []; // outer ring; each dot's direction in the exact view
function slices() {
  // one slice per type, dots spread evenly inside it
  ANG = [];
  const groups = {};
  POINTS.forEach((p, i) => (groups[groupOf(p)] ||= []).push(i));
  let a = -Math.PI / 2;
  const w = Object.keys(palette())
      .filter((g) => groups[g])
      .map((g) => [g, Math.sqrt(groups[g].length)]),
    sum = w.reduce((t, x) => t + x[1], 0);
  for (const [g, v] of w) {
    const span = (v / sum) * Math.PI * 2;
    groups[g].forEach((i, k) => (ANG[i] = a + span * (0.04 + 0.92 * ((k * 0.61803398875) % 1))));
    a += span;
  }
}
function place() {
  // where every dot is now: map (mix 0), exact distances (mix 1), or in between
  if (POS.length !== POINTS.length * 3) POS = new Float32Array(POINTS.length * 3);
  POINTS.forEach((p, i) => {
    let x = p.x,
      y = p.y,
      z = p.z;
    if (mix && dist) {
      const r = Math.max(0, dist[i]) / RMAX;
      x += (Math.cos(ANG[i]) * r - x) * mix;
      y += (Math.sin(ANG[i]) * r - y) * mix;
      z *= 1 - mix;
    }
    POS[i * 3] = x;
    POS[i * 3 + 1] = y;
    POS[i * 3 + 2] = z;
  });
}
const BALL = {};
function ball(c) {
  // a small lit sphere per colour, drawn once and reused
  if (BALL[c]) return BALL[c];
  const b = document.createElement('canvas');
  b.width = b.height = 32;
  const g = b.getContext('2d'),
    n = parseInt(c.slice(1), 16),
    R = n >> 16,
    G = (n >> 8) & 255,
    B = n & 255,
    m = (k, w) => `rgb(${[R, G, B].map((v) => Math.round(v * k + w)).join()})`;
  const f = g.createRadialGradient(11, 10, 1, 16, 16, 16);
  f.addColorStop(0, m(0.55, 115));
  f.addColorStop(0.4, c);
  f.addColorStop(1, m(0.32, 0));
  g.fillStyle = f;
  g.beginPath();
  g.arc(16, 16, 15.5, 0, 7);
  g.fill();
  return (BALL[c] = b);
}
// Dots on the graphics chip: lit spheres that hide what is behind them. Falls back to drawn sprites without WebGL.
const glc = document.createElement('canvas'),
  gl = glc.getContext('webgl', { alpha: true, premultipliedAlpha: true, antialias: true });
let GL = null,
  TINT = null;
if (gl) {
  const sh = (t, src) => {
      const o = gl.createShader(t);
      gl.shaderSource(o, src);
      gl.compileShader(o);
      return o;
    },
    pr = gl.createProgram();
  gl.attachShader(
    pr,
    sh(
      gl.VERTEX_SHADER,
      `attribute vec3 p; attribute vec4 c; uniform vec2 wh; uniform float grow, flatv, d; uniform mediump float halo; varying mediump vec3 v; varying mediump float px;
    void main() { float n = clamp((p.z + 1.) / 2., 0., 1.); gl_Position = vec4(p.x / wh.x * 2. - 1., 1. - p.y / wh.y * 2., -p.z * .45, 1.);
      px = c.a * d * grow * mix(2.1 + 3.9 * n, 3.4, flatv) * mix(1., 3.6, halo); gl_PointSize = px; v = c.rgb * mix(.58 + .42 * n, 1., flatv); if (c.a == 0.) gl_Position = vec4(9.); }`,
    ),
  );
  gl.attachShader(
    pr,
    sh(
      gl.FRAGMENT_SHADER,
      `precision mediump float; uniform float halo; varying vec3 v; varying float px; void main() { vec2 q = gl_PointCoord * 2. - 1.; float r = length(q); if (r > 1.) discard;
    if (halo > .5) { float g = pow(1. - r, 2.) * .07; gl_FragColor = vec4(v * g, 0.); return; }
    float a = clamp((1. - r) * px * .5, 0., 1.); if (a < .12) discard; gl_FragColor = vec4(mix(v, vec3(1.), .16 * max(0., .55 - length(q - vec2(-.25, -.3)))) * (1. - .28 * r * r) * a, a); }`,
    ),
  );
  gl.linkProgram(pr);
  if (gl.getProgramParameter(pr, gl.LINK_STATUS)) {
    gl.useProgram(pr);
    GL = {
      p: gl.createBuffer(),
      c: gl.createBuffer(),
      ap: gl.getAttribLocation(pr, 'p'),
      ac: gl.getAttribLocation(pr, 'c'),
      u: (n) => gl.getUniformLocation(pr, n),
    };
    gl.enable(gl.BLEND);
    gl.enableVertexAttribArray(GL.ap);
    gl.enableVertexAttribArray(GL.ac);
  } else console.error('WebGL dots unavailable:', gl.getProgramInfoLog(pr));
  glc.addEventListener('webglcontextlost', () => {
    GL = null;
    stale = true;
    paint();
  });
}
// Colour and size per dot. After a search, the 4% closest to the query within each type shine and the rest step back.
function tint() {
  TINT = new Uint8Array(POINTS.length * 4);
  const glow = new Uint8Array(POINTS.length);
  if (dist)
    for (const t of ['img', 'cap', 'psg']) {
      const ix = POINTS.filter((p) => p.t === t)
        .map((p) => p.i)
        .sort((a, b) => dist[a] - dist[b]);
      for (const i of ix.slice(0, ix.length * 0.04)) glow[i] = 1;
    }
  POINTS.forEach((p, i) => {
    const g = groupOf(p),
      n = parseInt(palette()[g].slice(1), 16),
      dust = !p.n,
      k = (!dist || glow[i] ? 1 : 0.88) * (dust ? 0.7 : SHADE[p.k]);
    TINT.set(
      [
        (n >> 16) * k,
        ((n >> 8) & 255) * k,
        (n & 255) * k,
        hidden.has(g) ? 0 : dust ? (glow[i] ? 120 : 62) : glow[i] ? 255 : 195,
      ],
      i * 4,
    );
  });
}
function dotsGL(grow) {
  if (glc.width !== cv.width || glc.height !== cv.height) {
    glc.width = cv.width;
    glc.height = cv.height;
  }
  if (!TINT) tint();
  gl.viewport(0, 0, glc.width, glc.height);
  gl.clearColor(0, 0, 0, 0);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  gl.uniform2f(GL.u('wh'), W, H);
  gl.uniform1f(GL.u('grow'), grow);
  gl.uniform1f(GL.u('flatv'), mix);
  gl.uniform1f(GL.u('d'), D);
  gl.bindBuffer(gl.ARRAY_BUFFER, GL.p);
  gl.bufferData(gl.ARRAY_BUFFER, SCR, gl.DYNAMIC_DRAW);
  gl.vertexAttribPointer(GL.ap, 3, gl.FLOAT, false, 0, 0);
  gl.bindBuffer(gl.ARRAY_BUFFER, GL.c);
  gl.bufferData(gl.ARRAY_BUFFER, TINT, gl.DYNAMIC_DRAW);
  gl.vertexAttribPointer(GL.ac, 4, gl.UNSIGNED_BYTE, true, 0, 0);
  gl.disable(gl.DEPTH_TEST);
  gl.blendFunc(gl.ONE, gl.ONE);
  gl.uniform1f(GL.u('halo'), 1);
  gl.drawArrays(gl.POINTS, 0, POINTS.length); // soft glow first
  gl.enable(gl.DEPTH_TEST);
  gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
  gl.uniform1f(GL.u('halo'), 0);
  gl.drawArrays(gl.POINTS, 0, POINTS.length); // then crisp dots
  bx.setTransform(1, 0, 0, 1, 0, 0);
  bx.drawImage(glc, 0, 0);
  bx.setTransform(D, 0, 0, D, 0, 0);
}
let FLOOR = 0.86;
function room() {
  // faint rings on the ground give depth without clutter
  bx.lineWidth = 1;
  for (const r of [0.35, 0.7, 1.05]) {
    bx.strokeStyle = `rgba(160,178,190,${(0.26 - r * 0.14) * (1 - mix)})`;
    bx.beginPath();
    for (let a = 0; a <= 72; a++) {
      const t = (a / 36) * Math.PI,
        v = P3(Math.cos(t) * r, FLOOR, Math.sin(t) * r);
      a ? bx.lineTo(v[0], v[1]) : bx.moveTo(v[0], v[1]);
    }
    bx.stroke();
  }
}
let cam = {},
  PAD = [96, 92];
function camera() {
  const k = 1 - mix,
    a = view.yaw * k,
    b = view.pitch * k,
    t = PAD[0],
    bot = PAD[1];
  cam = {
    ca: Math.cos(a),
    sa: Math.sin(a),
    cb: Math.cos(b),
    sb: Math.sin(b),
    cx: W / 2 + view.x,
    cy: t + (H - t - bot) / 2 + view.y,
    r: (Math.min(W - 44, H - t - bot) / 2) * view.s * (1 + 0.6 * k),
  };
}
function P3(x, y, z) {
  const c = cam,
    x1 = x * c.ca + z * c.sa,
    z1 = z * c.ca - x * c.sa,
    y1 = y * c.cb - z1 * c.sb,
    z2 = z1 * c.cb + y * c.sb,
    k = CAM / (CAM - z2);
  return [c.cx + x1 * k * c.r, c.cy + y1 * k * c.r, z2];
}
const at3 = (p) => P3(POS[p.i * 3], POS[p.i * 3 + 1], POS[p.i * 3 + 2]);
const starAt = () => {
  const q = query,
    k = 1 - mix;
  return P3(q[0] * k, q[1] * k, q[2] * k);
};
function drawBase() {
  stale = false;
  bx.setTransform(D, 0, 0, D, 0, 0);
  bx.clearRect(0, 0, W, H);
  if (!searched || !POINTS.length) return;
  camera();
  const grow = Math.min(3, Math.sqrt(view.s)) * Math.max(0.8, Math.min(1.5, cam.r / 330));
  if (mix > 0.5) rings();
  if (mix < 1) room();
  for (const i of order) {
    const v = P3(POS[i * 3], POS[i * 3 + 1], POS[i * 3 + 2]);
    SCR[i * 3] = v[0];
    SCR[i * 3 + 1] = v[1];
    SCR[i * 3 + 2] = v[2];
  }
  if (GL) dotsGL(grow);
  else
    for (let band = 0; band < 4; band++) {
      // far to near: nearer dots are larger and brighter
      const flat = mix === 1;
      if (flat && band) break;
      bx.globalAlpha = flat ? 0.75 : [0.4, 0.6, 0.82, 1][band];
      const r = (flat ? 2.6 : [2, 3, 4.2, 5.8][band]) * grow;
      let sprite;
      let last = '';
      for (const i of order) {
        const z = SCR[i * 3 + 2];
        if (!flat && Math.max(0, Math.min(3, Math.floor((z + 1) * 2))) !== band) continue;
        const x = SCR[i * 3],
          y = SCR[i * 3 + 1];
        if (x < -60 || y < -60 || x > W + 60 || y > H + 60) continue;
        const p = POINTS[i],
          g = groupOf(p);
        if (hidden.has(g)) continue;
        if (g !== last) {
          sprite = ball(palette()[g]);
          last = g;
        }
        bx.drawImage(sprite, x - r / 2, y - r / 2, r, r);
      }
    }
  bx.globalAlpha = 1;
}
function rings() {
  bx.font = '12px Bahnschrift, "Segoe UI", sans-serif';
  bx.textAlign = 'center';
  for (let d = 0.1; d <= RMAX + 0.001; d += 0.1) {
    bx.strokeStyle = '#2b3237';
    bx.lineWidth = 1;
    bx.beginPath();
    bx.arc(cam.cx, cam.cy, (d / RMAX) * cam.r, 0, 7);
    bx.stroke();
    bx.fillStyle = '#98a3a8';
    bx.fillText(d.toFixed(1), cam.cx, cam.cy - (d / RMAX) * cam.r - 4);
  }
}
function film(c, im, x, y, size, edge) {
  const k = size / Math.max(im.naturalWidth, im.naturalHeight),
    w = im.naturalWidth * k,
    h = im.naturalHeight * k,
    r = Math.min(10, size / 9);
  c.save();
  c.beginPath();
  c.roundRect(x - w / 2, y - h / 2, w, h, r);
  c.clip();
  c.drawImage(im, x - w / 2, y - h / 2, w, h);
  c.restore();
  c.strokeStyle = edge;
  c.lineWidth = 1.2;
  c.beginPath();
  c.roundRect(x - w / 2, y - h / 2, w, h, r);
  c.stroke();
}
// ---------- home screen: scans float around the search box, then fly to their place on the map ----------
let floats = [],
  leave = 1,
  offX = 0;
function layFloats() {
  floats = [];
  if (!POINTS.length || !W) return;
  const pools = ['X-ray', 'CT', 'MRI', 'Ultrasound', 'Angiography'].map((g) =>
    POINTS.filter((p) => p.t === 'img' && p.g === g),
  );
  const cell = W < 760 ? 112 : Math.max(150, W / 9),
    cols = Math.ceil(W / cell) + 1,
    rows = Math.ceil(H / cell) + 1,
    rnd = (n) => {
      const v = Math.sin(n * 127.1) * 43758.5453;
      return v - Math.floor(v);
    };
  let n = 0;
  for (let j = 0; j < rows; j++)
    for (let i = 0; i < cols; i++) {
      const k = j * 31 + i + 7,
        x = (i + (j % 2) * 0.5) * cell + (rnd(k) - 0.5) * cell * 0.3,
        y = (j + 0.35) * cell + (rnd(k + 50) - 0.5) * cell * 0.3;
      const far = Math.hypot((x - W / 2) / Math.min(W * 0.47, 470), (y - H * 0.46) / (W < 760 ? 235 : 265));
      if (far < 1) continue;
      const pool = pools[n % pools.length],
        p = pool[Math.floor(rnd(k + 9) * pool.length)];
      n++;
      floats.push({ p, x, y, size: cell * (0.5 + rnd(k + 3) * 0.22), a: Math.min(1, 0.3 + (far - 1) * 1.1) });
    }
}
function drawFloats() {
  const e = leave < 1 ? 1 - (1 - leave) ** 3 : 0;
  if (searched && leave >= 1) return;
  for (const f of floats) {
    const im = thumb(f.p.id);
    if (!im) continue;
    let x = f.x,
      y = f.y,
      size = f.size;
    ctx.globalAlpha = hover === f.p ? 1 : f.a;
    if (searched) {
      const [tx, ty] = at3(f.p);
      x = f.x - offX + (tx - f.x + offX) * e;
      y = f.y + (ty - f.y) * e;
      size *= 1 - e * 0.92;
      ctx.globalAlpha = f.a + (1 - f.a) * e;
    }
    film(ctx, im, x, y, size, hover === f.p ? '#ff5a30' : 'rgba(255,255,255,.14)');
  }
  ctx.globalAlpha = 1;
}
const hoverDot = () => hover;
function paint() {
  if (!W || TAB !== 'search') return;
  if (stale) drawBase();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, cv.width, cv.height);
  ctx.drawImage(base, 0, 0);
  ctx.setTransform(D, 0, 0, D, 0, 0);
  drawFloats();
  if (query && searched) {
    const [qx, qy] = starAt();
    if (mix < 1) {
      const f = P3(query[0], FLOOR, query[2]);
      ctx.strokeStyle = `rgba(255,90,48,${0.55 * (1 - mix)})`;
      ctx.lineWidth = 1;
      ctx.setLineDash([3, 4]);
      ctx.beginPath();
      ctx.moveTo(qx, qy);
      ctx.lineTo(f[0], f[1]);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.beginPath();
      ctx.ellipse(f[0], f[1], 9, 4, 0, 0, 7);
      ctx.stroke();
    }
    ctx.font = '600 13px Bahnschrift, "Segoe UI", sans-serif';
    ctx.textAlign = 'left';
    for (const { p, n } of links) {
      const [x, y] = at3(p);
      const g = ctx.createLinearGradient(qx, qy, x, y);
      g.addColorStop(0, 'rgba(255,120,80,.85)');
      g.addColorStop(1, 'rgba(255,120,80,.15)');
      ctx.strokeStyle = g;
      ctx.lineWidth = n ? 1.2 : 0.8;
      ctx.beginPath();
      ctx.moveTo(qx, qy);
      ctx.lineTo(x, y);
      ctx.stroke();
    }
    for (const { p } of links) {
      const [x, y] = at3(p);
      ctx.fillStyle = colour(p);
      ctx.beginPath();
      ctx.arc(x, y, 3.6, 0, 7);
      ctx.fill();
      ctx.strokeStyle = 'rgba(255,255,255,.9)';
      ctx.lineWidth = 1.2;
      ctx.stroke();
    }
    ctx.fillStyle = 'rgba(255,90,48,.2)';
    ctx.beginPath();
    ctx.arc(qx, qy, 13 + 3 * Math.sin(pulse), 0, 7);
    ctx.fill();
    star(qx, qy, 8);
  }
  if (searched && mix < 0.5) names();
  for (const hover of new Set([picked, hoverDot()]))
    if (hover && searched) {
      const [x, y] = at3(hover);
      const mate =
        hover.t === 'img'
          ? BYID.get('cap' + hover.id)
          : hover.t === 'cap'
            ? BYID.get('img' + hover.id)
            : null;
      if (mate) {
        const [a, b] = at3(mate);
        ctx.strokeStyle = '#fff';
        ctx.lineWidth = 1.2;
        ctx.setLineDash([4, 4]);
        ctx.beginPath();
        ctx.moveTo(x, y);
        ctx.lineTo(a, b);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.beginPath();
        ctx.arc(a, b, 6, 0, 7);
        ctx.stroke();
      }
      ctx.strokeStyle = '#fff';
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.arc(x, y, 9, 0, 7);
      ctx.stroke();
    }
}
let picked = null,
  ask = 0;
let CENTRE = {};
const SHADE = {};
function centres() {
  // name each group where its dots are densest, not at the average of scattered ones
  const fam = {};
  for (const p of POINTS)
    if (p.n && !(p.k in SHADE)) {
      const j = (fam[p.f] = (fam[p.f] ?? -1) + 1);
      SHADE[p.k] = [1, 0.72, 0.86, 0.6, 0.93][j % 5];
    } // groups of one family differ in shade
  CENTRE = {};
  for (const g of new Set(POINTS.map((p) => p.n).filter(Boolean))) {
    const v = POINTS.filter((p) => p.n === g),
      s = v.filter((_, i) => i % Math.ceil(v.length / 160) === 0);
    let best = null,
      bn = -1;
    for (const p of s) {
      let n = 0;
      for (const q of v) if ((p.x - q.x) ** 2 + (p.y - q.y) ** 2 + (p.z - q.z) ** 2 < 0.012) n++;
      if (n > bn) {
        bn = n;
        best = p;
      }
    }
    CENTRE[g] = best;
  }
}
function names() {
  ctx.font = '500 13px "Segoe UI Variable Text", "Segoe UI", sans-serif';
  ctx.textAlign = 'center';
  ctx.lineJoin = 'round';
  const put = [],
    mine = links.map((l) => l.p.n).filter(Boolean)[0];
  for (const [g, p, x, y, z] of Object.entries(CENTRE)
    .filter((e) => e[1] && !hidden.has(e[1].f))
    .map(([g, p]) => [g, p, ...at3(p)])
    .sort((a, b) => (b[0] === mine) - (a[0] === mine) || b[4] - a[4])) {
    const w = ctx.measureText(g).width / 2 + 6,
      cx = Math.max(w, Math.min(W - w, x));
    const ty = y - 14;
    if (ty < PAD[0] || put.some((q) => Math.abs(q[0] - cx) < q[2] + w + 4 && Math.abs(q[1] - ty) < 24))
      continue;
    put.push([cx, ty, w]);
    ctx.globalAlpha = 0.65 + 0.35 * Math.max(0, Math.min(1, (z + 1) / 2));
    ctx.strokeStyle = 'rgba(9,11,13,.8)';
    ctx.lineWidth = 4;
    ctx.strokeText(g, cx, ty);
    ctx.fillStyle = '#eef1f0';
    ctx.fillText(g, cx, ty);
  }
  ctx.globalAlpha = 1;
}
function star(x, y, R) {
  ctx.fillStyle = '#ff5a30';
  ctx.beginPath();
  for (let i = 0; i < 10; i++) {
    const a = (Math.PI / 5) * i - Math.PI / 2,
      r = i % 2 ? R / 2.2 : R;
    ctx.lineTo(x + r * Math.cos(a), y + r * Math.sin(a));
  }
  ctx.closePath();
  ctx.fill();
  ctx.strokeStyle = '#fff';
  ctx.lineWidth = 1.3;
  ctx.stroke();
}
function captionMap(weak) {
  $('#mtitle').textContent =
    weak === true
      ? 'No good match for this query'
      : LAYOUT === 'map'
        ? 'Where your query landed'
        : 'Exact distance from your query';
  $('#mnote').textContent =
    LAYOUT === 'map'
      ? 'Point at a dot to see it, click for details. Colours are topic groups; a name describes most of a group, not every dot. A 3D view can only approximate positions. True distance is exact.'
      : 'Each dot’s distance from the star is its true cosine distance. Direction only separates the colours. Rings mark steps of 0.1.';
}
captionMap();
let from = null,
  to = null,
  fly = 1;
let turn = !calm;
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) animate();
});
function setTurn(on) {
  turn = on;
  $('#turn').textContent = on ? '❚❚' : '▶';
  animate();
}
function animate() {
  cancelAnimationFrame(anim);
  clearTimeout(anim);
  if (!query || TAB !== 'search') return;
  const goal = LAYOUT === 'exact' ? 1 : 0;
  if (calm) {
    query = to;
    mix = goal;
    fly = leave = 1;
    place();
    stale = true;
    paint();
    return;
  }
  const t0 = performance.now(),
    fly0 = fly < 1,
    leave0 = leave < 1,
    mix0 = mix;
  let last = performance.now(); // clock-based, so slow laptops skip frames instead of crawling
  const step = () => {
    if (!query || TAB !== 'search') return;
    const t = performance.now() - t0,
      ease = (d) => 1 - (1 - Math.min(1, t / d)) ** 3;
    if (fly0 && fly < 1) {
      fly = Math.min(1, t / 900);
      const e = ease(900);
      query = from.map((a, i) => a + (to[i] - a) * e);
      if (mix || goal) {
        place();
        stale = true;
      }
    }
    if (mix !== goal) {
      mix = t >= 900 ? goal : mix0 + (goal - mix0) * ease(900);
      place();
      stale = true;
    }
    if (leave0) leave = Math.min(1, t / 1300);
    const now = performance.now(),
      turning = turn && !drag && !hover && !picked && !mix && goal === 0 && view.s === 1;
    if (turning) {
      view.yaw += Math.min(80, now - last) * 0.00022;
      stale = true;
    }
    last = now;
    pulse = t / 260;
    paint();
    if (t < 4000) anim = requestAnimationFrame(step);
    else if (turn && goal === 0 && !document.hidden)
      anim = setTimeout(() => (anim = requestAnimationFrame(step)), 28); // gentle 30 fps turn; paused = no CPU
  };
  step();
}
function land(r) {
  closeCard();
  captionMap(r.good === false);
  via = r.via || 'img';
  dist = r.dist;
  RMAX = Math.ceil(Math.max(...dist) * 10) / 10;
  TINT = null;
  links =
    r.good === false
      ? []
      : [
          ...r.passages.slice(0, 4).map((h) => ({ p: BYID.get('psg' + h.id) })),
          ...r.images.slice(0, 6).map((h, k) => ({ p: matchPoint(h.id), n: k + 1 })),
        ].filter((l) => l.p);
  view.s = 1;
  view.x = view.y = 0;
  from = query || [0, -1, 0];
  to = r.query_xyz;
  query = from;
  fly = 0;
  hover = null;
  place();
  stale = true;
  animate();
}
$$('#layout button').forEach(
  (b) =>
    (b.onclick = () => {
      LAYOUT = b.dataset.l;
      $$('#layout button').forEach((x) => x.classList.toggle('on', x === b));
      view.s = 1;
      view.x = view.y = 0;
      captionMap();
      resize();
      animate();
    }),
);
function nearest(mx, my) {
  if (!searched) {
    const f = floats.find((f) => Math.hypot(f.x - mx, f.y - my) < f.size * 0.5);
    return f ? f.p : null;
  }
  if (stale) drawBase();
  for (const l of links) {
    const [x, y] = at3(l.p);
    if (Math.hypot(x - mx, y - my) < 8) return l.p;
  }
  let best = null,
    bs = 1e9;
  for (let i = 0; i < POINTS.length; i++) {
    const d = (SCR[i * 3] - mx) ** 2 + (SCR[i * 3 + 1] - my) ** 2;
    if (d > 64 || hidden.has(groupOf(POINTS[i]))) continue;
    const s = d - SCR[i * 3 + 2] * 20;
    if (s < bs) {
      bs = s;
      best = POINTS[i];
    }
  }
  return best;
}
function zoom(f, x = cam.cx, y = cam.cy) {
  const s = Math.min(30, Math.max(1, view.s * f)),
    k = s / view.s,
    ox = cam.cx - view.x,
    oy = cam.cy - view.y;
  view.x = x - ox - (x - ox - view.x) * k;
  view.y = y - oy - (y - oy - view.y) * k;
  view.s = s;
  if (s === 1) view.x = view.y = 0;
  stale = true;
  paint();
}
$('#turn').onclick = () => {
  if (!turn) {
    view.s = 1;
    view.x = view.y = 0;
  }
  setTurn(!turn);
};
$('#full').onclick = () =>
  document.fullscreenElement ? document.exitFullscreen() : $('#mapwrap').requestFullscreen();
if (calm) $('#turn').textContent = '▶';
$('#zin').onclick = () => zoom(1.8, ...(query ? starAt() : []));
$('#zout').onclick = () => zoom(1 / 1.8);
let drag = null;
const at = (e) => {
  const r = cv.getBoundingClientRect();
  return [e.clientX - r.left, e.clientY - r.top];
};
cv.oncontextmenu = (e) => {
  if (searched) e.preventDefault();
};
cv.onpointerdown = (e) => {
  const [x, y] = at(e);
  drag = { x, y, v: { ...view }, moved: false, pan: e.button === 2 || e.shiftKey || mix > 0 };
  cv.setPointerCapture(e.pointerId);
};

const KINDS = { img: 'This dot is the picture', cap: 'This dot is the caption of this picture' };
function closeCard() {
  ask++;
  picked = null;
  $('#card').hidden = true;
  paint();
}
async function openCard(p) {
  $('#tip').style.display = 'none'; // everything shown is the original record; nothing is inferred
  const n = ++ask;
  picked = p;
  paint();
  let d;
  try {
    d = await api(`/api/item/${p.t}/${p.id}`);
  } catch (e) {
    if (n === ask) {
      $('#card').innerHTML = fail(e);
      $('#card').hidden = false;
    }
    return;
  }
  if (n !== ask) return;
  const c = $('#card');
  c.innerHTML =
    '<button class="x" aria-label="Close">×</button>' +
    (d.thumb ? `<img src="${d.thumb}" alt="">` : '') +
    `<h3>${esc(d.title)}</h3><p>${esc(d.text)}</p>${KINDS[p.t] ? `<small>${KINDS[p.t]}</small>` : ''}<small>Source: ${esc(d.source)}</small>` +
    (dist
      ? `<small>Exact distance from your query to this ${{ img: 'picture', cap: 'caption', psg: 'passage' }[p.t]}: ${Math.max(0, dist[p.i]).toFixed(4)}</small>`
      : '') +
    (p.t === 'psg' ? '' : '<button class="more">Find similar scans</button>');
  c.hidden = false;
  c.scrollTop = 0;
  c.querySelector('.x').onclick = closeCard;
  const m = c.querySelector('.more');
  if (m) m.onclick = () => byImage(p.id);
}
addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && picked) closeCard();
});
cv.onpointerup = (e) => {
  if (drag && !drag.moved && e.button === 0) {
    const p = nearest(...at(e));
    if (!searched) {
      if (p) byImage(p.id);
    } else if (p) openCard(p);
    else if (picked) closeCard();
  }
  drag = null;
};
cv.onpointercancel = () => (drag = null);
cv.onpointermove = (e) => {
  const [mx, my] = at(e),
    tip = $('#tip');
  if (drag) {
    const dx = mx - drag.x,
      dy = my - drag.y;
    if (Math.abs(dx) + Math.abs(dy) > 4) drag.moved = true;
    if (drag.moved && searched) {
      if (drag.pan) {
        view.x = drag.v.x + dx;
        view.y = drag.v.y + dy;
      } else {
        view.yaw = drag.v.yaw + dx * 0.007;
        view.pitch = Math.max(-1.5, Math.min(1.5, drag.v.pitch + dy * 0.007));
        if (turn) setTurn(false);
        if (fly < 1) {
          query = to;
          fly = 1;
        }
        leave = 1;
      }
      stale = true;
      tip.style.display = 'none';
      paint();
    }
    return;
  }
  const h = nearest(mx, my);
  if (h !== hover) {
    hover = h;
    paint();
  }
  cv.style.cursor = h ? 'pointer' : '';
  if (h && META && searched && h !== picked) {
    const key = h.t + h.id,
      psg = h.t === 'psg',
      txt = psg ? META.passages[h.id] : META.images[h.id];
    if (tip.dataset.key !== key) {
      tip.dataset.key = key;
      tip.innerHTML =
        (psg ? '' : `<img src="/thumbs/${h.id}.jpg" alt="">`) +
        (psg ? `<b>${esc(txt)}</b>` : `<b>${esc(BYID.get('img' + h.id).g)}</b><span>${esc(txt)}</span>`) +
        `<i>Click for full details</i>`;
    }
    tip.style.display = 'block';
    tip.style.left = Math.max(4, mx + 14 + tip.offsetWidth > W ? mx - 14 - tip.offsetWidth : mx + 14) + 'px';
    tip.style.top = Math.max(4, Math.min(my + 14, H - tip.offsetHeight - 8)) + 'px';
  } else tip.style.display = 'none';
};
cv.onpointerleave = () => {
  hover = null;
  $('#tip').style.display = 'none';
  paint();
};
cv.addEventListener(
  'wheel',
  (e) => {
    if (!searched) return;
    e.preventDefault();
    zoom(e.deltaY < 0 ? 1.2 : 1 / 1.2, ...at(e));
  },
  { passive: false },
);
cv.ondblclick = () => {
  reset();
  stale = true;
  paint();
};
function legend() {
  $('#legend').innerHTML = Object.entries(palette())
    .map(
      ([g, c]) =>
        `<button data-g="${g}" class="${hidden.has(g) ? 'off' : ''}" aria-pressed="${!hidden.has(g)}"><i style="background:${c}"></i>${g}</button>`,
    )
    .join('');
  $$('#legend button').forEach(
    (s) =>
      (s.onclick = () => {
        const g = s.dataset.g;
        hidden.has(g) ? hidden.delete(g) : hidden.add(g);
        TINT = null;
        stale = true;
        legend();
        paint();
      }),
  );
}
addEventListener('resize', resize);
(async () => {
  legend();
  resize();
  $('#q').focus();
  try {
    [POINTS, META] = await Promise.all([api('/api/map'), api('/api/meta')]);
    POINTS.forEach((p, i) => {
      p.i = i;
      BYID.set(p.t + p.id, p);
    });
    sortByColour();
    slices();
    centres();
    FLOOR = Math.max(...POINTS.map((p) => p.y)) + 0.08;
    place();
    stale = true;
    if (!searched) layFloats();
    paint();
  } catch (e) {
    $('#stats').innerHTML = fail(e);
  }
})();
