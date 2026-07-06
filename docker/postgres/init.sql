-- Runs once when the postgres volume is first created.
-- A dedicated `police` schema is created here to keep police data separated
-- from hotel data even within a single database (see docs/security.md).
CREATE SCHEMA IF NOT EXISTS police;
