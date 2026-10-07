-- ============================================================
-- HỆ THỐNG PHÂN TÍCH CV & GỢI Ý NGHỀ NGHIỆP BẰNG AI
-- Data Model - BERT (768 dims, FLOAT[]) + ESCO
-- PostgreSQL 14+
-- ============================================================
-- Chạy: psql -U <user> -d <db> -f init_db.sql
-- ============================================================


-- ============================================================
-- PHẦN 0: EXTENSIONS
-- ============================================================

CREATE EXTENSION IF NOT EXISTS pg_trgm;


-- ============================================================
-- PHẦN 1: CÁC BẢNG CƠ SỞ (CORE)
-- ============================================================

-- ------------------------------------------------------------
-- 1. ROLES
-- ------------------------------------------------------------
CREATE TABLE roles (
    id VARCHAR(100) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    description TEXT,

    CONSTRAINT chk_roles_name_not_empty 
        CHECK (LENGTH(TRIM(name)) > 0)
);


-- ------------------------------------------------------------
-- 2. CAREERS (ESCO Occupations)
-- ------------------------------------------------------------
CREATE TABLE careers (
    id VARCHAR(100) PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    esco_code VARCHAR(50),
    isco_group VARCHAR(50),
    esco_occupation_uri TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_careers_title_not_empty 
        CHECK (LENGTH(TRIM(title)) > 0)
);


-- ------------------------------------------------------------
-- 3. SKILLS (ESCO Skills)
-- ------------------------------------------------------------
CREATE TABLE skills (
    id VARCHAR(100) PRIMARY KEY,
    name VARCHAR(500) NOT NULL,
    category VARCHAR(100),
    skill_type VARCHAR(100),
    reuse_level VARCHAR(100),
    definition TEXT,
    description TEXT,
    esco_skill_uri TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_skills_name_not_empty 
        CHECK (LENGTH(TRIM(name)) > 0)
);


-- ------------------------------------------------------------
-- 4. USERS
-- ------------------------------------------------------------
CREATE TABLE users (
    id VARCHAR(100) PRIMARY KEY,
    role_id VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'ACTIVE',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_users_role 
        FOREIGN KEY (role_id) REFERENCES roles(id),

    CONSTRAINT chk_users_email_format
        CHECK (email ~* '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$'),

    CONSTRAINT chk_users_status
        CHECK (status IN ('ACTIVE', 'INACTIVE', 'BANNED', 'PENDING')),

    CONSTRAINT chk_users_password_not_empty
        CHECK (LENGTH(TRIM(password_hash)) > 0)
);


-- ------------------------------------------------------------
-- 5. USER_PROFILES
-- ------------------------------------------------------------
CREATE TABLE user_profiles (
    id VARCHAR(100) PRIMARY KEY,
    user_id VARCHAR(100) NOT NULL,
    full_name VARCHAR(255),
    phone VARCHAR(30),
    education_level VARCHAR(100),
    years_experience INTEGER,
    target_career_id VARCHAR(100),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_user_profiles_user 
        FOREIGN KEY (user_id) REFERENCES users(id),
    CONSTRAINT fk_user_profiles_career 
        FOREIGN KEY (target_career_id) REFERENCES careers(id),

    CONSTRAINT chk_user_profiles_years_experience
        CHECK (years_experience IS NULL OR years_experience >= 0),

    CONSTRAINT chk_user_profiles_education_level
        CHECK (education_level IS NULL OR education_level IN
            ('HIGH_SCHOOL', 'BACHELOR', 'MASTER', 'PHD', 'OTHER')),

    CONSTRAINT chk_user_profiles_phone_format
        CHECK (phone IS NULL OR phone ~ '^[0-9+\-\s()]{8,30}$')
);


-- ------------------------------------------------------------
-- 6. CVS
-- ------------------------------------------------------------
CREATE TABLE cvs (
    id VARCHAR(100) PRIMARY KEY,
    user_id VARCHAR(100) NOT NULL,
    file_url TEXT NOT NULL,
    file_type VARCHAR(10) NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    file_hash VARCHAR(64),
    uploaded_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMP,

    CONSTRAINT fk_cvs_user 
        FOREIGN KEY (user_id) REFERENCES users(id),

    CONSTRAINT chk_cvs_file_type 
        CHECK (file_type IN ('PDF', 'DOCX', 'DOC')),

    CONSTRAINT chk_cvs_version 
        CHECK (version >= 1),

    CONSTRAINT chk_cvs_file_url_not_empty
        CHECK (LENGTH(TRIM(file_url)) > 0)
);


