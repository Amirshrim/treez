// The owner's page: signing in, the list of jobs, and each job with its suggested price, its film and the owner's decision.
{
const $ = (id) => document.getElementById(id);
const dollars = (n) => '$' + Number(n).toLocaleString('en-US');
const chosen = {}; // job id -> which price they picked
const editing = new Set(); // jobs whose answers are open for changes
let company = {}; // whose page this is
let filming = false; // true when a visit starts, so its camera opens with the job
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
  if (reply.status === 401) drawSignIn();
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

// ---------- Signing in ----------
function drawSignIn() {
  $('page').replaceChildren(); $('page').className = 'signin';
  const form = make('form', undefined, make('div', undefined, $('page'), { className: 'panel' }));
  const title = make('h1', 'Your films are waiting', form), hint = make('p', 'For tree companies that use treez. We email you a code.', form);
  const label = make('label', 'Your business email', form, { className: 'field' });
  const input = make('input', undefined, label, { type: 'email', required: true, autocomplete: 'email' });
  const go = make('button', 'Send me a code', form, { className: 'go' });
  make('a', 'I need a quote for my tree', form, { className: 'quiet', href: './' });
  let waiting = false; // true once the code is on its way
  form.onsubmit = async (e) => {
    e.preventDefault();
    go.disabled = true;
    const done = await fetch(waiting ? 'owner/login' : 'owner/code', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(waiting ? { code: input.value } : { email: input.value }) }).catch(() => null);
    const answer = await done?.json().catch(() => null);
    go.disabled = false;
    if (!done?.ok) { hint.textContent = typeof answer?.detail === 'string' ? answer.detail : "That didn't work. Try again."; return; }
    if (waiting) { open(); return; }
    waiting = true;
    title.textContent = 'Enter your code';
    hint.textContent = answer.real_mail ? 'If this email belongs to a company here, the code is in your inbox.' : 'This demo has no mail account, so the code is printed where treez was started.';
    label.firstChild.textContent = 'Code'; go.textContent = 'Sign in';
    Object.assign(input, { type: 'text', value: '', maxLength: 6, autocomplete: 'one-time-code' });
    input.setAttribute('autocapitalize', 'characters'); input.focus();
  };
}

// ---------- One job ----------
// The film is drawn once, so it keeps its place when an answer changes
function openJob(job) {
  if (job.price_hidden) editing.add(job.id);
  const top = make('div', undefined, $('page'), { className: 'panel' });
  const card = make('div', undefined, $('page'), { className: 'panel white' });
  const video = job.has_video ? drawFilm(job, card) : null;
  if (!video) make('p', 'The film itself is not here, only what was noted.', card, { className: 'soft' });
  make('p', [job.address, job.phone, job.email].filter(Boolean).join(' · '), card, { className: 'soft small' });
  const edit = make('div', undefined, $('page'), { className: 'panel white' });
  const draw = (fresh) => { drawOffer(fresh, top, draw); drawAnswers(fresh, edit, video, draw); };
  draw(job);
}

// The suggested price, what it is based on, and the three things the owner can do
function drawOffer(job, card, draw) {
  card.replaceChildren();
  const first = job.name.split(' ')[0];
  make('p', job.price ? `The quote for ${job.name} is out.` : job.price_hidden ? `The film for ${job.name} is in.` : `Hi ${company.owner}! The film for ${job.name} is in. This is the suggested price:`, card, { className: 'hello' });
  if (job.price_hidden) {
    make('h1', `${job.open.length} to answer`, card);
    make('p', 'Answer them and the price appears. No number before that.', card);
    const again = make('div', undefined, card, { className: 'acts' });
    make('button', job.has_video ? 'Film again' : 'Film the tree', again, { className: 'go second', type: 'button' }).onclick = () => new Visit(job.id, company.example, open).film();
    make('button', 'Record my voice', again, { className: 'go second', type: 'button' }).onclick = () => new Visit(job.id, company.example, open).voice();
  }
  const best = job.options[Math.min(chosen[job.id]?.option || 0, job.options.length - 1)];
  if (job.price) {
    make('h1', dollars(job.price), card);
    make('p', job.real_mail ? `Emailed to ${job.email}.` : 'This demo has no mail account, so the email was saved and not sent.', card);
    make('a', 'Open the quote', card, { className: 'go', href: `jobs/${job.id}/quote.pdf`, target: '_blank' });
  } else if (!job.price_hidden) {
    const options = make('div', undefined, card, { className: 'options' });
    job.options.forEach((option, i) => {
      const b = make('button', undefined, options, { className: 'option', type: 'button' });
      b.setAttribute('aria-pressed', option === best);
      b.append(option.with_crane ? 'With a crane' : job.options.length > 1 ? 'Without a crane' : 'Calculated price');
      make('strong', dollars(option.price), b);
      make('small', `${option.hours} hours, ${option.days} ${option.days === 1 ? 'day' : 'days'}`, b);
      make('small', option.bring.length ? 'Bring: ' + option.bring.join(', ') : '', b);
      b.onclick = () => { chosen[job.id] = { option: i }; draw(job); };
    });
  }
  make('p', 'Based on', card, { className: 'small' });
  const based = make('dl', undefined, card, { className: 'based' });
  for (const name of Object.keys(job.labels).filter((one) => one !== 'crane')) {
    const pair = make('div', undefined, based, { className: job.open.includes(name) ? 'open' : '' });
    make('dt', job.labels[name], pair); make('dd', job.answers[name] || 'Not answered', pair);
  }
  if (!job.price && job.open.length) make('p', 'Still open: ' + job.open.map((name) => job.labels[name].toLowerCase()).join(', ') + '.', card, { className: 'warn' });
  const acts = make('div', undefined, card, { className: 'acts' });
  if (!job.price) {
    const mine = chosen[job.id]?.price || best?.price; // their own price, or the calculated one
    const go = make('button', job.open.length ? 'Decide what is open' : `Approve ${dollars(mine)}`, acts, { className: 'go', type: 'button' });
    go.onclick = async () => {
      if (job.open.length) { edit(true); return; }
      go.disabled = true;
      const done = await ask(`jobs/${job.id}/approve`, { price: mine, with_crane: best.with_crane });
      if (done) draw(done); else { go.disabled = false; go.textContent = "That didn't work. Tap to try again"; }
    };
    const edit = (on) => { editing[on ? 'add' : 'delete'](job.id); draw(job); if (on) $('edit').scrollIntoView({ behavior: 'smooth' }); };
    if (!job.price_hidden) make('button', editing.has(job.id) ? 'Done' : 'Edit', acts, { className: 'go second', type: 'button' }).onclick = () => edit(!editing.has(job.id));
  }
  // A visit is agreed on the phone. Without a number, by email
  make('a', job.phone ? `Call ${first}` : `Email ${first}`, acts, { className: 'go second', href: job.phone ? `tel:${job.phone.replace(/[^+\d]/g, '')}` : `mailto:${job.email}` });
}

