-- The codes we emailed and the logins in browsers, so a restart logs nobody out.
CREATE TABLE logins (
    secret  TEXT PRIMARY KEY,  -- the code, or what the browser keeps in its cookie
    kind    TEXT NOT NULL,     -- "owner code" is a code that waits to be typed, "owner" is a login
    who     TEXT NOT NULL,     -- JSON: what it opens, such as a company's link
    expires REAL NOT NULL      -- seconds since 1970
);

-- One row for each use of something limited, such as typing a code. The limits are in limits.py.
CREATE TABLE uses (
    what TEXT NOT NULL,
    who  TEXT NOT NULL,        -- a visitor, an email or a company
    at   REAL NOT NULL         -- seconds since 1970
);
CREATE INDEX uses_by_who ON uses (what, who, at);

-- The pictures from the films. They are heavy, so they wait here until the page shows them.
CREATE TABLE pictures (
    request_id INTEGER NOT NULL REFERENCES requests (id),
    item       TEXT NOT NULL,  -- what it shows, such as "trunk"
    picture    TEXT NOT NULL,  -- as the phone sent it: "data:image/jpeg;base64,..."
    PRIMARY KEY (request_id, item)
);
