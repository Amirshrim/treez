// The sign-in form of the owner's page and of the customer's list: an email, then the code that came to it.
// at: "owner" or "my", the start of the backend's addresses. done() runs after a good code
function signIn(page, at, { title, text, field, who, links }, done) {
  const make = (tag, content, parent, more = {}) => {
    const el = Object.assign(document.createElement(tag), more);
    if (content) el.textContent = content;
    parent.append(el);
    return el;
  };
  page.replaceChildren(); page.className = 'signin';
  const form = make('form', '', make('div', '', page, { className: 'panel' }));
  const head = make('h1', title, form), hint = make('p', text, form);
  const label = make('label', field, form, { className: 'field' });
  const input = make('input', '', label, { type: 'email', required: true, autocomplete: 'email' });
  const go = make('button', 'Send me a code', form, { className: 'go' });
  for (const [words, href] of links) make('a', words, form, { className: 'quiet', href });
  let waiting = false; // true once the code is on its way
  form.onsubmit = async (e) => {
    e.preventDefault();
    go.disabled = true;
    const body = JSON.stringify(waiting ? { code: input.value } : { email: input.value });
    const reply = await fetch(`${at}/${waiting ? 'login' : 'code'}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body }).catch(() => null);
    const answer = await reply?.json().catch(() => null);
    go.disabled = false;
    if (!reply?.ok) { hint.textContent = typeof answer?.detail === 'string' ? answer.detail : "That didn't work. Try again."; return; }
    if (waiting) { done(); return; }
    waiting = true;
    head.textContent = 'Enter your code';
    hint.textContent = answer.real_mail ? `If this email belongs to ${who}, the code is in your inbox.` : 'This demo has no mail account, so the code is printed where treez was started.';
    label.firstChild.textContent = 'Code'; go.textContent = 'Sign in';
    Object.assign(input, { type: 'text', value: '', maxLength: 6, autocomplete: 'one-time-code' });
    input.setAttribute('autocapitalize', 'characters'); input.focus();
  };
}