-- ------------------------------------------------------------
-- 7. CV_ANALYSES
-- ------------------------------------------------------------
CREATE TABLE cv_analyses (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    cv_id VARCHAR(100) NOT NULL,
    task_id VARCHAR(100) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'PENDING',
    extracted_data JSONB,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_cv_analyses_cv 
        FOREIGN KEY (cv_id) REFERENCES cvs(id),

    CONSTRAINT chk_cv_analyses_status
        CHECK (status IN ('PENDING', 'PARSING', 'MATCHING', 
                          'ANALYZING_GAP', 'COMPLETED', 'FAILED')),

    CONSTRAINT chk_cv_analyses_task_id_not_empty
        CHECK (LENGTH(TRIM(task_id)) > 0)
);


-- ------------------------------------------------------------
-- 8. CAREER_SKILLS (N-N giữa careers và skills)
-- ------------------------------------------------------------
CREATE TABLE career_skills (
    id VARCHAR(100) PRIMARY KEY,
    career_id VARCHAR(100) NOT NULL,
    skill_id VARCHAR(100) NOT NULL,
    relation_type VARCHAR(20),
    skill_type VARCHAR(100),
    occupation_label TEXT,
    skill_label TEXT,
    importance DOUBLE PRECISION,
    required_level VARCHAR(50),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_career_skills_career 
        FOREIGN KEY (career_id) REFERENCES careers(id),
    CONSTRAINT fk_career_skills_skill 
        FOREIGN KEY (skill_id) REFERENCES skills(id),

    CONSTRAINT uq_career_skills_pair 
        UNIQUE (career_id, skill_id),

    CONSTRAINT chk_career_skills_relation_type
        CHECK (relation_type IS NULL OR relation_type IN 
            ('ESSENTIAL', 'OPTIONAL', 'RELATED')),

    CONSTRAINT chk_career_skills_importance
        CHECK (importance IS NULL OR (importance >= 0 AND importance <= 1)),

    CONSTRAINT chk_career_skills_required_level
        CHECK (required_level IS NULL OR required_level IN
            ('BEGINNER', 'INTERMEDIATE', 'ADVANCED', 'EXPERT'))
);


-- ------------------------------------------------------------
-- 9. USER_SKILLS (Skill của user trích xuất từ CV)
-- ------------------------------------------------------------
CREATE TABLE user_skills (
    id VARCHAR(100) PRIMARY KEY,
    user_id VARCHAR(100) NOT NULL,
    skill_id VARCHAR(100) NOT NULL,
    cv_analysis_id BIGINT NOT NULL,
    proficiency VARCHAR(50),
    source VARCHAR(50),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_user_skills_logical_key
        UNIQUE (user_id, skill_id, cv_analysis_id),

    CONSTRAINT fk_user_skills_user 
        FOREIGN KEY (user_id) REFERENCES users(id),
    CONSTRAINT fk_user_skills_skill 
        FOREIGN KEY (skill_id) REFERENCES skills(id),
    CONSTRAINT fk_user_skills_cv_analysis 
        FOREIGN KEY (cv_analysis_id) REFERENCES cv_analyses(id),

    CONSTRAINT chk_user_skills_proficiency
        CHECK (proficiency IS NULL OR proficiency IN
            ('BEGINNER', 'INTERMEDIATE', 'ADVANCED', 'EXPERT')),

    CONSTRAINT chk_user_skills_source
        CHECK (source IS NULL OR source IN 
            ('CV_EXTRACTION', 'MANUAL', 'ASSESSMENT'))
);


