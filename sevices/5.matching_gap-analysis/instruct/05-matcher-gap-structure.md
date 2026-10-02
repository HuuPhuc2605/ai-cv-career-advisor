# Matcher & Gap Analysis Service — Project Structure

**Port:** 8002 | **Framework:** FastAPI | **Language:** Python 3.11

## Cấu trúc thư mục

```
app/
├── main.py
├── core/
│   └── config.py
│
├── api/
│   └── internal_router.py           # GET /internal/recommendations/{userId} (debug)
│
├── consumers/
│   └── match_request_consumer.py    # consume "match.requested"
│
├── publishers/
│   └── match_result_publisher.py    # publish "career.matched"
│
├── services/
│   ├── candidate_profile_builder.py   # lấy danh sách candidate skills
│   ├── job_requirement_builder.py     # lấy danh sách required skills
│   ├── skill_normalizer.py            # chuẩn hoá tên skill (chung logic với Document Parser)
│   ├── bert_semantic_matcher.py       # so khớp semantic giữa skill không trùng chính xác
│   ├── matching_engine.py             # kết hợp exact match + semantic match
│   ├── scoring_rules.py               # rule-based weighted scoring
│   └── gap_analysis_rules.py          # explainable gap rules
│
├── repositories/
│   ├── career_repository.py
│   ├── skill_repository.py
│   └── recommendation_repository.py   # ghi career_recommendations, skill_gaps
│
└── models/
    ├── career_recommendation.py
    └── skill_gap.py
```

## API Endpoints (internal)

| Method | Path                                 | Mô tả                                      |
| ------ | ------------------------------------ | ------------------------------------------ |
| GET    | `/internal/recommendations/{userId}` | Xem lại kết quả gợi ý nghề nghiệp gần nhất |
| POST   | `/internal/recompute/{careerId}`     | Kích hoạt batch recompute khi catalog đổi  |

> Luồng chính không đi qua REST — kích hoạt bởi message `match.requested` từ Workflow Orchestrator.

## Component mới so với phiên bản Embedding/Vector DB

```
Matcher & Gap Analysis Service
│
├── Matching API
├── Application Service
├── Candidate Profile Builder      (lấy candidate skills — KHÔNG dựng vector)
├── Job Requirement Builder        (lấy required skills — KHÔNG dựng vector)
├── Skill Normalizer               (mới)
├── BERT Semantic Matcher          (mới — thay cho Embedding Generator + Vector Similarity)
├── Matching Engine
├── Scoring Rules                  (mới — rule-based weighted scoring)
├── Gap Analysis Rules
└── Result Repository
```

## Luồng dữ liệu — Matching + Gap Analysis

```
Workflow Orchestrator --request match--> Matching API --> Application Service
    │
    ├─→ Application Service --build inputs--> Candidate Profile Builder
    │       └── candidate_skills[] (đã chuẩn hoá)
    │
    ├─→ Application Service --build inputs--> Job Requirement Builder
    │       └── required_skills[]
(kèm required_level, importance nếu có dữ liệu)
Nếu required_level hoặc importance = NULL,
Matcher không được tự suy diễn giá trị.
Phải sử dụng rule/fallback đã được cấu hình.
    │
    ├─→ Skill Normalizer (đảm bảo 2 danh sách cùng chuẩn tên)
    │
    ├─→ BERT Semantic Matcher
    │       └── chỉ chạy cho các required skill KHÔNG có trong exact match
    │       └── semantic_score cho từng cặp
    │
    ├─→ Matching Engine (kết hợp exact_score + semantic_score)
    │
    ├─→ Scoring Rules --score--> final_score
    │
    ├─→ Gap Analysis Rules --gap result contract--> Result Repository
    │
    └─→ Result Repository --> PostgreSQL Match Results
            --match result (event "Matched")--> Workflow Orchestrator, Advisor Chatbot
```

## Giao tiếp với service khác

- Workflow Orchestrator ↔ Matcher & Gap: **async event** (match command / result event "Matched").
- Document Parser → Matcher & Gap: cung cấp Structured CV Data đã chuẩn hoá skill (qua Orchestrator).
- Matcher & Gap → Advisor Chatbot: cung cấp match result để làm ngữ cảnh tư vấn.

## Dữ liệu liên quan (data.sql)

- `skills`, `user_skills`, `careers`, `career_skills`
- `career_recommendations` (matching_score, rank)
- `skill_gaps` (current_level, required_level, priority)

PostgreSQL vẫn giữ nguyên vai trò lưu các bảng trên — **không cần Vector DB/pgvector** cho phiên bản đồ án này; BERT chỉ tính semantic score theo yêu cầu (on-demand), không lưu vector vào DB.
