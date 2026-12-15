ALTER TABLE app_users
    ADD COLUMN IF NOT EXISTS username TEXT,
    ADD COLUMN IF NOT EXISTS password_hash TEXT;

ALTER TABLE app_users
    ALTER COLUMN google_sub DROP NOT NULL,
    ALTER COLUMN email DROP NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS app_users_username_unique_idx
    ON app_users (LOWER(username))
    WHERE username IS NOT NULL;
