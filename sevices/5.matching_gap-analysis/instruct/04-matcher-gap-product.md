# Matcher & Gap Analysis Service — Product & Workflow

## Mô tả sản phẩm

**Matcher & Gap Analysis Service** so khớp hồ sơ kỹ năng ứng viên với yêu cầu từng nghề nghiệp, tính điểm phù hợp (matching score), xếp hạng gợi ý, và xác định skill gap kèm mức độ ưu tiên.

> Mô hình AI: dùng **Skill Normalization + BERT-based Semantic Matching + Exact Match**, kết hợp bằng **Rule-based Scoring** — không dùng Embedding/Vector DB cho toàn CV như phiên bản trước.

### Quy tắc nghiệp vụ

| Thành phần điểm số      | Trọng số khởi điểm | Nguồn dữ liệu                                  |
| -------------------------- | --------------------- | -------------------------------------------------- |
| Exact skill match           | 60%                   | `user_skills` (đã chuẩn hoá) vs `career_skills`      |
| BERT semantic match          | 40%                   | So khớp skill không trùng chính xác qua BERT model    |

> Trọng số trên là **giá trị khởi điểm**, sẽ tinh chỉnh sau khi có dữ liệu test thật (chưa chốt công thức cuối cùng — xem ghi chú ở `tech.md`).

| Skill level (thứ tự)     | none < basic < intermediate < advanced |

## Flow tổng quan (AI Pipeline)

```
Structured CV Data
        ↓
Load Candidate Skills
        ↓
Load Career + Required Skills
        ↓
Skill Normalization
        ↓
BERT Semantic Matching
        ↓
Exact Match + Semantic Match
        ↓
Rule-based Scoring
        ↓
Matching Score
        ↓
Skill Gap Analysis
        ↓
Career Recommendation
```

## Workflow 1: Nhận lệnh Matching từ Workflow Orchestrator

```
RabbitMQ --consume "match.requested" { taskId, userId }--> MatchConsumer
    │
    ▼
MatchingService.match(userId)
    │
    ├─→ 1. CandidateProfileBuilder
    │       └── Lấy user_skills của user (danh sách skill hiện có + proficiency, đã chuẩn hoá)
    │
    ├─→ 2. Với mỗi career trong careers:
    │       │
    │       ├─→ 3. JobRequirementBuilder
    │       │       └── Lấy career_skills (danh sách required skills + required_level + importance)
    │       │
    │       ├─→ 4. SkillNormalizer (đảm bảo cả 2 phía dùng chung chuẩn tên skill)
    │       │
    │       ├─→ 5. BERTSemanticMatcher.match(candidate_skills, required_skills)
    │       │       └── Chỉ chạy BERT cho các cặp skill KHÔNG trùng chính xác
    │       │           → semantic_score cho từng required skill còn thiếu
    │       │
    │       ├─→ 6. MatchingEngine.score(exact_match, semantic_match)
    │       │       └── final_score theo Scoring Rules (rule-based weighted)
    │       │
    │       └─→ 7. GapAnalysisRules.analyze(candidate_skills, required_skills)
    │               → danh sách skill_gap { skillId, current_level, required_level, priority }
    │
    ├─→ 8. Xếp hạng theo final_score giảm dần, lấy top N (vd top 5) → career_recommendations
    │
    ├─→ 9. Lưu career_recommendations + skill_gaps vào PostgreSQL
    │
    └─→ 10. Publish "career.matched" { taskId, recommendations, gaps }
```

## Workflow 2: Batch recompute khi danh mục career/skill thay đổi (Admin)

```
Admin cập nhật careers/career_skills (qua User/Admin Service)
    │
    ▼
Publish "career-catalog.updated" { careerId }
    │
    ▼
CatalogSyncWorker.recompute(careerId)
    ├── Với mọi user đã có cv_analyses "done" gần đây (vd 30 ngày)
    └── Chạy lại MatchingEngine.score() cho career đó, cập nhật lại rank
```

## API/Event Response Example

### Event `career.matched`

```json
{
  "taskId": "task_9f21",
  "recommendations": [
    { "careerId": "car_01", "title": "Backend Developer", "score": 0.87, "rank": 1 },
    { "careerId": "car_04", "title": "Data Engineer", "score": 0.71, "rank": 2 }
  ],
  "gaps": [
    {
      "careerId": "car_01",
      "skillId": "skl_12",
      "skillName": "Docker",
      "currentLevel": "none",
      "requiredLevel": "intermediate",
      "priority": 1
    }
  ]
}
```
