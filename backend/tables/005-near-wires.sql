-- 1: wires came up in a film. Only for the customer's safety: then she isn't asked to walk and measure the height.
ALTER TABLE requests ADD COLUMN near_wires INTEGER NOT NULL DEFAULT 0;