-- ------------------------------------------------------------
-- 10. CAREER_RECOMMENDATIONS
-- ------------------------------------------------------------
CREATE TABLE career_recommendations (
    id VARCHAR(100) PRIMARY KEY,
    cv_analysis_id BIGINT NOT NULL,
    career_id VARCHAR(100) NOT NULL,
    matching_score DOUBLE PRECISION,
    rank INTEGER,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_career_recommendations_logical_key
        UNIQUE (cv_analysis_id, career_id),

    CONSTRAINT fk_career_recommendations_cv_analysis 
        FOREIGN KEY (cv_analysis_id) REFERENCES cv_analyses(id),
    CONSTRAINT fk_career_recommendations_career 
        FOREIGN KEY (career_id) REFERENCES careers(id),

    CONSTRAINT chk_career_recs_matching_score
        CHECK (matching_score IS NULL OR 
               (matching_score >= 0 AND matching_score <= 1)),

    CONSTRAINT chk_career_recs_rank
        CHECK (rank IS NULL OR rank >= 1)
);


-- ------------------------------------------------------------
-- 11. SKILL_GAPS
-- ------------------------------------------------------------
CREATE TABLE skill_gaps (
    id VARCHAR(100) PRIMARY KEY,
    recommendation_id VARCHAR(100) NOT NULL,
    skill_id VARCHAR(100) NOT NULL,
    current_level VARCHAR(50),
    required_level VARCHAR(50),
    priority INTEGER,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_skill_gaps_logical_key
        UNIQUE (recommendation_id, skill_id),

    CONSTRAINT fk_skill_gaps_recommendation 
        FOREIGN KEY (recommendation_id) REFERENCES career_recommendations(id),
    CONSTRAINT fk_skill_gaps_skill 
        FOREIGN KEY (skill_id) REFERENCES skills(id),

    CONSTRAINT chk_skill_gaps_current_level
        CHECK (current_level IS NULL OR current_level IN
            ('BEGINNER', 'INTERMEDIATE', 'ADVANCED', 'EXPERT')),

    CONSTRAINT chk_skill_gaps_required_level
        CHECK (required_level IS NULL OR required_level IN
            ('BEGINNER', 'INTERMEDIATE', 'ADVANCED', 'EXPERT')),

    CONSTRAINT chk_skill_gaps_priority
        CHECK (priority IS NULL OR priority >= 0)
);


-- ------------------------------------------------------------
-- 12. LEARNING_PATHS
-- ------------------------------------------------------------
CREATE TABLE learning_paths (
    id VARCHAR(100) PRIMARY KEY,
    user_id VARCHAR(100) NOT NULL,
    career_id VARCHAR(100) NOT NULL,
    title VARCHAR(255) NOT NULL,
    progress DECIMAL(5,2) NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMP,

    CONSTRAINT fk_learning_paths_user 
        FOREIGN KEY (user_id) REFERENCES users(id),
    CONSTRAINT fk_learning_paths_career 
        FOREIGN KEY (career_id) REFERENCES careers(id),

    CONSTRAINT chk_learning_paths_progress
        CHECK (progress >= 0 AND progress <= 100),

    CONSTRAINT chk_learning_paths_title_not_empty
        CHECK (LENGTH(TRIM(title)) > 0)
);


-- ------------------------------------------------------------
-- 13. LEARNING_PATH_ITEMS
-- ------------------------------------------------------------
CREATE TABLE learning_path_items (
    id VARCHAR(100) PRIMARY KEY,
    learning_path_id VARCHAR(100) NOT NULL,
    skill_id VARCHAR(100) NOT NULL,
    title VARCHAR(255) NOT NULL,
    resource_url TEXT,
    step_order INTEGER,
    status VARCHAR(50) DEFAULT 'NOT_STARTED',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_learning_path_items_path 
        FOREIGN KEY (learning_path_id) REFERENCES learning_paths(id),
    CONSTRAINT fk_learning_path_items_skill 
        FOREIGN KEY (skill_id) REFERENCES skills(id),

    CONSTRAINT chk_learning_items_step_order
        CHECK (step_order IS NULL OR step_order >= 1),

    CONSTRAINT chk_learning_items_status
        CHECK (status IS NULL OR status IN 
            ('NOT_STARTED', 'IN_PROGRESS', 'COMPLETED', 'SKIPPED')),

    CONSTRAINT chk_learning_items_title_not_empty
        CHECK (LENGTH(TRIM(title)) > 0)
);


