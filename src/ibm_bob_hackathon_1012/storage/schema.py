"""
DuckDB table definitions — run once via init_db() at startup.
Owner: Rohit
"""

DDL = """
CREATE TABLE IF NOT EXISTS articles (
    id           VARCHAR PRIMARY KEY,
    source       VARCHAR NOT NULL,       -- 'arxiv' | 'newsapi' | 'hackernews'
    title        VARCHAR NOT NULL,
    url          VARCHAR NOT NULL UNIQUE,
    published_at TIMESTAMP NOT NULL,
    fetched_at   TIMESTAMP NOT NULL,
    raw_text     VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS article_insights (
    article_id  VARCHAR PRIMARY KEY REFERENCES articles(id),
    domain      VARCHAR NOT NULL DEFAULT 'other',     -- DomainLabel value
    subdomain   VARCHAR NOT NULL DEFAULT 'other',     -- SubDomainLabel value
    sentiment   DOUBLE NOT NULL,                      -- -1.0 to +1.0
    summary     VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS article_topics (
    article_id  VARCHAR NOT NULL REFERENCES articles(id),
    topic       VARCHAR NOT NULL,        -- TopicLabel value
    PRIMARY KEY (article_id, topic)
);

CREATE TABLE IF NOT EXISTS mentions (
    id          VARCHAR PRIMARY KEY,
    article_id  VARCHAR NOT NULL REFERENCES articles(id),
    entity      VARCHAR NOT NULL,
    entity_type VARCHAR NOT NULL         -- 'FRAMEWORK' | 'ORGANISATION' | 'RESEARCHER' | 'CONCEPT'
);

CREATE TABLE IF NOT EXISTS metrics (
    id          VARCHAR PRIMARY KEY,
    article_id  VARCHAR NOT NULL REFERENCES articles(id),
    metric_name VARCHAR NOT NULL,
    value       DOUBLE NOT NULL,
    unit        VARCHAR NOT NULL
);
"""
