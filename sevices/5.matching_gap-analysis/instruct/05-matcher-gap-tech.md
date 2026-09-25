# Matcher & Gap Analysis Service — Tech Stack

**Port:** 8002 | **Language:** Python 3.11 | **Framework:** FastAPI

> ⚠️ **Chưa chốt:** model BERT cụ thể (vd `all-MiniLM-L6-v2`, một bản tiếng Việt, hay fine-tune riêng) và công thức trọng số cuối cùng của Rule-based Scoring. Nội dung dưới đây là khung kỹ thuật đề xuất — cần thử nghiệm trước khi đưa vào báo cáo chính thức.

## Ngôn ngữ & Runtime

**Python 3.11 + FastAPI** — lý do chọn:

- Hệ sinh thái NLP/BERT mạnh (HuggingFace `transformers`, `sentence-transformers`).
- Không cần Vector DB: BERT chỉ tính similarity **on-demand** cho các cặp skill không trùng chính xác, không lưu vector vào PostgreSQL.

## Framework & Thư viện

| Thư viện                                               | Mục đích                                                                            |
| ------------------------------------------------------ | ----------------------------------------------------------------------------------- |
| **FastAPI**                                            | REST nội bộ (debug, trigger recompute)                                              |
| **aio-pika**                                           | Consume `match.requested`, publish `career.matched`                                 |
| **SQLAlchemy**                                         | Đọc/ghi `skills`, `careers`, `career_skills`, kết quả matching (không cần pgvector) |
| **sentence-transformers / transformers (HuggingFace)** | Load pretrained BERT model để tính semantic similarity giữa skill                   |
| **torch**                                              | Runtime inference cho BERT model                                                    |
| **numpy**                                              | Tính cosine similarity, tổng hợp điểm                                               |
| **pydantic**                                           | Schema cho recommendation/gap output                                                |

## BERT Semantic Matcher

Semantic matching:
BERT/Sentence Transformer chạy local trong Matcher & Gap Analysis Service.

- Không dùng Vector DB.
- Không dùng pgvector.
- Không lưu embedding vào PostgreSQL.
- BERT chỉ tính semantic similarity on-demand
  cho các skill chưa exact-match.

```python
from sentence_transformers import SentenceTransformer, util

# Model cụ thể sẽ được chốt sau khi thử nghiệm (vd 'all-MiniLM-L6-v2' hoặc bản tiếng Việt)
_model = SentenceTransformer(settings.BERT_MODEL_NAME)

class BERTSemanticMatcher:
    def match(self, candidate_skill: str, required_skill: str) -> float:
        embeddings = _model.encode([candidate_skill, required_skill], convert_to_tensor=True)
        score = util.cos_sim(embeddings[0], embeddings[1]).item()
        return round(score, 4)

    def match_unmatched(self, candidate_skills: list[str], required_skills: list[str]) -> dict[str, float]:
        """Chỉ chạy BERT cho các required skill KHÔNG có exact match, để tiết kiệm chi phí tính toán."""
        exact = set(candidate_skills) & set(required_skills)
        remaining_required = set(required_skills) - exact

        best_matches: dict[str, float] = {}
        for req_skill in remaining_required:
            best_score = max(
                (self.match(c, req_skill) for c in candidate_skills), default=0.0
            )
            best_matches[req_skill] = best_score
        return best_matches
```

## Matching Engine + Scoring Rules (rule-based, weighted)

```python
# Trọng số khởi điểm — CẦN tinh chỉnh sau khi có dữ liệu test thật
BERT Model:
[MODEL TÊN CỤ THỂ SAU KHI THỬ NGHIỆM]

SEMANTIC_THRESHOLD:
[GIÁ TRỊ SAU KHI TEST]

WEIGHT_EXACT:
[GIÁ TRỊ SAU KHI TEST]

WEIGHT_SEMANTIC:
[GIÁ TRỊ SAU KHI TEST]

class MatchingEngine:
    def score(self, candidate_skills: list[str], required_skills: dict[str, dict],
              semantic_matches: dict[str, float]) -> dict:
        exact_hits = set(candidate_skills) & required_skills.keys()
        exact_score = len(exact_hits) / max(len(required_skills), 1)

        semantic_hits = sum(1 for s in semantic_matches.values() if s >= SEMANTIC_THRESHOLD)
        semantic_score = semantic_hits / max(len(required_skills), 1)

        final_score = WEIGHT_EXACT * exact_score + WEIGHT_SEMANTIC * semantic_score

        return {
            "exact_score": round(exact_score, 4),
            "semantic_score": round(semantic_score, 4),
            "final_score": round(final_score, 4),
        }
```

## Gap Analysis Rules (explainable, không phụ thuộc AI)

```python
LEVEL_ORDER = {"none": 0, "basic": 1, "intermediate": 2, "advanced": 3}

class GapAnalysisRules:
    def analyze(self, candidate_skills: dict[str, str],
                required_skills: dict[str, dict]) -> list[dict]:
        gaps = []
        for skill_id, req in required_skills.items():
            current_level = candidate_skills.get(skill_id, "none")
            required_level = req["required_level"]

            if LEVEL_ORDER[current_level] < LEVEL_ORDER[required_level]:
                gaps.append({
                    "skillId": skill_id,
                    "currentLevel": current_level,
                    "requiredLevel": required_level,
                    "priority": self._priority(req["importance"], current_level, required_level),
                })
        return sorted(gaps, key=lambda g: g["priority"])

    def _priority(self, importance: float, current: str, required: str) -> int:
        gap_size = LEVEL_ORDER[required] - LEVEL_ORDER[current]
        # importance cao + khoảng cách level lớn => priority cao (số nhỏ hơn = ưu tiên hơn)
        return round(10 - importance * gap_size)
```

## Publisher — kết quả matching

```python
class MatchResultPublisher:
    def publish(self, task_id: str, recommendations: list[dict], gaps: list[dict]):
        channel.basic_publish(
            exchange="workflow-exchange",
            routing_key="career.matched",
            body=json.dumps({
                "taskId": task_id,
                "recommendations": recommendations,
                "gaps": gaps,
            }),
        )
```

## Đánh giá (Testing) — cập nhật theo mô hình mới

| Thành phần            | Metric đề xuất                          |
| --------------------- | --------------------------------------- |
| Skill Matching        | Precision / Recall / F1                 |
| Career Recommendation | Top-1 / Top-3 / Top-5 Accuracy          |
| Skill Gap             | Precision / Recall / F1                 |
| Matching Score        | So sánh score với ground truth (nếu có) |

Test case gợi ý cho Skill Normalizer + BERT:

```
"ReactJS" ↔ "React"
"SpringBoot" ↔ "Spring Boot"
"RESTful API" ↔ "REST API"
```

Scoring:

- Kết hợp exact match và BERT semantic match.
- Có thể sử dụng importance/required_level nếu dữ liệu tồn tại.
- Không được tự suy diễn giá trị khi các field này NULL.
- Quy tắc fallback phải được cấu hình rõ ràng.
