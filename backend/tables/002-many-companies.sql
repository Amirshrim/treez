-- Many tree companies, each with its own rates and its own customers' page, /?company=<link>.
CREATE TABLE businesses (
    link        TEXT PRIMARY KEY,
    owner       TEXT NOT NULL,         -- first name
    email       TEXT NOT NULL UNIQUE,  -- in small letters. The owner signs in with it
    name        TEXT NOT NULL,
    phone       TEXT NOT NULL,
    valid_days  INTEGER NOT NULL,      -- how long a quote stays valid
    tax_percent REAL NOT NULL,
    terms       TEXT NOT NULL,
    crew_hour   INTEGER NOT NULL,      -- the rates, in dollars
    crane       INTEGER NOT NULL,
    stump       INTEGER NOT NULL,
    haul        INTEGER NOT NULL,
    paid_until  REAL NOT NULL DEFAULT 0  -- seconds since 1970. 0: never paid
);

-- A customer's details are kept on each request, so a company sees only what its own customers gave it.
-- The details in "customers" fill the next request. They are empty until the customer types an emailed code.
-- The names differ from those in "customers", because the version before this one asks for a plain "name".
ALTER TABLE requests ADD COLUMN customer_name TEXT;
ALTER TABLE requests ADD COLUMN customer_phone TEXT;
ALTER TABLE requests ADD COLUMN customer_address TEXT;
UPDATE requests SET (customer_name, customer_phone, customer_address) =
    (SELECT name, phone, address FROM customers WHERE customers.id = customer_id);

-- Each company counts its own quotes: 1, 2, 3. One count for all would show a company how busy the others are.
ALTER TABLE requests ADD COLUMN quote_number INTEGER;
UPDATE requests SET quote_number = (SELECT count(*) FROM requests AS earlier WHERE earlier.business = requests.business AND earlier.id <= requests.id);
CREATE UNIQUE INDEX one_quote_number ON requests (business, quote_number);
CREATE INDEX requests_of_customer ON requests (customer_id);
