// The landing page: the customer signs in with an email, or makes a user, and starts a guided video quote.
{
const $ = (id) => document.getElementById(id);
// Each step has its own photo
const STEPS = { start: 'Photo: Monika Murren, CC0', details: 'Photo: gregor, CC BY-SA 4.0', choose: 'Photo: Eric Li, CC0' };
let company = null, user = {};

function show(step) {
  Object.keys(STEPS).forEach((id, i) => {
    $(id).hidden = id !== step;
    $('dots').children[i].classList.toggle('on', id === step);
    document.querySelectorAll('.scene img')[i].classList.toggle('on', id === step);
  });
  $('credit').textContent = STEPS[step];
  $('problem').hidden = true;
}

// Returns the answer, or shows what went wrong and returns null
async function ask(path, body) {
  const reply = await fetch(path, body && { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).catch(() => null);
  const answer = await reply?.json().catch(() => null);
  if (reply?.ok) return answer;
  $('problem').textContent = !reply ? "Can't reach the server. Try again in a moment." : typeof answer?.detail === 'string' ? answer.detail : 'Please check what you typed.';
  $('problem').hidden = false;
  return null;
}

function choose(greeting) { $('welcome').textContent = greeting; show('choose'); }

$('start').onsubmit = async (e) => {
  e.preventDefault();
  user = Object.fromEntries(new FormData($('start')));
  const answer = await ask('user', user);
  if (answer) answer.known ? choose('Welcome back') : show('details');
};
$('details').onsubmit = (e) => {
  e.preventDefault();
  Object.assign(user, Object.fromEntries(new FormData($('details'))));
  choose(`Hi ${user.name.split(' ')[0]}`);
};
document.querySelectorAll('[data-back]').forEach((button) => (button.onclick = () => show('start')));

$('film').onclick = async () => {
  $('film').disabled = true;
  const answer = await ask('requests', { ...user, business: company?.link });
  $('film').disabled = false;
  if (!answer) return;
  if (answer.code) sessionStorage.setItem('demo-code', answer.code); // no mail account: the next page shows what the email would say
  else sessionStorage.removeItem('demo-code');
  location.href = 'film.html';
};

// Each company's customers open its own link, such as /?company=dave
async function open() {
  show('start');
  const link = new URLSearchParams(location.search).get('company');
  company = await ask('company' + (link ? `?link=${encodeURIComponent(link)}` : ''));
  if (!company) return;
  sessionStorage.setItem('company', company.link); // so that "Back" on the next pages returns here
  $('company').textContent = company.name;
  document.querySelectorAll('[data-owner]').forEach((el) => (el.textContent = company.owner));
  document.querySelectorAll('[data-call]').forEach((el) => {
    el.textContent = `Call ${company.owner}: ${company.phone}`;
    el.href = `tel:${company.phone.replace(/[^+\d]/g, '')}`;
  });
  $('start').hidden = $('dots').hidden = !company.open;
  $('closed').hidden = company.open;
}
open();
}