-- ------------------------------------------------------------
-- 14. CHAT_SESSIONS
-- ------------------------------------------------------------
CREATE TABLE chat_sessions (
    id VARCHAR(100) PRIMARY KEY,
    user_id VARCHAR(100) NOT NULL,
    cv_id VARCHAR(100) NOT NULL,
    title VARCHAR(255),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMP,

    CONSTRAINT fk_chat_sessions_user 
        FOREIGN KEY (user_id) REFERENCES users(id),
    CONSTRAINT fk_chat_sessions_cv 
        FOREIGN KEY (cv_id) REFERENCES cvs(id),

    CONSTRAINT chk_chat_sessions_title_length
        CHECK (title IS NULL OR LENGTH(TRIM(title)) > 0)
);


-- ------------------------------------------------------------
-- 15. CHAT_MESSAGES
-- ------------------------------------------------------------
CREATE TABLE chat_messages (
    id VARCHAR(100) PRIMARY KEY,
    session_id VARCHAR(100) NOT NULL,
    role VARCHAR(30) NOT NULL,
    content TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_chat_messages_session 
        FOREIGN KEY (session_id) REFERENCES chat_sessions(id),

    CONSTRAINT chk_chat_messages_role
        CHECK (role IN ('user', 'assistant', 'system')),

    CONSTRAINT chk_chat_messages_content_not_empty
        CHECK (LENGTH(TRIM(content)) > 0)
);


-- ============================================================
-- PHẦN 2: CÁC BẢNG CHO WORKFLOW ORCHESTRATOR
-- ============================================================

-- ------------------------------------------------------------
-- 16. WORKFLOWS (State Machine chính)
-- ------------------------------------------------------------
CREATE TABLE workflows (
    id VARCHAR(100) PRIMARY KEY,
    user_id VARCHAR(100) NOT NULL,
    cv_id VARCHAR(100) NOT NULL,
    current_state VARCHAR(50) NOT NULL DEFAULT 'PENDING',
    status VARCHAR(50) NOT NULL DEFAULT 'ACTIVE',
    retry_count INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    started_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_workflows_user 
        FOREIGN KEY (user_id) REFERENCES users(id),
    CONSTRAINT fk_workflows_cv 
        FOREIGN KEY (cv_id) REFERENCES cvs(id),

    CONSTRAINT chk_workflows_current_state
        CHECK (current_state IN (
            'PENDING', 'PARSING', 'MATCHING', 'ANALYZING_GAP',
            'COMPLETED', 'FAILED', 'RETRYING', 'CANCELLED'
        )),

    CONSTRAINT chk_workflows_status
        CHECK (status IN ('ACTIVE', 'COMPLETED', 'FAILED', 'CANCELLED')),

    CONSTRAINT chk_workflows_retry_count
        CHECK (retry_count >= 0 AND retry_count <= 10)
);


-- ------------------------------------------------------------
-- 17. WORKFLOW_HISTORIES (Audit log)
-- ------------------------------------------------------------
CREATE TABLE workflow_histories (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    workflow_id VARCHAR(100) NOT NULL,
    from_state VARCHAR(50),
    to_state VARCHAR(50) NOT NULL,
    event VARCHAR(50),
    triggered_by VARCHAR(100),
    error_message TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_workflow_histories_workflow 
        FOREIGN KEY (workflow_id) REFERENCES workflows(id),

    CONSTRAINT chk_wf_histories_to_state
        CHECK (to_state IN (
            'PENDING', 'PARSING', 'MATCHING', 'ANALYZING_GAP',
            'COMPLETED', 'FAILED', 'RETRYING', 'CANCELLED'
        )),

    CONSTRAINT chk_wf_histories_from_state
        CHECK (from_state IS NULL OR from_state IN (
            'PENDING', 'PARSING', 'MATCHING', 'ANALYZING_GAP',
            'COMPLETED', 'FAILED', 'RETRYING', 'CANCELLED'
        ))
);


-- ------------------------------------------------------------
-- 18. WORKFLOW_RETRIES
-- ------------------------------------------------------------
CREATE TABLE workflow_retries (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    workflow_id VARCHAR(100) NOT NULL,
    attempt_number INTEGER NOT NULL,
    failed_step VARCHAR(100),
    error_message TEXT,
    next_retry_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_workflow_retries_attempt
        UNIQUE (workflow_id, attempt_number),

    CONSTRAINT fk_workflow_retries_workflow 
        FOREIGN KEY (workflow_id) REFERENCES workflows(id),

    CONSTRAINT chk_wf_retries_attempt
        CHECK (attempt_number >= 1 AND attempt_number <= 10)
);


