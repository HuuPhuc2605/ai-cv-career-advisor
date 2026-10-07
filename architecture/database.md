
 # Database Architecture
## 1. Tổng quan

Hệ thống dùng **một PostgreSQL dùng chung** cho toàn bộ service nghiệp vụ (không tách DB theo từng service — phù hợp quy mô đồ án). Ranh giới trách nhiệm được giữ ở mức **logic**: mỗi bảng chỉ có đúng 1 service được phép ghi (write owner), các service khác chỉ được đọc (xem mục 3).

**Không dùng Vector DB / pgvector** cho phiên bản hiện tại (đã pivot sang BERT + Rule-based Matching — xem ADR-004). `cv_analyses` không còn cột `embedding`.

## 2. Nhóm bảng theo domain (theo `data.sql`)

| Domain              | Bảng                                                        |
| ---------------------- | ---------------------------------------------------------------- |
| User & Auth              | `roles`, `users`, `user_profiles`                                    |
| CV                          | `cvs`, `cv_analyses`                                                    |
| Skill                          | `skills`, `user_skills`                                                   |
| Career                           | `careers`, `career_skills`                                                  |
| Kết quả Matching                    | `career_recommendations`, `skill_gaps`                                       |
| Learning Path                           | `learning_paths`, `learning_path_items`                                        |
| Chat                                       | `chat_sessions`, `chat_messages`                                                 |

## 3. Quyền sở hữu bảng theo service

| Bảng                       | Ghi (owner)                       | Đọc (consumer)                                      |
| ------------------------------ | ------------------------------------ | -------------------------------------------------------- |
| `roles`, `users`, `user_profiles` | User Service                            | API Gateway (gián tiếp qua User Service), Advisor Chatbot (đọc `user_profiles`) |
| `cvs`                                | Document Parser Service                    | Workflow Orchestrator (kiểm tra tồn tại)                        |
| `cv_analyses`                          | Workflow Orchestrator (status) + Document Parser Service (extracted_data) | Matcher & Gap Analysis, Advisor Chatbot |
| `skills`                                  | (seed/admin, ngoài phạm vi 5 service)      | Document Parser (chuẩn hoá), Matcher & Gap Analysis           |
| `user_skills`                               | Matcher & Gap Analysis Service                | Advisor Chatbot (gián tiếp qua context)                          |
| `careers`, `career_skills`                    | (seed/admin, ngoài phạm vi 5 service)        | Matcher & Gap Analysis Service                                     |
| `career_recommendations`, `skill_gaps`          | Matcher & Gap Analysis Service                  | Advisor Chatbot, Workflow Orchestrator (chỉ đọc để trả về client)   |
| `learning_paths`, `learning_path_items`           | (ngoài phạm vi 5 service đang chi tiết hoá — cần bổ sung service riêng nếu triển khai) | — |
| `chat_sessions`, `chat_messages`                     | Advisor Chatbot Service                            | — |

> Nguyên tắc: một service **không được** ghi vào bảng mà nó không phải owner, kể cả khi có quyền đọc — xem thêm mục "Data Contract" trong `contract.md` của từng service.

## 4. ERD (rút gọn theo quan hệ trong `data.sql`)

```
roles ──< users ──< user_profiles >── careers
                │
                ├──< cvs ──< cv_analyses
                │
                ├──< user_skills >── skills >── career_skills >── careers
                │
                ├──< career_recommendations >── careers
                │         │
                │         └──< skill_gaps >── skills
                │
                ├──< learning_paths >── careers
                │         └──< learning_path_items >── skills
                │
                └──< chat_sessions >── cvs
                          └──< chat_messages
```

## 5. Ghi chú thay đổi kiến trúc

- `cv_analyses.embedding` (kiểu `vector`) đã **bị loại bỏ** khỏi thiết kế — Document Parser chỉ lưu `extracted_data` (json) đã qua Skill Normalization.
- Không cần extension `pgvector` hay Vector DB ngoài (Pinecone/Milvus/Weaviate) cho phiên bản đồ án hiện tại.
- Semantic matching (BERT) tính **on-demand** trong Matcher & Gap Analysis Service, không lưu vector vào PostgreSQL.
