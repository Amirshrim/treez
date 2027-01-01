// A customer's list: every request they sent, to any company, and the quotes that came back.
{
const page = document.getElementById('page');
// Makes an element. Text is always set as text, because people typed it
function make(tag, text, parent, more = {}) {
  const el = Object.assign(document.createElement(tag), more);
  if (text) el.textContent = text;
  parent.append(el);
  return el;
}
const TEXT = {
  open: (owner) => `Not sent yet. ${owner} is waiting to see the tree.`,
  sent: (owner) => `${owner} is checking it. The quote comes by email, and shows up here.`,
  quote: (owner) => `${owner} sent you a quote.`,
};

function draw(requests) {
  page.replaceChildren(); page.className = '';
  make('h1', 'My requests', page);
  if (!requests.length) make('p', 'Nothing here yet. Open a tree company’s page and ask for a quote.', make('div', '', page, { className: 'panel white' }));
  for (const one of requests) {
    const card = make('div', '', page, { className: one.state === 'quote' ? 'panel' : 'panel white' }), { name, owner, phone } = one.company;
    const day = new Date(one.created_at * 1000).toLocaleDateString('en-US', { month: 'long', day: 'numeric' });
    const about = make('div', '', card);
    make('h2', name, about);
    make('p', [day, one.address].filter(Boolean).join(' · '), about, { className: 'small' });
    if (one.price) make('strong', `$${one.price.toLocaleString('en-US')}${one.taxed ? ' + tax' : ''}`, card);
    make('p', TEXT[one.state](owner), card);
    if (one.state === 'open') make('a', 'Film the tree', card, { className: 'go', href: `film.html#${one.code}` });
    if (one.state === 'quote') make('a', 'Open the quote', card, { className: 'go', href: `my/requests/${one.id}/quote.pdf` });
    make('a', `Call ${owner}: ${phone}`, card, { className: 'quiet', href: `tel:${phone.replace(/[^+\d]/g, '')}` });
  }
}

async function open() {
  const reply = await fetch('my/requests').catch(() => null);
  if (reply?.ok) { draw(await reply.json()); return; }
  signIn(page, 'my', {
    title: 'See my requests', text: 'Every quote you asked for, from any tree company. We email you a code.', field: 'Your email',
    who: 'a customer here', links: [['Back', sessionStorage.getItem('company') ? `./?company=${sessionStorage.getItem('company')}` : './']],
  }, open);
}
open();
}
