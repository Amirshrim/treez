-- One row per customer. The email tells us if we already know them.
CREATE TABLE IF NOT EXISTS customers (
    id      INTEGER PRIMARY KEY,
    email   TEXT NOT NULL UNIQUE,      -- in small letters
    name    TEXT NOT NULL,
    phone   TEXT NOT NULL,
    address TEXT NOT NULL
);

-- One row per quote request, from the landing page to the quote.
CREATE TABLE IF NOT EXISTS requests (
    id             INTEGER PRIMARY KEY,
    customer_id    INTEGER NOT NULL REFERENCES customers (id),
    created_at     REAL NOT NULL,             -- seconds since 1970
    business       TEXT NOT NULL,             -- the company's link in businesses.json
    code           TEXT NOT NULL UNIQUE,      -- the invitation code we emailed

    visit          INTEGER NOT NULL DEFAULT 0, -- 1 when the company films at the customer's house

    -- From the film
    found          TEXT NOT NULL DEFAULT '{}',  -- JSON: item -> answer, state, note, picture, second in the video
    score          INTEGER NOT NULL DEFAULT 0,  -- out of 100
    video          TEXT,                        -- file name in data/videos
    sent_at        REAL,                        -- when the customer sent it to the owner

    -- From the owner
    answers        TEXT NOT NULL DEFAULT '{}',  -- JSON: item -> answer, after his corrections
    utility_called INTEGER NOT NULL DEFAULT 0,
    price          INTEGER,                     -- empty until he approves
    pdf            BLOB                         -- the quote we emailed
);

-- Every email. "delivered" is 0 when no mail account is set, so the email was only kept here.
CREATE TABLE IF NOT EXISTS emails (
    id        INTEGER PRIMARY KEY,
    sent_at   REAL NOT NULL,
    recipient TEXT NOT NULL,
    subject   TEXT NOT NULL,
    body      TEXT NOT NULL,
    delivered INTEGER NOT NULL
);
