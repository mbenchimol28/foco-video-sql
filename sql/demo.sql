CREATE TABLE public_video (
    id TEXT PRIMARY KEY,
    title TEXT,
    channel TEXT,
    category TEXT,
    published TEXT,
    views INTEGER CHECK (views >= 0),
    likes INTEGER CHECK (likes >= 0),
    comments INTEGER CHECK (comments >= 0),
    duration_seconds INTEGER CHECK (duration_seconds >= 0)
) STRICT;
CREATE INDEX public_video_category ON public_video(category);
CREATE INDEX public_video_published ON public_video(published);
CREATE VIEW engagement_by_category AS
SELECT coalesce(category, 'Categoria indisponível') AS label,
       count(*) AS videos,
       sum(views) AS views,
       sum(likes) AS likes,
       sum(comments) AS comments,
       100.0 * sum(CASE WHEN likes IS NOT NULL AND views > 0 THEN likes END)
       / nullif(sum(CASE WHEN likes IS NOT NULL AND views > 0 THEN views END), 0) AS pct_likes
FROM public_video GROUP BY label;