-- ------------------------------------------------------------
-- 19. NOTIFICATIONS
-- ------------------------------------------------------------
CREATE TABLE notifications (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    user_id VARCHAR(100) NOT NULL,
    workflow_id VARCHAR(100),
    type VARCHAR(50) NOT NULL,
    title VARCHAR(255) NOT NULL,
    content TEXT,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_notifications_user 
        FOREIGN KEY (user_id) REFERENCES users(id),
    CONSTRAINT fk_notifications_workflow 
        FOREIGN KEY (workflow_id) REFERENCES workflows(id),

    CONSTRAINT chk_notifications_type
        CHECK (type IN (
            'CV_PARSED', 'MATCHING_DONE', 'GAP_ANALYZED',
            'LEARNING_PATH_READY', 'WORKFLOW_FAILED', 'SYSTEM'
        )),

    CONSTRAINT chk_notifications_title_not_empty
        CHECK (LENGTH(TRIM(title)) > 0)
);


-- ============================================================
-- PHẦN 3: BẢNG BERT EMBEDDINGS (FLOAT[])
-- ============================================================

-- ------------------------------------------------------------
-- 20. CV_EMBEDDINGS (BERT vector của CV)
-- ------------------------------------------------------------
CREATE TABLE cv_embeddings (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    cv_analysis_id BIGINT NOT NULL,
    embedding FLOAT[] NOT NULL,
    model_name VARCHAR(100) NOT NULL DEFAULT 'bert-base',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_cv_embeddings_analysis
        UNIQUE (cv_analysis_id),
    CONSTRAINT fk_cv_embeddings_analysis 
        FOREIGN KEY (cv_analysis_id) REFERENCES cv_analyses(id),

    CONSTRAINT chk_cv_embeddings_dim
        CHECK (array_length(embedding, 1) = 768),

    CONSTRAINT chk_cv_embeddings_model_not_empty
        CHECK (LENGTH(TRIM(model_name)) > 0)
);


-- ------------------------------------------------------------
-- 21. CAREER_EMBEDDINGS (BERT vector của Career)
-- ------------------------------------------------------------
CREATE TABLE career_embeddings (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    career_id VARCHAR(100) NOT NULL,
    embedding FLOAT[] NOT NULL,
    model_name VARCHAR(100) NOT NULL DEFAULT 'bert-base',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_career_embeddings_career
        UNIQUE (career_id),
    CONSTRAINT fk_career_embeddings_career 
        FOREIGN KEY (career_id) REFERENCES careers(id),

    CONSTRAINT chk_career_embeddings_dim
        CHECK (array_length(embedding, 1) = 768),

    CONSTRAINT chk_career_embeddings_model_not_empty
        CHECK (LENGTH(TRIM(model_name)) > 0)
);


-- ============================================================
-- PHẦN 4: INDEXES
-- ============================================================

-- ----- ROLES -----
CREATE INDEX idx_roles_name ON roles(name);

-- ----- CAREERS -----
CREATE INDEX idx_careers_title ON careers(title);
CREATE INDEX idx_careers_esco_code ON careers(esco_code);
CREATE INDEX idx_careers_isco_group ON careers(isco_group);
CREATE INDEX idx_careers_title_fts 
    ON careers USING GIN (to_tsvector('simple', title || ' ' || COALESCE(description, '')));

-- ----- SKILLS -----
CREATE INDEX idx_skills_name ON skills(name);
CREATE INDEX idx_skills_category ON skills(category);
CREATE INDEX idx_skills_skill_type ON skills(skill_type);
CREATE INDEX idx_skills_name_trgm 
    ON skills USING GIN (name gin_trgm_ops);

-- ----- USERS -----
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_role_id ON users(role_id);
CREATE INDEX idx_users_status ON users(status);
CREATE INDEX idx_users_created_at ON users(created_at DESC);

-- ----- USER_PROFILES -----
CREATE INDEX idx_user_profiles_user_id ON user_profiles(user_id);
CREATE INDEX idx_user_profiles_target_career_id ON user_profiles(target_career_id);

