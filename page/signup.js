// A tree company signs up: details, rates, a code from its email, and its link for customers. The payment is a test.
// A signed-in company opens signup.html#pay to pay again, and signup.html#rates to change its rates.
{
const $ = (id) => document.getElementById(id);
const STEPS = ['company', 'rates', 'code', 'pay', 'done'];
const typed = (form) => Object.fromEntries(new FormData($(form)));
let signedIn = false; // true when an existing company changes its rates

function show(step) {
  for (const id of STEPS) $(id).hidden = id !== step;
  $('problem').hidden = true;
  scrollTo(0, 0);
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

// Runs the work with the button off, so a double tap doesn't do it twice
async function once(button, work) {
  button.disabled = true;
  await work();
  button.disabled = false;
}
function onSubmit(form, work) {
  $(form).onsubmit = (e) => { e.preventDefault(); once(e.submitter, work); };
}

// ---------- Details, rates and the code ----------
onSubmit('company', () => show('rates'));
$('leave-rates').onclick = () => { if (signedIn) location.href = 'owner.html'; else show('company'); };
$('change').onclick = () => show('company');

onSubmit('rates', async () => {
  const { tax_percent, ...rates } = typed('rates');
  if (signedIn) {
    if (await ask('rates', { tax_percent, rates })) location.href = 'owner.html';
    return;
  }
  const company = typed('company');
  const answer = await ask('signup', { ...company, tax_percent, rates });
  if (!answer) return;
  $('code').reset();
  if (answer.real_mail) $('sent').textContent = `We emailed it to ${company.email}. It works for 10 minutes.`;
  else if (answer.code) $('sent').textContent = `This demo has no mail account. The email would say: ${answer.code}`;
  else $('sent').textContent = 'This email already has a company here. Its code is printed where treez was started.';
  show('code');
});

onSubmit('code', async () => {
  const payment = await ask('signup/confirm', typed('code'));
  if (!payment) return;
  history.replaceState(null, '', '#pay'); // a reload continues from here
  drawPayment(payment);
});

// ---------- The link for customers, or the payment when the days are ending ----------
function drawPayment(payment) {
  const day = new Date(payment.paid_until * 1000).toLocaleDateString('en-US', { dateStyle: 'long' });
  $('price').textContent = `$${payment.price} for ${payment.days} days`;
  $('offer').textContent = payment.open
    ? `${payment.name} is open until ${day}. Paying now adds ${payment.days} days.`
    : `When you pay, customers can send films to ${payment.name}.`;
  $('pay-now').textContent = `Pay $${payment.price} (test)`;
  $('link').textContent = `${location.origin}/?company=${payment.link}`;
  $('until').textContent = `Open until ${day}. Another ${payment.days} days cost $${payment.price}, and nothing renews by itself.`;
  show(payment.can_pay ? 'pay' : 'done');
}
$('pay-now').onclick = () => once($('pay-now'), async () => {
  const payment = await ask('payment', {});
  if (payment) drawPayment(payment);
});
$('copy').onclick = async () => {
  const copied = await navigator.clipboard?.writeText($('link').textContent).then(() => true, () => false);
  $('copy').textContent = copied ? 'Copied' : 'Press and hold the link to copy it';
};

async function open() {
  if (!location.hash) {
    show('company');
    const { free_days, price, days } = (await ask('signup')) || {};
    $('cost').hidden = !price;
    $('cost').textContent = (free_days ? `Free for ${free_days} days, without a card. Then ` : '') + `$${price} for ${days} days.`;
    return;
  }
  const answer = await ask(location.hash === '#rates' ? 'rates' : 'payment');
  if (!answer) { location.href = 'owner.html'; return; } // not signed in any more
  if (location.hash !== '#rates') { drawPayment(answer); return; }
  signedIn = true;
  for (const [name, value] of Object.entries({ ...answer.rates, tax_percent: answer.tax_percent })) $('rates').elements[name].value = value;
  $('rates-step').hidden = true;
  $('save-rates').textContent = 'Save';
  show('rates');
}
open();
}
