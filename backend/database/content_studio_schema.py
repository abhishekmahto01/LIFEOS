"""
LifeOS — Content Studio schema.

studio_series: a daily series the user runs (e.g. Bhagavad Gita, verse by verse) and
               a pointer to the next verse to produce.
studio_videos: one generated short video per (series, chapter, verse), from script
               through render, review, approval and publishing.
"""


def create_content_studio_schema(conn):
    cur = conn.cursor()
    try:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS studio_series (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES user_master(user_id) ON DELETE CASCADE,
                slug VARCHAR(50) NOT NULL,
                title VARCHAR(255) NOT NULL,
                language VARCHAR(10) NOT NULL DEFAULT 'hi',
                next_chapter INTEGER NOT NULL DEFAULT 1,
                next_verse INTEGER NOT NULL DEFAULT 1,
                is_active BOOLEAN NOT NULL DEFAULT TRUE,
                daily_auto BOOLEAN NOT NULL DEFAULT TRUE,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT uq_studio_series_user_slug UNIQUE (user_id, slug)
            );
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS studio_videos (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES user_master(user_id) ON DELETE CASCADE,
                series_id INTEGER NOT NULL REFERENCES studio_series(id) ON DELETE CASCADE,
                chapter INTEGER NOT NULL,
                verse INTEGER NOT NULL,
                status VARCHAR(30) NOT NULL DEFAULT 'QUEUED',
                sanskrit TEXT,
                speaker VARCHAR(100),
                script JSONB,
                title TEXT,
                description TEXT,
                hashtags TEXT,
                video_filename VARCHAR(255),
                duration_seconds NUMERIC(8, 2),
                image_credits JSONB DEFAULT '[]'::jsonb,
                input_tokens INTEGER DEFAULT 0,
                output_tokens INTEGER DEFAULT 0,
                cost_usd NUMERIC(10, 4) DEFAULT 0,
                error_message TEXT,
                content_id INTEGER REFERENCES social_content(id) ON DELETE SET NULL,
                publish_targets JSONB,
                publish_result JSONB,
                approved_at TIMESTAMP WITH TIME ZONE,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT uq_studio_video_verse UNIQUE (series_id, chapter, verse)
            );
        """)

        cur.execute("""
            DO $$
            BEGIN
                IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_studio_video_status') THEN
                    ALTER TABLE studio_videos
                    ADD CONSTRAINT chk_studio_video_status CHECK (status IN (
                        'QUEUED', 'SCRIPTING', 'RENDERING', 'READY', 'APPROVED',
                        'PUBLISHING', 'PUBLISHED', 'REJECTED', 'FAILED'
                    ));
                END IF;
            END $$;
        """)

        # Added with the verification agent.
        cur.execute("ALTER TABLE studio_videos ADD COLUMN IF NOT EXISTS verification JSONB;")

        cur.execute("CREATE INDEX IF NOT EXISTS idx_studio_videos_user ON studio_videos(user_id, created_at DESC);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_studio_videos_status ON studio_videos(status);")
    finally:
        cur.close()
