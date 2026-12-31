// Dave's page: the list of jobs, and each job's film with the AI's notes on it, the price from the table, and his decision.
{
const $ = (id) => document.getElementById(id);
const dollars = (n) => '$' + Number(n).toLocaleString('en-US');
const chosen = {}; // job id -> which price he picked
const clock = (seconds) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`;

// Makes an element. Text is always set as text, because notes come from the AI
function make(tag, text, parent, more = {}) {
  const el = Object.assign(document.createElement(tag), more);
  if (text !== undefined) el.textContent = text;
  parent?.append(el);
  return el;
}

async function ask(path, body) {
  const reply = await fetch(path, body && { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  if (reply.status === 401) location.href = './'; // not logged in as the owner
  return reply.ok ? reply.json() : null;
}

// The film, with each note shown over it for four seconds from the moment the AI saw it
function drawFilm(job, card) {
  const film = make('div', undefined, card, { className: 'film' });
  const video = make('video', undefined, film, { src: `jobs/${job.id}/video`, controls: true, playsInline: true, preload: 'metadata' });
  const note = make('p', '', film, { dir: 'auto' });
  video.ontimeupdate = () => {
    const now = Object.values(job.found).filter((f) => video.currentTime >= f.second && video.currentTime < f.second + 4);
    note.textContent = now.map((f) => f.note).join(' · ');
  };
  return video;
}

// Draws one job. The film is drawn once, so it keeps its place when he changes an answer
function openJob(job, card) {
  make('h2', `${job.name}, ${job.thing}`, card);
  make('p', `${[job.address, job.phone, job.email].filter(Boolean).join(' · ')}. The film shows ${job.score}% of what we need.`, card, { className: 'soft' });
  const video = job.has_video ? drawFilm(job, card) : null;
  if (!video) make('p', 'The film itself is not here, only what was noted.', card, { className: 'soft' });
  drawJob(job, make('div', undefined, card, { style: 'display:grid;gap:16px' }), video);
}

function drawJob(job, card, video) {
  card.replaceChildren();
  const list = make('div', undefined, card);
  const change = (answers, called = job.utility_called) => ask(`jobs/${job.id}`, { answers, utility_called: called }).then((fresh) => fresh && drawJob(fresh, card, video));

  for (const name of Object.keys(job.labels)) {
    const item = job.found[name], row = make('div', undefined, list, { className: 'row' + (job.open.includes(name) ? ' open' : '') });
    if (item?.picture) make('img', undefined, row, { src: item.picture, alt: 'What the customer filmed' }); else make('i', '–', row);
    const side = make('div', undefined, row);
    make('b', job.labels[name], side);
    if (item?.seen && item.seen !== 'None' && item.seen !== job.answers[name] && item.answer === job.answers[name]) make('small', `The AI thinks: ${item.seen}, not sure`, side);
    make('small', item?.note || (name === 'crane' ? 'Yours to decide' : 'Not filmed'), side, { dir: 'auto' });
    if (item && video) make('button', `Watch at ${clock(item.second)}`, side, { className: 'at', type: 'button' }).onclick = () => { video.currentTime = Math.max(0, item.second - 2); video.play(); video.scrollIntoView({ behavior: 'smooth', block: 'center' }); };
    if (!job.priced) continue;
    const pick = make('select', undefined, side);
    pick.setAttribute('aria-label', job.labels[name]);
    if (!job.answers[name]) make('option', 'Not answered', pick, { value: '' });
    for (const answer of job.choices[name]) make('option', answer, pick, { value: answer });
    pick.value = job.answers[name] || '';
    pick.disabled = !!job.price;
    pick.onchange = () => pick.value && change({ [name]: pick.value });
    if (job.warnings[name]) make('p', job.warnings[name], side, { className: 'warn' });
    if (name === 'wires' && job.answers.wires !== 'None') {
      const label = make('label', undefined, side, { className: 'check' });
      make('input', undefined, label, { type: 'checkbox', checked: job.utility_called, disabled: !!job.price }).onchange = (e) => change({}, e.target.checked);
      label.append('I called the utility');
    }
  }
  if (job.priced) drawPrices(job, card, video);
}

function drawPrices(job, card, video) {
  const options = make('div', undefined, card, { className: 'options' });
  const best = job.options[Math.min(chosen[job.id] || 0, job.options.length - 1)];
  job.options.forEach((option, i) => {
    const b = make('button', undefined, options, { className: 'option', type: 'button' });
    b.setAttribute('aria-pressed', option === best);
    b.append(option.with_crane ? 'With a crane' : job.options.length > 1 ? 'Without a crane' : 'Calculated price');
    make('strong', dollars(option.price), b);
    make('small', `${option.hours} hours, ${option.days} ${option.days === 1 ? 'day' : 'days'}`, b);
    make('small', option.bring.length ? 'Bring: ' + option.bring.join(', ') : '', b);
    b.onclick = () => { chosen[job.id] = i; drawJob(job, card, video); };
  });
  if (job.price) {
    make('p', `${dollars(job.price)} approved. ${job.real_mail ? `The quote was emailed to ${job.email}.` : 'This demo has no mail account, so the email was saved and not sent.'}`, card, { style: 'font-weight:700' });
    make('a', 'Open the quote', card, { href: `jobs/${job.id}/quote.pdf`, target: '_blank' });
    return;
  }
  const label = make('label', 'Your price', card), price = make('input', undefined, label, { type: 'number', min: 1, value: best.price });
  if (job.open.length) make('p', 'Decide these first: ' + job.open.map((name) => job.labels[name].toLowerCase()).join(', '), card, { className: 'warn' });
  const go = make('button', 'Approve and email the quote', card, { className: 'go', type: 'button', disabled: !!job.open.length });
  go.onclick = async () => {
    go.disabled = true;
    const done = await ask(`jobs/${job.id}/approve`, { price: Math.round(price.value), with_crane: best.with_crane });
    if (done) drawJob(done, card, video); else { go.disabled = false; go.textContent = "That didn't work. Tap to try again"; }
  };
}

// ---------- The list ----------
const GROUPS = [
  ['Films to review', (job) => !job.price && (job.open.length || !job.priced)],
  ['Quotes waiting for your OK', (job) => !job.price && job.priced && !job.open.length],
  ['Sent to the customer', (job) => job.price],
];
function summary(job) {
  if (job.price) return `${dollars(job.price)}, ${job.real_mail ? 'emailed' : 'saved, no mail account'}`;
  const parts = [`${job.score}% collected`];
  if (job.range) parts.push(`${dollars(job.range.low)} to ${dollars(job.range.high)}`);
  if (job.open.length) parts.push('to decide: ' + job.open.map((name) => job.labels[name].toLowerCase()).join(', '));
  return parts.join(' · ');
}
function drawList(jobs) {
  make('h1', 'Your jobs', $('page'));
  for (const [title, fits] of GROUPS) {
    const group = jobs.filter(fits), box = make('article', undefined, $('page'));
    make('h2', `${title} (${group.length})`, box);
    if (!group.length) make('p', 'Nothing here now.', box, { className: 'soft' });
    for (const job of group) {
      const link = make('a', undefined, box, { className: 'job', href: `#${job.id}` });
      make('b', `${job.name}, ${job.thing}`, link);
      make('small', summary(job), link);
    }
  }
}

// owner.html shows the list, owner.html#3 shows job 3
async function open() {
  const jobs = await ask('jobs');
  if (!jobs) return;
  $('page').replaceChildren(); scrollTo(0, 0);
  const job = jobs.find((one) => `#${one.id}` === location.hash);
  if (!job) { drawList(jobs); return; }
  make('a', 'All jobs', $('page'), { href: '#', className: 'back' });
  openJob(job, make('article', undefined, $('page')));
}
window.onhashchange = open;
open();
}
