PRAGMA foreign_keys = ON;

CREATE TABLE channel (
    id TEXT PRIMARY KEY,
    title TEXT
) STRICT;

CREATE TABLE video (
    id TEXT PRIMARY KEY CHECK (length(id) = 11),
    title TEXT,
    channel_id TEXT REFERENCES channel(id),
    published_utc TEXT,
    duration_ms INTEGER CHECK (duration_ms >= 0),
    visibility TEXT,
    category TEXT,
    owned INTEGER NOT NULL DEFAULT 0 CHECK (owned IN (0, 1))
) STRICT;

CREATE TABLE activity (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('watch', 'search')),
    status TEXT NOT NULL CHECK (status IN ('valid', 'ads', 'invalid', 'excluded')),
    date_local TEXT,
    hour_local INTEGER CHECK (hour_local BETWEEN 0 AND 23),
    at_utc TEXT,
    video_id TEXT REFERENCES video(id),
    channel_id TEXT REFERENCES channel(id),
    title TEXT
) STRICT;

CREATE INDEX activity_kind_date ON activity(kind, status, date_local);
CREATE INDEX activity_video ON activity(video_id);

CREATE TABLE subscription (channel_id TEXT PRIMARY KEY REFERENCES channel(id)) STRICT;
CREATE TABLE playlist (id TEXT PRIMARY KEY, title TEXT, visibility TEXT) STRICT;
CREATE TABLE playlist_member (
    id INTEGER PRIMARY KEY,
    playlist_id TEXT REFERENCES playlist(id),
    video_id TEXT REFERENCES video(id),
    at_utc TEXT,
    source_row INTEGER NOT NULL
) STRICT;
CREATE INDEX playlist_membership ON playlist_member(playlist_id, video_id);

CREATE TABLE interaction (
    kind TEXT NOT NULL CHECK (kind IN ('comment', 'chat')),
    id TEXT NOT NULL,
    video_id TEXT REFERENCES video(id),
    at_utc TEXT,
    date_local TEXT,
    PRIMARY KEY (kind, id)
) STRICT;

CREATE TABLE media (id INTEGER PRIMARY KEY, bytes INTEGER NOT NULL CHECK (bytes >= 0)) STRICT;

CREATE VIEW organic_activity AS
SELECT * FROM activity WHERE status = 'valid';

CREATE VIEW weekly_activity AS
SELECT date(date_local, 'weekday 0', '-6 days') AS week, kind, count(*) AS events
FROM organic_activity
GROUP BY week, kind;

CREATE VIEW watched_videos AS
SELECT video_id, coalesce(v.title, 'Vídeo sem título') AS title, count(*) AS events
FROM organic_activity a JOIN video v ON v.id = a.video_id
WHERE a.kind = 'watch'
GROUP BY video_id;