-- ----- CVS -----
CREATE INDEX idx_cvs_user_id ON cvs(user_id);
CREATE INDEX idx_cvs_file_hash ON cvs(file_hash);
CREATE INDEX idx_cvs_uploaded_at ON cvs(uploaded_at DESC);

-- Unique index cho (user_id, file_hash) chỉ khi chưa xóa
CREATE UNIQUE INDEX uq_cvs_user_file_hash 
    ON cvs(user_id, file_hash) 
    WHERE file_hash IS NOT NULL AND deleted_at IS NULL;

-- ----- CV_ANALYSES -----
CREATE INDEX idx_cv_analyses_cv_id ON cv_analyses(cv_id);
CREATE INDEX idx_cv_analyses_task_id ON cv_analyses(task_id);
CREATE INDEX idx_cv_analyses_status ON cv_analyses(status);
CREATE INDEX idx_cv_analyses_created_at ON cv_analyses(created_at DESC);
CREATE INDEX idx_cv_analyses_extracted_data 
    ON cv_analyses USING GIN (extracted_data);

-- ----- CAREER_SKILLS -----
CREATE INDEX idx_career_skills_career_id ON career_skills(career_id);
CREATE INDEX idx_career_skills_skill_id ON career_skills(skill_id);
CREATE INDEX idx_career_skills_relation_type ON career_skills(relation_type);
CREATE INDEX idx_career_skills_career_importance 
    ON career_skills(career_id, importance DESC NULLS LAST);

-- ----- USER_SKILLS -----
CREATE INDEX idx_user_skills_user_id ON user_skills(user_id);
CREATE INDEX idx_user_skills_skill_id ON user_skills(skill_id);
CREATE INDEX idx_user_skills_cv_analysis_id ON user_skills(cv_analysis_id);
CREATE INDEX idx_user_skills_user_skill ON user_skills(user_id, skill_id);

-- ----- CAREER_RECOMMENDATIONS -----
CREATE INDEX idx_career_recs_cv_analysis_id ON career_recommendations(cv_analysis_id);
CREATE INDEX idx_career_recs_career_id ON career_recommendations(career_id);
CREATE INDEX idx_career_recs_analysis_rank 
    ON career_recommendations(cv_analysis_id, rank ASC NULLS LAST);
CREATE INDEX idx_career_recs_analysis_score 
    ON career_recommendations(cv_analysis_id, matching_score DESC NULLS LAST);

-- ----- SKILL_GAPS -----
CREATE INDEX idx_skill_gaps_recommendation_id ON skill_gaps(recommendation_id);
CREATE INDEX idx_skill_gaps_skill_id ON skill_gaps(skill_id);
CREATE INDEX idx_skill_gaps_rec_priority 
    ON skill_gaps(recommendation_id, priority ASC NULLS LAST);

-- ----- LEARNING_PATHS -----
CREATE INDEX idx_learning_paths_user_id ON learning_paths(user_id);
CREATE INDEX idx_learning_paths_career_id ON learning_paths(career_id);
CREATE INDEX idx_learning_paths_created_at ON learning_paths(created_at DESC);

-- ----- LEARNING_PATH_ITEMS -----
CREATE INDEX idx_learning_items_path_id ON learning_path_items(learning_path_id);
CREATE INDEX idx_learning_items_skill_id ON learning_path_items(skill_id);
CREATE INDEX idx_learning_items_path_order 
    ON learning_path_items(learning_path_id, step_order ASC NULLS LAST);

-- ----- CHAT_SESSIONS -----
CREATE INDEX idx_chat_sessions_user_id ON chat_sessions(user_id);
CREATE INDEX idx_chat_sessions_cv_id ON chat_sessions(cv_id);
CREATE INDEX idx_chat_sessions_created_at ON chat_sessions(created_at DESC);

-- ----- CHAT_MESSAGES -----
CREATE INDEX idx_chat_messages_session_id ON chat_messages(session_id);
CREATE INDEX idx_chat_messages_session_created 
    ON chat_messages(session_id, created_at ASC);

-- ----- WORKFLOWS -----
CREATE INDEX idx_workflows_user_id ON workflows(user_id);
CREATE INDEX idx_workflows_cv_id ON workflows(cv_id);
CREATE INDEX idx_workflows_status ON workflows(status);
CREATE INDEX idx_workflows_current_state ON workflows(current_state);
CREATE INDEX idx_workflows_started_at ON workflows(started_at DESC);
CREATE INDEX idx_workflows_user_status 
    ON workflows(user_id, status, started_at DESC);

