BEGIN;

ALTER TABLE reviews DROP CONSTRAINT ck_reviews_owner_or_source;

ALTER TABLE reviews ADD CONSTRAINT ck_reviews_owner_or_source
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
        AND source_key IS NOT NULL
        AND source_key ~ '^[0-9a-f]{64}$'
    )
);

COMMIT;
