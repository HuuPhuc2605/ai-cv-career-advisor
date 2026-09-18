```sql
-- ============================================================
-- HỆ THỐNG PHÂN TÍCH CV & GỢI Ý NGHỀ NGHIỆP BẰNG AI
-- Database: ai_cv_career_advisor
-- PostgreSQL
-- ============================================================


-- ============================================================
-- 1. ROLES
-- ============================================================

CREATE TABLE roles (
    id VARCHAR(50) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    description TEXT
);


-- ============================================================
-- 2. USERS
-- ============================================================

CREATE TABLE users (
    id VARCHAR(50) PRIMARY KEY,
    role_id VARCHAR(50) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_users_role
        FOREIGN KEY (role_id)
        REFERENCES roles(id)
);


-- ============================================================
-- 3. USER PROFILES
-- ============================================================

CREATE TABLE user_profiles (
    id VARCHAR(50) PRIMARY KEY,
    user_id VARCHAR(50) NOT NULL UNIQUE,
    full_name VARCHAR(255),
    phone VARCHAR(50),
    education_level VARCHAR(100),
    years_experience INT DEFAULT 0,
    target_career_id VARCHAR(50),

    CONSTRAINT fk_user_profiles_user
        FOREIGN KEY (user_id)
        REFERENCES users(id)
);


-- ============================================================
-- 4. CAREERS
-- ============================================================

CREATE TABLE careers (
    id VARCHAR(50) PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    description TEXT
);


-- ============================================================
-- 5. CVs
-- ============================================================

CREATE TABLE cvs (
    id VARCHAR(50) PRIMARY KEY,
    user_id VARCHAR(50) NOT NULL,
    file_url TEXT NOT NULL,
    file_type VARCHAR(20) NOT NULL,
    version INT NOT NULL DEFAULT 1,
    file_hash VARCHAR(64),
    uploaded_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_cvs_user
        FOREIGN KEY (user_id)
        REFERENCES users(id)
);


-- ============================================================
-- 6. CV ANALYSES
-- ============================================================

CREATE TABLE cv_analyses (
    id VARCHAR(50) PRIMARY KEY,
    cv_id VARCHAR(50) NOT NULL,
    task_id VARCHAR(100) NOT NULL,
    status VARCHAR(50) NOT NULL,
    extracted_data JSONB,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_cv_analyses_cv
        FOREIGN KEY (cv_id)
        REFERENCES cvs(id)
);


-- ============================================================
-- 7. SKILLS
-- ============================================================

CREATE TABLE skills (
    id VARCHAR(50) PRIMARY KEY,
    name VARCHAR(255) NOT NULL UNIQUE,
    category VARCHAR(100)
);


-- ============================================================
-- 8. USER SKILLS
-- ============================================================

CREATE TABLE user_skills (
    id VARCHAR(50) PRIMARY KEY,
    user_id VARCHAR(50) NOT NULL,
    skill_id VARCHAR(50) NOT NULL,
    cv_analysis_id VARCHAR(50),
    proficiency VARCHAR(50),
    source VARCHAR(50),

    CONSTRAINT fk_user_skills_user
        FOREIGN KEY (user_id)
        REFERENCES users(id),

    CONSTRAINT fk_user_skills_skill
        FOREIGN KEY (skill_id)
        REFERENCES skills(id),

    CONSTRAINT fk_user_skills_cv_analysis
        FOREIGN KEY (cv_analysis_id)
        REFERENCES cv_analyses(id)
);


-- ============================================================
-- 9. CAREER SKILLS
-- ============================================================

CREATE TABLE career_skills (
    id VARCHAR(50) PRIMARY KEY,
    career_id VARCHAR(50) NOT NULL,
    skill_id VARCHAR(50) NOT NULL,
    importance DOUBLE PRECISION,
    required_level VARCHAR(50),

    CONSTRAINT fk_career_skills_career
        FOREIGN KEY (career_id)
        REFERENCES careers(id),

    CONSTRAINT fk_career_skills_skill
        FOREIGN KEY (skill_id)
        REFERENCES skills(id)
);


-- ============================================================
-- 10. CAREER RECOMMENDATIONS
-- ============================================================

CREATE TABLE career_recommendations (
    id VARCHAR(50) PRIMARY KEY,
    cv_analysis_id VARCHAR(50) NOT NULL,
    career_id VARCHAR(50) NOT NULL,
    matching_score DOUBLE PRECISION,
    rank INT,

    CONSTRAINT fk_career_recommendations_cv_analysis
        FOREIGN KEY (cv_analysis_id)
        REFERENCES cv_analyses(id),

    CONSTRAINT fk_career_recommendations_career
        FOREIGN KEY (career_id)
        REFERENCES careers(id)
);


-- ============================================================
-- 11. SKILL GAPS
-- ============================================================

CREATE TABLE skill_gaps (
    id VARCHAR(50) PRIMARY KEY,
    recommendation_id VARCHAR(50) NOT NULL,
    skill_id VARCHAR(50) NOT NULL,
    current_level VARCHAR(50),
    required_level VARCHAR(50),
    priority INT,

    CONSTRAINT fk_skill_gaps_recommendation
        FOREIGN KEY (recommendation_id)
        REFERENCES career_recommendations(id),

    CONSTRAINT fk_skill_gaps_skill
        FOREIGN KEY (skill_id)
        REFERENCES skills(id)
);


-- ============================================================
-- 12. LEARNING PATHS
-- ============================================================

CREATE TABLE learning_paths (
    id VARCHAR(50) PRIMARY KEY,
    user_id VARCHAR(50) NOT NULL,
    career_id VARCHAR(50) NOT NULL,
    title VARCHAR(255),
    progress DOUBLE PRECISION DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_learning_paths_user
        FOREIGN KEY (user_id)
        REFERENCES users(id),

    CONSTRAINT fk_learning_paths_career
        FOREIGN KEY (career_id)
        REFERENCES careers(id)
);


-- ============================================================
-- 13. LEARNING PATH ITEMS
-- ============================================================

CREATE TABLE learning_path_items (
    id VARCHAR(50) PRIMARY KEY,
    learning_path_id VARCHAR(50) NOT NULL,
    skill_id VARCHAR(50) NOT NULL,
    title VARCHAR(255),
    resource_url TEXT,
    step_order INT,
    status VARCHAR(50),

    CONSTRAINT fk_learning_path_items_learning_path
        FOREIGN KEY (learning_path_id)
        REFERENCES learning_paths(id),

    CONSTRAINT fk_learning_path_items_skill
        FOREIGN KEY (skill_id)
        REFERENCES skills(id)
);


-- ============================================================
-- 14. CHAT SESSIONS
-- ============================================================

CREATE TABLE chat_sessions (
    id VARCHAR(50) PRIMARY KEY,
    user_id VARCHAR(50) NOT NULL,
    cv_id VARCHAR(50),
    title VARCHAR(255),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_chat_sessions_user
        FOREIGN KEY (user_id)
        REFERENCES users(id),

    CONSTRAINT fk_chat_sessions_cv
        FOREIGN KEY (cv_id)
        REFERENCES cvs(id)
);


-- ============================================================
-- 15. CHAT MESSAGES
-- ============================================================

CREATE TABLE chat_messages (
    id VARCHAR(50) PRIMARY KEY,
    session_id VARCHAR(50) NOT NULL,
    role VARCHAR(50) NOT NULL,
    content TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_chat_messages_session
        FOREIGN KEY (session_id)
        REFERENCES chat_sessions(id)
);


-- ============================================================
-- 16. FOREIGN KEY CHO USER PROFILE -> CAREER
-- ============================================================

ALTER TABLE user_profiles
ADD CONSTRAINT fk_user_profiles_target_career
FOREIGN KEY (target_career_id)
REFERENCES careers(id);


-- ============================================================
-- 17. INDEXES
-- ============================================================

CREATE INDEX idx_users_role_id
ON users(role_id);

CREATE INDEX idx_cvs_user_id
ON cvs(user_id);

CREATE INDEX idx_cvs_file_hash
ON cvs(file_hash);

CREATE INDEX idx_cv_analyses_cv_id
ON cv_analyses(cv_id);

CREATE INDEX idx_cv_analyses_task_id
ON cv_analyses(task_id);

CREATE INDEX idx_user_skills_user_id
ON user_skills(user_id);

CREATE INDEX idx_user_skills_skill_id
ON user_skills(skill_id);

CREATE INDEX idx_career_skills_career_id
ON career_skills(career_id);

CREATE INDEX idx_career_skills_skill_id
ON career_skills(skill_id);

CREATE INDEX idx_career_recommendations_cv_analysis_id
ON career_recommendations(cv_analysis_id);

CREATE INDEX idx_career_recommendations_career_id
ON career_recommendations(career_id);

CREATE INDEX idx_skill_gaps_recommendation_id
ON skill_gaps(recommendation_id);

CREATE INDEX idx_skill_gaps_skill_id
ON skill_gaps(skill_id);

CREATE INDEX idx_learning_paths_user_id
ON learning_paths(user_id);

CREATE INDEX idx_learning_paths_career_id
ON learning_paths(career_id);

CREATE INDEX idx_learning_path_items_learning_path_id
ON learning_path_items(learning_path_id);

CREATE INDEX idx_learning_path_items_skill_id
ON learning_path_items(skill_id);

CREATE INDEX idx_chat_sessions_user_id
ON chat_sessions(user_id);

CREATE INDEX idx_chat_sessions_cv_id
ON chat_sessions(cv_id);

CREATE INDEX idx_chat_messages_session_id
ON chat_messages(session_id);
```
