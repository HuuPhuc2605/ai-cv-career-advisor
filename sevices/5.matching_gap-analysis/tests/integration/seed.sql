INSERT INTO roles (id, name, description)
VALUES ('role_test_candidate', 'Test Candidate', 'Integration test role');

INSERT INTO users (id, role_id, email, password_hash, status)
VALUES (
    'user_test_001',
    'role_test_candidate',
    'user_test_001@example.test',
    'integration-test-password-hash',
    'ACTIVE'
);

INSERT INTO skills (id, name, category)
VALUES
    ('skill_test_python', 'Python', 'programming'),
    ('skill_test_fastapi', 'FastAPI', 'framework'),
    ('skill_test_postgresql', 'PostgreSQL', 'database'),
    ('skill_test_docker', 'Docker', 'devops');

INSERT INTO careers (id, title, description)
VALUES (
    'career_test_backend',
    'Backend Developer',
    'Integration test career'
);

INSERT INTO career_skills (
    id, career_id, skill_id, relation_type, required_level, importance
)
VALUES
    ('career_skill_test_python', 'career_test_backend', 'skill_test_python', 'essential', 'intermediate', NULL),
    ('career_skill_test_fastapi', 'career_test_backend', 'skill_test_fastapi', 'essential', 'basic', NULL),
    ('career_skill_test_postgresql', 'career_test_backend', 'skill_test_postgresql', 'essential', 'intermediate', NULL),
    ('career_skill_test_docker', 'career_test_backend', 'skill_test_docker', 'optional', NULL, NULL);

INSERT INTO cvs (id, user_id, file_url, file_type, version)
VALUES (
    'cv_test_001',
    'user_test_001',
    'https://example.test/cv_test_001.pdf',
    'pdf',
    1
);

INSERT INTO cv_analyses (cv_id, task_id, status, extracted_data)
VALUES (
    'cv_test_001',
    'task_test_001',
    'DONE',
    '{
      "skills": [
        {"name": "Python", "proficiency": "intermediate"},
        {"name": "FastAPI", "proficiency": "basic"},
        {"name": "PostgreSQL", "proficiency": "intermediate"}
      ]
    }'::jsonb
);