// Every answer with its picture and its moment in the film, and the owner's own price
function drawAnswers(job, card, video, draw) {
  card.id = 'edit'; card.hidden = !editing.has(job.id) || !!job.price;
  card.replaceChildren();
  if (card.hidden) return;
  make('h2', 'Change anything', card);
  const list = make('div', undefined, card);
  const change = (answers, called = job.utility_called) => ask(`jobs/${job.id}`, { answers, utility_called: called }).then((fresh) => { if (fresh) { delete chosen[job.id]?.price; draw(fresh); } });
  for (const name of Object.keys(job.labels)) {
    const item = job.found[name], row = make('div', undefined, list, { className: 'row' + (job.open.includes(name) ? ' open' : '') });
    if (item?.picture) make('img', undefined, row, { src: item.picture, alt: 'What the customer filmed' }); else make('i', '–', row);
    const side = make('div', undefined, row);
    make('b', job.labels[name], side);
    if (item?.seen && item.seen !== 'None' && item.seen !== job.answers[name] && item.answer === job.answers[name]) make('small', `The AI thinks: ${item.seen}, not sure`, side);
    make('small', item?.note || (name === 'crane' ? 'Yours to decide' : 'Not filmed'), side, { dir: 'auto' });
    if (item?.second !== undefined && video) make('button', `Watch at ${clock(item.second)}`, side, { className: 'at', type: 'button' }).onclick = () => { video.currentTime = Math.max(0, item.second - 2); video.play(); video.scrollIntoView({ behavior: 'smooth', block: 'center' }); };
    const pick = make('select', undefined, side);
    pick.setAttribute('aria-label', job.labels[name]);
    if (!job.answers[name]) make('option', 'Not answered', pick, { value: '' });
    for (const answer of job.choices[name]) make('option', answer, pick, { value: answer });
    pick.value = job.answers[name] || '';
    pick.onchange = () => pick.value && change({ [name]: pick.value });
    if (name === 'size') make('button', 'Measure it', side, { className: 'at', type: 'button' }).onclick = () => tryHeight((groups) => groups.length === 1 && change({ size: groups[0] }));
    if (job.warnings[name]) make('p', job.warnings[name], side, { className: 'warn' });
    if (name === 'wires' && job.answers.wires !== 'None') {
      const label = make('label', undefined, side, { className: 'check' });
      make('input', undefined, label, { type: 'checkbox', checked: job.utility_called }).onchange = (e) => change({}, e.target.checked);
      label.append('I called the utility');
    }
  }
  if (job.price_hidden) return;
  const option = Math.min(chosen[job.id]?.option || 0, job.options.length - 1);
  const price = make('input', undefined, make('label', 'Your price, in dollars', card), { type: 'number', min: 1, step: 1, inputMode: 'numeric', value: chosen[job.id]?.price || job.options[option].price });
  price.onchange = () => { chosen[job.id] = { option, price: Math.round(price.value) || undefined }; draw(job); };
}

