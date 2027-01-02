// The customer's film: code, lobby, guide, camera and result. The landing page comes before it.
{
const $ = (id) => document.getElementById(id);
const icon = (id) => `<svg class="i" aria-hidden="true"><use href="#${id}"/></svg>`;
const calm = matchMedia('(prefers-reduced-motion: reduce)');

// Where the camera of the drawn yard stands behind each screen
const VIEWS = {
  code: { p: [10, 4.2, 33], t: [-0.8, 6.4, 0], fov: 52, lift: 0.2 },
  tree: { p: [-4, 3.2, 33], t: [-1.2, 5.6, 0], fov: 54, lift: 0.23 },
  treeSide: { p: [14, 6, 21], t: [2.5, 5, 0], fov: 52, lift: 0.17 },
};
let items = [], heights = {}, example = false, found = {}, score = 0, range = null, view = 'code', call = null, owner = '', mayMeasure = false;

function show(name) {
  for (const s of ['code', 'home', 'guide', 'cam', 'result']) { $(s).classList.toggle('on', s === name); $(s).inert = s !== name; }
  $('hometop').classList.toggle('on', name === 'home');
  view = name === 'code' ? 'code' : name === 'guide' ? 'treeSide' : 'tree';
}

// Sends something to the backend. Returns [worked, answer]
async function send(method, path, body, type = 'application/json') {
  const reply = await fetch(path, { method, headers: { 'Content-Type': type }, body: type === 'application/json' ? JSON.stringify(body || {}) : body }).catch(() => null);
  if (!reply) return [false, "Can't reach the server. Try again in a moment."];
  const answer = await reply.json().catch(() => null);
  return [reply.ok, reply.ok ? answer : typeof answer?.detail === 'string' ? answer.detail : 'Please check what you typed.'];
}

// ---------- The code ----------
async function openPrivateLink() {
  const code = location.hash.slice(1);
  if (!code) return;
  const [ok, answer] = await send('POST', 'login', { code });
  if (ok) openLobby(answer); else { $('codemsg').textContent = `This link doesn't work. ${answer}`; }
}
window.onhashchange = openPrivateLink;

function drawCode() {
  const v = $('invite').value.toUpperCase().replace(/[^A-Z0-9]/g, '');
  $('invite').value = v;
  $('boxes').innerHTML = [0, 1, 2, 3, 4, 5].map((i) => `<b class="${v[i] ? 'full' : i === v.length ? 'next' : ''}">${v[i] || ''}</b>`).join('');
  $('open').disabled = v.length < 6;
}
$('invite').oninput = drawCode;
$('codeform').onsubmit = async (e) => {
  e.preventDefault();
  $('open').disabled = true;
  const [ok, answer] = await send('POST', 'login', { code: $('invite').value });
  $('open').disabled = false;
  if (ok) { $('invite').blur(); openLobby(answer); return; }
  $('codemsg').textContent = answer;
  $('codebox').classList.remove('bad'); void $('codebox').offsetWidth; $('codebox').classList.add('bad');
};
function openLobby(mine) {
  ({ items, heights, example } = mine);
  owner = mine.company.owner;
  document.querySelectorAll('[data-owner]').forEach((el) => (el.textContent = owner));
  document.querySelectorAll('[data-company]').forEach((el) => (el.textContent = mine.company.name));
  $('mail').hidden = true;
  $('lastthing').textContent = `${owner} gets your film`;
  $('lasttext').textContent = 'You get the price by email';
  $('hello').textContent = `Hi ${mine.name.split(' ')[0]}`;
  $('toguide').disabled = mine.sent; $('toguide').textContent = mine.sent ? `Sent. ${owner} will email your quote` : "Let's go";
  show('home');
}

// ---------- Guide ----------
let card = 0, language = navigator.language.startsWith('he') ? 'he' : 'en';
$('toguide').onclick = () => { show('guide'); $('cards').scrollTo({ left: 0 }); setCard(0); };
function setCard(n) {
  card = n;
  [...$('dots').children].forEach((d, i) => d.classList.toggle('on', i === n));
  $('next').textContent = n < 2 ? 'Next' : 'Start filming';
}
$('cards').onscroll = () => { const n = Math.round($('cards').scrollLeft / $('cards').clientWidth); if (n !== card) setCard(n); };
$('next').onclick = () => card < 2 ? $('cards').scrollTo({ left: (card + 1) * $('cards').clientWidth, behavior: calm.matches ? 'auto' : 'smooth' }) : startFilming();
const drawLanguage = () => ($('lang').textContent = language === 'he' ? 'Voice: עברית. Tap for English' : 'Voice: English. Tap for עברית');
$('lang').onclick = () => { language = language === 'he' ? 'en' : 'he'; drawLanguage(); };

// ---------- Camera ----------
const ARC = 2 * Math.PI * 28;
for (const id of ['arc', 'arc2']) { $(id).style.strokeDasharray = ARC; $(id).style.strokeDashoffset = ARC; }
let clockStart = 0, talkTimer, wakeLock, alone = false, seen = {}; // alone: filming without the guide. seen: a picture of each moment the AI saved something
async function startFilming() {
  if (call) return;
  $('next').textContent = 'Opening the camera…';
  call = new LiveCall(onMessage, onEnd);
  try { await call.start(language, $('video'), $('voice'), example); }
  catch (e) { call.stop(e.name === 'NotAllowedError' ? 'Allow the camera and the microphone, then tap again' : e.name === 'NotFoundError' ? 'No camera was found' : 'The camera did not open. Tap to try again'); return; }
  if (call.over) return;
  found = {}; score = 0; range = null; seen = {}; alone = false; mayMeasure = false; clockStart = performance.now();
  $('line').textContent = language === 'he' ? 'מתחברים…' : 'Connecting…'; $('mute').textContent = 'Mute me'; $('mute').setAttribute('aria-pressed', false);
  $('say').dir = language === 'he' ? 'rtl' : 'ltr';
  $('video').hidden = false; $('yard').hidden = true;
  drawChips(); drawScore(); show('cam');
  wakeLock = await navigator.wakeLock?.request('screen').catch(() => null); // keep the screen on while filming
}
function onMessage(message) {
  if (message.caption) {
    $('line').textContent = message.caption; $('say').classList.add('talk');
    clearTimeout(talkTimer); talkTimer = setTimeout(() => $('say').classList.remove('talk'), 1200);
  }
  if (message.alone) { alone = true; $('line').textContent = message.alone; }
  if (message.example) $('example').hidden = false;
  if (message.picture) { seen[message.picture] = takePicture(); call.sendPicture(message.picture, seen[message.picture]); }
  if (message.found) {
    found[message.found.id] = { ...message.found, picture: seen[message.found.moment] };
    score = message.score; range = message.range; mayMeasure = message.measure; drawScore(); navigator.vibrate?.(30);
  }
  if (message.found || message.next) drawChips(message.next);
}
function onEnd(problem) {
  film = call.video; call = null; wakeLock?.release();
  $('video').srcObject = null; $('video').removeAttribute('src'); $('voice').srcObject = null; $('video').hidden = true; $('yard').hidden = false;
  const filmed = clockStart && performance.now() - clockStart > 5000;
  if (Object.keys(found).length || filmed) askHeight(problem); // the owner can use the film even when the AI failed
  else { show('guide'); setCard(card); if (problem) $('next').textContent = problem; }
  clockStart = 0;
}
$('mute').onclick = () => {
  const on = $('mute').getAttribute('aria-pressed') !== 'true';
  $('mute').setAttribute('aria-pressed', on); $('mute').textContent = on ? 'Unmute me' : 'Mute me'; call?.mute(on);
};
$('finish').onclick = () => call?.stop();
$('quit').onclick = () => { found = {}; mayMeasure = false; call?.stop(); show('home'); };
function drawScore() {
  $('arc').style.strokeDashoffset = ARC * (1 - score / 100);
  $('ring').setAttribute('aria-label', `Details score ${score} of 100`);
  if (score) { $('ring').classList.remove('pop'); void $('ring').offsetWidth; $('ring').classList.add('pop'); }
  $('score').textContent = Math.round(score);
}
function drawChips(next) {
  $('chips').innerHTML = items.filter((i) => !i.measured).map((i) => `<span class="${found[i.id]?.state || (i.id === next ? 'now' : '')}" title="${i.name}">${icon(found[i.id]?.state === 'ok' ? 'tick' : i.icon)}<em>${i.name}</em></span>`).join('');
}
// A small square picture of what the camera sees right now
function takePicture() {
  const v = $('video'), c = document.createElement('canvas'), side = Math.min(v.videoWidth, v.videoHeight);
  if (!side) return '';
  c.width = c.height = 320;
  c.getContext('2d').drawImage(v, (v.videoWidth - side) / 2, (v.videoHeight - side) / 2, side, side, 0, 0, 320, 320);
  return c.toDataURL('image/jpeg', 0.8);
}

// ---------- The height, after the film ----------
// Measured when the film showed that it is safe. Otherwise, or if it doesn't work, the customer chooses it by eye
function askHeight(problem) {
  const keep = (answer) => { found.size = answer.found; ({ score, range } = answer); };
  new Measure($('phone'), 'I can’t measure it now', async (readings, picture) => {
    const [ok, answer] = await send('POST', 'height', { readings, picture });
    if (!ok) return null;
    if (answer.again) return answer;
    keep(answer);
    return { text: `About ${answer.found.feet[0]} to ${answer.found.feet[1]} ft` };
  }, () => showResult(problem), {
    heights,
    save: async (height) => { const [ok, answer] = await send('POST', 'height/guess', { height }); if (ok) keep(answer); return ok; },
  }).start(mayMeasure);
}

// ---------- Result ----------
function drawEstimate() {
  const dollars = (n) => '$' + n.toLocaleString('en-US');
  $('estimate-top').textContent = range ? 'Probably between' : 'No price range yet';
  $('estimate-price').textContent = range ? `${dollars(range.low)} and ${dollars(range.high)}` : '';
  const wires = range?.wires ? `We saw wires near it, so ${owner} checks them first.` : `${owner} checks your film and confirms the price.`;
  const height = range?.feet ? `for a tree of about ${range.feet[0]} to ${range.feet[1]} ft` : range?.guess ? `for a tree of ${range.guess[0].toLowerCase()}${range.guess.slice(1)}, as you guessed` : 'and we don’t know the height, so the range is wide';
  const crane = range?.no_crane ? ` It doesn’t include a crane. If this tree needs one, ${owner} will tell you.` : '';
  $('estimate-text').textContent = range
    ? `This is a first estimate, not a quote, ${height}.${crane} ${wires}`
    : `We need ${found.size ? 'a few more details' : 'the height, or more details,'} for one. Film again, or send it now and ${owner} will work out the price.`;
}
function showResult(problem) {
  show('result'); $('result').scrollTop = 0;
  $('sub').textContent = problem ? `${problem} Your film is safe, and you can still send it.` : alone ? `${owner} watches it, then sends the price.` : `Details collected, out of 100. ${owner} checks it, then sends the price.`;
  $('headline').textContent = alone ? 'Your film is ready' : score >= 80 ? 'A great film' : score >= 50 ? 'A good start' : `${owner} will need more`;
  $('score2').textContent = Math.round(score);
  $('arc2').style.strokeDashoffset = ARC;
  requestAnimationFrame(() => requestAnimationFrame(() => ($('arc2').style.strokeDashoffset = ARC * (1 - score / 100))));
  drawEstimate();
  $('finds').replaceChildren(...items.map((i) => {
    const f = found[i.id], row = document.createElement('div');
    row.className = 'row';
    row.innerHTML = `${f?.picture && !i.spoken ? `<img alt="" src="${f.picture}">` : `<span class="ico">${icon(i.icon)}</span>`}<div><b>${i.name}</b><small dir="auto"></small></div><span class="mark ${f?.state || 'miss'}">${icon(f?.state === 'ok' ? 'tick' : 'eye')}</span>`;
    row.querySelector('small').textContent = f?.note || `Not collected. ${owner} will check`;
    return row;
  }));
  $('send').disabled = false; $('send').textContent = `Send to ${owner}`; $('again').hidden = false; $('mine').hidden = true;
}
let film = null; // the last call's video
$('send').onclick = async () => {
  $('send').disabled = true; $('send').textContent = 'Sending your video…';
  const video = await film;
  const [saved, why] = video?.size ? await send('PUT', 'video', video, video.type.split(';')[0]) : [false, 'There is no film. Film again'];
  const [ok, answer] = saved || !alone ? await send('POST', 'send') : [false, why]; // after a guided call the owner still gets the pictures
  if (!ok) { $('send').disabled = false; $('send').textContent = answer; return; }
  $('send').innerHTML = icon('tick') + `Sent. ${owner} will email your quote`; $('again').hidden = true; $('mine').hidden = false;
  const shades = ['#3f8f3a', '#ff6a2b', '#ffc02e', '#62ad45'];
  for (let i = 0; i < 22; i++) {
    const leaf = document.createElement('i'); leaf.className = 'leaf';
    leaf.style.cssText = `left:${(i * 37) % 100}%;background:${shades[i % 4]};--dx:${(i * 53) % 120 - 60}px;animation-delay:${(i % 8) * 0.09}s`;
    $('phone').append(leaf); leaf.onanimationend = () => leaf.remove();
  }
};
$('again').onclick = () => show('home');

// ---------- The drawing behind the screens ----------
let yard = null;
try { yard = buildYard($('yard')); } catch (e) { console.error(e); } // without 3D the app still works
if (yard) {
  const eye = { p: [16, 9, 48], t: [-0.6, 6.4, 0], fov: 52, lift: 0.2 };
  let last = performance.now();
  const frame = (now) => {
    requestAnimationFrame(frame);
    if (document.hidden) return;
    const v = VIEWS[view], time = now / 1000, step = 1 - Math.exp(-Math.min(0.05, (now - last) / 1000) * 2.2);
    last = now;
    if ($('yard').hidden) return;
    const drift = calm.matches ? 0 : Math.sin(time * 0.25) * 0.8;
    for (let i = 0; i < 3; i++) { eye.p[i] += (v.p[i] + (i ? 0 : drift) - eye.p[i]) * step; eye.t[i] += (v.t[i] - eye.t[i]) * step; }
    eye.fov += (v.fov - eye.fov) * step; eye.lift += (v.lift - eye.lift) * step;
    yard.camera.position.set(...eye.p); yard.camera.lookAt(...eye.t); yard.camera.fov = eye.fov;
    yard.draw(eye.lift);
  };
  requestAnimationFrame(frame);
}
setInterval(() => { const s = Math.floor((performance.now() - clockStart) / 1000); if (call) $('clock').textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; }, 500);

drawCode(); drawLanguage(); show('code');
if (sessionStorage.getItem('company')) $('back').href = `./?company=${sessionStorage.getItem('company')}`;
const demoCode = sessionStorage.getItem('demo-code'); // only without a mail account
if (location.hash) openPrivateLink();
else if (demoCode) { sessionStorage.removeItem('demo-code'); $('mailcode').textContent = demoCode; $('mail').hidden = false; }
else fetch('me').then(async (reply) => { if (reply.ok) openLobby(await reply.json()); }).catch(() => {}); // still logged in after a reload
}