-- ----- WORKFLOW_HISTORIES -----
CREATE INDEX idx_wf_histories_workflow_id 
    ON workflow_histories(workflow_id, created_at DESC);
CREATE INDEX idx_wf_histories_to_state ON workflow_histories(to_state);

-- ----- WORKFLOW_RETRIES -----
CREATE INDEX idx_wf_retries_workflow_id ON workflow_retries(workflow_id);
CREATE INDEX idx_wf_retries_next_retry 
    ON workflow_retries(next_retry_at) 
    WHERE next_retry_at IS NOT NULL;

-- ----- NOTIFICATIONS -----
CREATE INDEX idx_notifications_user_id ON notifications(user_id);
CREATE INDEX idx_notifications_workflow_id ON notifications(workflow_id);
CREATE INDEX idx_notifications_user_unread 
    ON notifications(user_id, is_read, created_at DESC);

-- ----- EMBEDDINGS -----
CREATE INDEX idx_cv_embeddings_analysis ON cv_embeddings(cv_analysis_id);
CREATE INDEX idx_career_embeddings_career ON career_embeddings(career_id);


-- ============================================================
-- PHẦN 5: FUNCTIONS
-- ============================================================

-- Function tự động update updated_at
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;


-- Function tự động log workflow state change
CREATE OR REPLACE FUNCTION log_workflow_state_change()
RETURNS TRIGGER AS $$
BEGIN
    IF OLD.current_state IS DISTINCT FROM NEW.current_state THEN
        INSERT INTO workflow_histories (
            workflow_id, from_state, to_state, event, created_at
        ) VALUES (
            NEW.id, OLD.current_state, NEW.current_state, 
            'AUTO_TRIGGER', CURRENT_TIMESTAMP
        );
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;


-- ============================================================
-- PHẦN 6: TRIGGERS
-- ============================================================

-- Auto update updated_at
CREATE TRIGGER trg_careers_updated_at
    BEFORE UPDATE ON careers
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_skills_updated_at
    BEFORE UPDATE ON skills
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_user_profiles_updated_at
    BEFORE UPDATE ON user_profiles
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_cvs_updated_at
    BEFORE UPDATE ON cvs
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_cv_analyses_updated_at
    BEFORE UPDATE ON cv_analyses
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_learning_paths_updated_at
    BEFORE UPDATE ON learning_paths
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_learning_path_items_updated_at
    BEFORE UPDATE ON learning_path_items
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_chat_sessions_updated_at
    BEFORE UPDATE ON chat_sessions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_workflows_updated_at
    BEFORE UPDATE ON workflows
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Auto log workflow state change
CREATE TRIGGER trg_workflow_state_change
    AFTER UPDATE ON workflows
    FOR EACH ROW EXECUTE FUNCTION log_workflow_state_change();


-- ============================================================
-- PHẦN 7: SEED DATA
-- ============================================================

INSERT INTO roles (id, name, description) VALUES
    ('ROLE_USER',  'User',  'Người dùng thông thường - upload CV, xem gợi ý nghề nghiệp'),
    ('ROLE_ADMIN', 'Admin', 'Quản trị viên - quản lý users, cấu hình hệ thống')
ON CONFLICT (id) DO NOTHING;


-- ============================================================
-- DONE ✅
-- ============================================================


-- ============================================================
-- VERIFY (chạy riêng để kiểm tra)
-- ============================================================
-- SELECT COUNT(*) FROM information_schema.tables 
--   WHERE table_schema = 'public';  -- Kỳ vọng: 21
-- 
-- SELECT conname, conrelid::regclass 
--   FROM pg_constraint WHERE contype = 'c' 
--   ORDER BY conrelid::regclass::text;  -- Kỳ vọng: ~45
-- 
-- SELECT tablename, COUNT(*) 
--   FROM pg_indexes WHERE schemaname = 'public' 
--   GROUP BY tablename ORDER BY tablename;  -- Kỳ vọng: ~60 indexes
-- 
-- SELECT trigger_name, event_object_table 
--   FROM information_schema.triggers 
--   WHERE trigger_schema = 'public';  -- Kỳ vọng: 11 triggers