// ---------- The list ----------
const GROUPS = [
  ['New quotes to check', (job) => !job.price && job.open.length],
  ['Ready for your OK', (job) => !job.price && !job.open.length],
  ['Sent to the customer', (job) => job.price],
];
function summary(job) {
  if (job.price) return job.real_mail ? 'Emailed' : 'Saved, no mail account';
  return job.open.length ? 'To decide: ' + job.open.map((name) => job.labels[name].toLowerCase()).join(', ') : 'Everything is answered';
}
function drawList(jobs) {
  const { payment } = company;
  const visit = make('div', undefined, $('page'), { className: 'panel film-it' });
  if (payment.open) {
    make('h2', 'At a customer’s house?', visit);
    make('p', 'Film the tree and talk. We fill your price table and ask only for what is missing.', visit);
    make('button', 'Film a video for a quote', visit, { className: 'go', type: 'button' }).onclick = () => { visit.lastChild.remove(); drawVisit(visit); };
  } else {
    make('h2', 'Your page is closed', visit);
    make('p', `For $${payment.price} it opens for ${payment.days} days, and new films can come in. You keep the jobs you already have.`, visit);
    make('a', 'Open my page', visit, { className: 'go', href: 'signup.html#pay' });
  }
  for (const [title, fits] of GROUPS) {
    const group = jobs.filter(fits);
    if (!group.length && title !== GROUPS[0][0]) continue;
    const box = make('div', undefined, $('page'), { className: title === GROUPS[2][0] ? 'panel sent' : 'panel' });
    make('h2', `${title} (${group.length})`, box);
    if (!group.length) make('p', 'When a customer finishes a film, it shows up here and you get an email.', box);
    for (const job of group) {
      const link = make('a', undefined, box, { className: 'job', href: `#${job.id}` }), side = make('div', undefined, link);
      make('b', job.name, side);
      make('small', summary(job), side);
      make('strong', job.price_hidden ? '' : dollars(job.price || job.options[0].price), link);
    }
  }
  const share = make('div', undefined, $('page'), { className: 'panel white' });
  make('h2', 'Your page for customers', share);
  if (payment.open) {
    const mine = `${location.origin}/?company=${payment.link}`;
    make('a', mine, share, { href: mine });
    make('p', `Open until ${new Date(payment.paid_until * 1000).toLocaleDateString('en-US', { dateStyle: 'long' })}.`, share, { className: 'soft' });
    if (payment.can_pay) make('a', `Add ${payment.days} days`, share, { className: 'go', href: 'signup.html#pay' });
  } else make('p', 'You get a link for your customers when you open it.', share, { className: 'soft' });
  make('a', 'Change my rates', share, { className: 'quiet', href: 'signup.html#rates' });
  const known = make('div', undefined, $('page'), { className: 'panel white' });
  make('h2', 'How exact is the height?', known);
  make('p', 'Measure something you know the height of, such as a building.', known);
  make('button', 'Try it', known, { className: 'go', type: 'button' }).onclick = () => tryHeight(() => {});
}

// Measures a height with this phone. use(groups) gets the answers of the table that fit it
function tryHeight(use) {
  let groups = [];
  new Measure(document.body, 'Stop', async (readings) => {
    const answer = await ask('owner/height', readings);
    if (!answer?.feet) return answer;
    groups = answer.groups;
    return { text: `About ${answer.feet[0]} to ${answer.feet[1]} ft` };
  }, () => use(groups)).start();
}

// For the owner, or a salesperson, standing next to the customer. They film in the same screens as a customer
function drawVisit(box) {
  const form = make('form', undefined, box, { id: 'visit' });
  for (const [text, name, type] of [['Customer’s name', 'name', 'text'], ['Email, for the quote', 'email', 'email'], ['Phone', 'phone', 'tel'], ['Address', 'address', 'text']]) {
    make('input', undefined, make('label', text, form, { className: 'field' }), { name, type, required: name !== 'address', maxLength: name === 'phone' ? 30 : 80 });
  }
  const go = make('button', 'Start filming', form, { className: 'go' }), problem = make('p', '', form, { className: 'warn' });
  form.onsubmit = async (e) => {
    e.preventDefault();
    go.disabled = true;
    const started = await ask('visits', Object.fromEntries(new FormData(form)));
    if (started) { filming = true; location.hash = started.number; return; }
    go.disabled = false; problem.textContent = 'Please check the details.';
  };
}

// owner.html shows the list, owner.html#3 shows job 3
async function open() {
  const answer = await ask('jobs');
  if (!answer) return;
  company = answer;
  $('page').replaceChildren(); $('page').className = ''; scrollTo(0, 0);
  const job = answer.jobs.find((one) => `#${one.id}` === location.hash);
  const top = make('div', undefined, $('page'), { className: 'top' });
  make('span', company.payment.name, top);
  if (!job) { drawList(answer.jobs); return; }
  make('a', 'All jobs', top, { href: '#' });
  openJob(job);
  if (filming) { filming = false; new Visit(job.id, company.example, open).film(); }
}
window.onhashchange = open;
open();
}
