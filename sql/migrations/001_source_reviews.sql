BEGIN;

ALTER TABLE reviews
    ALTER COLUMN user_id DROP NOT NULL;

ALTER TABLE reviews
    ADD COLUMN source_name VARCHAR(64),
    ADD COLUMN source_url TEXT,
    ADD COLUMN source_key VARCHAR(64);

ALTER TABLE reviews
    ADD CONSTRAINT ck_reviews_owner_or_source
    CHECK (
        (
            user_id IS NOT NULL
            AND source_name IS NULL
            AND source_url IS NULL
            AND source_key IS NULL
        )
        OR
        (
            user_id IS NULL
            AND source_name IS NOT NULL
            AND length(trim(source_name)) > 0
            AND source_url IS NOT NULL
            AND source_key ~ '^[0-9a-f]{64}$'
        )
    );

CREATE UNIQUE INDEX uq_reviews_source_key
    ON reviews (source_key)
    WHERE source_key IS NOT NULL;

COMMIT;