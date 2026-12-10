BEGIN;

CREATE TABLE users (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username        VARCHAR(32) NOT NULL,
    password_hash   VARCHAR(255) NOT NULL,
    nickname        VARCHAR(64) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_users_username_format
        CHECK (username ~ '^[A-Za-z0-9_.-]{3,32}$'),
    CONSTRAINT ck_users_nickname_nonempty
        CHECK (length(trim(nickname)) > 0)
);

CREATE UNIQUE INDEX uq_users_username_lower ON users (lower(username));

CREATE TABLE works (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kind                VARCHAR(10) NOT NULL,
    title               VARCHAR(255) NOT NULL,
    original_title      VARCHAR(255),
    release_date        DATE,
    release_year        SMALLINT,
    summary             TEXT,
    cover_url           TEXT,
    douban_url          TEXT,
    source_rating       NUMERIC(3,1),
    source_rating_count INTEGER,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_works_kind CHECK (kind IN ('movie', 'book')),
    CONSTRAINT ck_works_title_nonempty CHECK (length(trim(title)) > 0),
    CONSTRAINT ck_works_year CHECK (
        release_year IS NULL OR release_year BETWEEN 1800 AND 2200
    ),
    CONSTRAINT ck_works_source_rating CHECK (
        source_rating IS NULL OR source_rating BETWEEN 0 AND 10
    ),
    CONSTRAINT ck_works_source_rating_count CHECK (
        source_rating_count IS NULL OR source_rating_count >= 0
    )
);

CREATE UNIQUE INDEX uq_works_douban_url
    ON works (douban_url)
    WHERE douban_url IS NOT NULL;
CREATE INDEX ix_works_title_lower ON works (lower(title));
CREATE INDEX ix_works_kind_release_year ON works (kind, release_year);

CREATE TABLE tags (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        VARCHAR(64) NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_tags_name_nonempty CHECK (length(trim(name)) > 0)
);

CREATE UNIQUE INDEX uq_tags_name_lower ON tags (lower(name));

CREATE TABLE work_tags (
    work_id BIGINT NOT NULL REFERENCES works(id) ON DELETE CASCADE,
    tag_id  BIGINT NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (work_id, tag_id)
);
CREATE INDEX ix_work_tags_tag_work ON work_tags (tag_id, work_id);

CREATE TABLE work_credits (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    work_id     BIGINT NOT NULL REFERENCES works(id) ON DELETE CASCADE,
    person_name VARCHAR(128) NOT NULL,
    role        VARCHAR(16) NOT NULL,
    sort_order  SMALLINT NOT NULL DEFAULT 0,
    CONSTRAINT ck_work_credits_role
        CHECK (role IN ('director', 'author', 'actor', 'translator', 'other')),
    CONSTRAINT ck_work_credits_name_nonempty
        CHECK (length(trim(person_name)) > 0),
    CONSTRAINT uq_work_credits_person_role
        UNIQUE (work_id, person_name, role)
);
CREATE INDEX ix_work_credits_work_role ON work_credits (work_id, role);

CREATE TABLE work_statuses (
    user_id     BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    work_id     BIGINT NOT NULL REFERENCES works(id) ON DELETE CASCADE,
    status      VARCHAR(16) NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, work_id),
    CONSTRAINT ck_work_statuses_status
        CHECK (status IN ('wish', 'in_progress', 'done', 'dropped'))
);
CREATE INDEX ix_work_statuses_work_status ON work_statuses (work_id, status);

CREATE TABLE ratings (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id     BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    work_id     BIGINT NOT NULL REFERENCES works(id) ON DELETE CASCADE,
    score       SMALLINT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_ratings_user_work UNIQUE (user_id, work_id),
    CONSTRAINT ck_ratings_score CHECK (score BETWEEN 1 AND 5)
);
CREATE INDEX ix_ratings_work_score ON ratings (work_id, score);
CREATE INDEX ix_ratings_user_updated ON ratings (user_id, updated_at DESC);

CREATE TABLE reviews (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id     BIGINT REFERENCES users(id) ON DELETE CASCADE,
    work_id     BIGINT NOT NULL REFERENCES works(id) ON DELETE CASCADE,
    content     VARCHAR(1000) NOT NULL,
    source_name VARCHAR(64),
    source_url  TEXT,
    source_key  VARCHAR(64),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_reviews_user_work UNIQUE (user_id, work_id),
    CONSTRAINT ck_reviews_content_nonempty
        CHECK (length(trim(content)) BETWEEN 1 AND 1000),
    CONSTRAINT ck_reviews_owner_or_source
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
        )
);
CREATE INDEX ix_reviews_work_created ON reviews (work_id, created_at DESC);
CREATE INDEX ix_reviews_user_created ON reviews (user_id, created_at DESC);
CREATE UNIQUE INDEX uq_reviews_source_key
    ON reviews (source_key)
    WHERE source_key IS NOT NULL;

CREATE TABLE lists (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id     BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name        VARCHAR(100) NOT NULL,
    description VARCHAR(1000),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_lists_name_nonempty CHECK (length(trim(name)) > 0),
    CONSTRAINT uq_lists_user_name UNIQUE (user_id, name)
);
CREATE INDEX ix_lists_user_created ON lists (user_id, created_at DESC);

CREATE TABLE list_items (
    list_id         BIGINT NOT NULL REFERENCES lists(id) ON DELETE CASCADE,
    work_id         BIGINT NOT NULL REFERENCES works(id) ON DELETE CASCADE,
    recommendation  VARCHAR(500),
    position        INTEGER NOT NULL DEFAULT 0,
    added_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (list_id, work_id),
    CONSTRAINT ck_list_items_position CHECK (position >= 0)
);
CREATE INDEX ix_list_items_work ON list_items (work_id);

CREATE TABLE review_likes (
    user_id     BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    review_id   BIGINT NOT NULL REFERENCES reviews(id) ON DELETE CASCADE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, review_id)
);
CREATE INDEX ix_review_likes_review ON review_likes (review_id);

CREATE TABLE user_follows (
    follower_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    followed_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (follower_id, followed_id),
    CONSTRAINT ck_user_follows_not_self CHECK (follower_id <> followed_id)
);
CREATE INDEX ix_user_follows_followed ON user_follows (followed_id, follower_id);

CREATE VIEW work_rating_stats AS
SELECT
    w.id AS work_id,
    COUNT(r.id)::BIGINT AS rating_count,
    ROUND(AVG(r.score)::NUMERIC, 2) AS average_score,
    COUNT(r.id) FILTER (WHERE r.score = 1)::BIGINT AS score_1_count,
    COUNT(r.id) FILTER (WHERE r.score = 2)::BIGINT AS score_2_count,
    COUNT(r.id) FILTER (WHERE r.score = 3)::BIGINT AS score_3_count,
    COUNT(r.id) FILTER (WHERE r.score = 4)::BIGINT AS score_4_count,
    COUNT(r.id) FILTER (WHERE r.score = 5)::BIGINT AS score_5_count
FROM works AS w
LEFT JOIN ratings AS r ON r.work_id = w.id
GROUP BY w.id;

COMMENT ON VIEW work_rating_stats IS
    'Live aggregates of user ratings; source ratings are stored separately.';

COMMIT;
