# Ká»‹ch báº£n kiá»ƒm thá»­ toÃ n bá»™ há»‡ thá»‘ng CVision AI

## 1. Má»¥c Ä‘Ã­ch vÃ  pháº¡m vi

TÃ i liá»‡u nÃ y lÃ  ká»‹ch báº£n kiá»ƒm thá»­ tÃ­ch há»£p vÃ  nghiá»‡m thu cho toÃ n bá»™ há»‡ thá»‘ng:

`Frontend â†’ API Gateway â†’ User â†’ Workflow â†’ Parser/worker â†’ Matcher â†’ Advisor`

CV Builder vÃ  cÃ¡c worker liÃªn quan Ä‘Æ°á»£c kiá»ƒm thá»­ khi báº­t Compose profile `cv-builder`.
Ká»‹ch báº£n dÃ¹ng dá»¯ liá»‡u giáº£ láº­p, tÃ i khoáº£n test vÃ  mÃ´i trÆ°á»ng dev/staging riÃªng. KhÃ´ng dÃ¹ng
CV tháº­t, token tháº­t trong evidence hoáº·c log.

Má»—i ca pháº£i Ä‘Æ°á»£c ghi má»™t trong bá»‘n tráº¡ng thÃ¡i:

- `PASS`: káº¿t quáº£ thá»±c táº¿ khá»›p expected vÃ  cÃ³ evidence.
- `FAIL`: Ä‘Ã£ cháº¡y nhÆ°ng káº¿t quáº£ sai.
- `BLOCKED`: khÃ´ng thá»ƒ cháº¡y do dependency, migration, credential hoáº·c service chÆ°a triá»ƒn khai.
- `NOT_RUN`: chÆ°a Ä‘Æ°á»£c thá»±c thi.

Health check, unit test hoáº·c mock test khÃ´ng Ä‘Æ°á»£c ghi lÃ  E2E PASS.

## 2. Äiá»u kiá»‡n trÆ°á»›c khi cháº¡y

### 2.1. MÃ´i trÆ°á»ng

- Windows, PowerShell, Docker Desktop Linux containers, Docker Compose v2.
- Node.js 20+, Python 3.11+.
- CÃ¡c file `.env` Ä‘Æ°á»£c táº¡o tá»« `.env.example` trong mÃ´i trÆ°á»ng dev; khÃ´ng commit hoáº·c in secret.
- Supabase/Auth, PostgREST/RPC, RabbitMQ, object storage vÃ  provider LLM dÃ¹ng project/bucket test.
- CÃ³ model Matcher táº¡i `.local/models/multilingual-e5-small` náº¿u build Matcher tá»« source.
- CÃ³ cÃ¡c fixture tá»‘i thiá»ƒu: PDF text, PDF nhiá»u trang, DOCX cÃ³ báº£ng, file sai Ä‘á»‹nh dáº¡ng,
  file rá»—ng, file vÆ°á»£t 10 MB, CV/JD tiáº¿ng Viá»‡t vÃ  tiáº¿ng Anh.

### 2.2. Khá»Ÿi Ä‘á»™ng

```powershell
./scripts/start-docker.ps1
docker compose ps
docker compose up --wait
```

Náº¿u kiá»ƒm thá»­ CV Builder:

```powershell
docker compose --profile cv-builder up -d --build
docker compose ps
```

Kiá»ƒm tra tá»‘i thiá»ƒu:

```powershell
Invoke-WebRequest http://127.0.0.1:8080/health
Invoke-WebRequest http://127.0.0.1:3000/health
Invoke-WebRequest http://127.0.0.1:8002/actuator/health
Invoke-WebRequest http://127.0.0.1:8001/ready
docker compose logs --tail 100 gateway user-service workflow parser parser-worker matcher advisor
```

TrÆ°á»›c khi cháº¡y nghiá»‡p vá»¥, xÃ¡c nháº­n cÃ¡c migration/RPC cáº§n thiáº¿t Ä‘Ã£ cÃ³ trong mÃ´i trÆ°á»ng test,
Ä‘áº·c biá»‡t parser, workflow outbox/history, matcher vÃ  Advisor/CV Builder náº¿u cÃ¡c luá»“ng Ä‘Ã³ Ä‘Æ°á»£c
báº­t. KhÃ´ng tá»± Ã¡p migration lÃªn production trong lÃºc cháº¡y test.

## 3. Bá»™ kiá»ƒm thá»­ tá»± Ä‘á»™ng trÆ°á»›c E2E

Cháº¡y tá»« thÆ° má»¥c tÆ°Æ¡ng á»©ng:

```powershell
Set-Location services/1.api-gateway; npm ci; npm test
Set-Location ../2.workflow-orchestrator; npm ci; npm test
Set-Location ../4.document_parser-service; python -m pip install -r requirements.txt; python -m pytest -q
Set-Location ../5.matching_gap-analysis; python -m pip install -r requirements.txt; python -m pytest -q
Set-Location ../6.advisor_chatbot-service; python -m pip install -r requirements.txt; python -m pytest -q
Set-Location ../7.cv-builder-service; python -m pip install -r requirements.txt; python -m pytest -q
Set-Location ../../frontend; npm ci; npm test; npm run typecheck; npm run build
```

Káº¿t quáº£ cá»§a nhÃ³m nÃ y Ä‘Æ°á»£c ghi riÃªng theo service. Náº¿u má»™t service khÃ´ng cÃ³ script tÆ°Æ¡ng á»©ng,
ghi `NOT_RUN` thay vÃ¬ tá»± suy Ä‘oÃ¡n lá»‡nh.

## 4. Ma tráº­n ká»‹ch báº£n E2E chÃ­nh

### E2E-01 â€” Health, routing vÃ  readiness

**Tiá»n Ä‘iá»u kiá»‡n:** stack Ä‘Ã£ khá»Ÿi Ä‘á»™ng.

**Thá»±c hiá»‡n:**

1. Má»Ÿ `http://127.0.0.1:8080`.
2. Gá»i health cá»§a Frontend vÃ  Gateway.
3. Gá»i readiness cá»§a Workflow, Parser vÃ  kiá»ƒm tra tráº¡ng thÃ¡i worker/Matcher.
4. Gá»i má»™t route khÃ´ng tá»“n táº¡i vÃ  má»™t route `/internal/*` qua Gateway.

**Expected:** trang web táº£i Ä‘Æ°á»£c; health tráº£ 200; readiness chá»‰ 200 khi dependency sáºµn sÃ ng;
route khÃ´ng tá»“n táº¡i tráº£ lá»—i chuáº©n; route internal khÃ´ng bá»‹ expose qua Gateway.

### E2E-02 â€” ÄÄƒng kÃ½, Ä‘Äƒng nháº­p, refresh vÃ  Ä‘Äƒng xuáº¥t

**Thá»±c hiá»‡n:** táº¡o tÃ i khoáº£n test báº±ng email ngáº«u nhiÃªn; Ä‘Äƒng nháº­p; gá»i session/me; refresh;
Ä‘Äƒng xuáº¥t; gá»i láº¡i endpoint cáº§n xÃ¡c thá»±c.

**Expected:** nháº­n access token vÃ  refresh cookie HttpOnly; refresh khÃ´ng táº¡o nhiá»u request
trÃ¹ng khi gá»i Ä‘á»“ng thá»i; sau logout access/session khÃ´ng cÃ²n dÃ¹ng Ä‘Æ°á»£c; token khÃ´ng xuáº¥t hiá»‡n
trong localStorage, log hoáº·c response ngoÃ i contract.

### E2E-03 â€” Upload CV há»£p lá»‡ vÃ  Ä‘á»c káº¿t quáº£

**Thá»±c hiá»‡n:** Ä‘Äƒng nháº­p, upload PDF há»£p lá»‡ qua UI hoáº·c Gateway, chá» workflow báº±ng polling cÃ³
deadline; Ä‘á»c extraction theo Ä‘Ãºng `cvId` vÃ  `taskId`.

**Expected:** upload Ä‘Æ°á»£c gáº¯n owner; táº¡o workflow chá»‰ má»™t láº§n vá»›i cÃ¹ng idempotency key;
tráº¡ng thÃ¡i Ä‘i qua cÃ¡c bÆ°á»›c há»£p lá»‡ (`PENDING/QUEUED/RUNNING/REVIEW/COMPLETED` tÃ¹y runtime);
result cÃ³ cáº¥u trÃºc CV, skill, source/citation há»£p lá»‡; khÃ´ng cÃ³ skill/kinh nghiá»‡m bá»‹a thÃªm.

### E2E-04 â€” XÃ¡c nháº­n extraction vÃ  matching khÃ´ng cÃ³ JD

**Thá»±c hiá»‡n:** xem extraction, sá»­a má»™t trÆ°á»ng há»£p lá»‡, xÃ¡c nháº­n Ä‘Ãºng revision; chá»n career Ä‘Ã£
Ä‘Æ°á»£c phÃ©p trong catalog; khá»Ÿi cháº¡y matching career-reference.

**Expected:** báº£n gá»‘c Ä‘Æ°á»£c giá»¯; revision má»›i Ä‘Æ°á»£c táº¡o; submit revision cÅ© bá»‹ tá»« chá»‘i;
matching chá»‰ cháº¡y sau xÃ¡c nháº­n; káº¿t quáº£ cÃ³ score, evidence, career recommendation vÃ  skill gap
gáº¯n Ä‘Ãºng CV revision.

### E2E-05 â€” Matching CV + JD

**Thá»±c hiá»‡n:** upload CV vÃ  JD há»£p lá»‡; xÃ¡c nháº­n cáº£ nguá»“n cáº§n thiáº¿t; cháº¡y specific-JD matching;
Ä‘á»c káº¿t quáº£ vÃ  lá»‹ch sá»­.

**Expected:** mode Ä‘Æ°á»£c backend xÃ¡c Ä‘á»‹nh lÃ  `specific_jd`; JD Ä‘Æ°á»£c dÃ¹ng lÃ m nguá»“n chÃ­nh;
result cÃ³ matched/missing skills vÃ  evidence; thay, bá» hoáº·c upload láº¡i JD táº¡o phiÃªn báº£n má»›i;
khÃ´ng dÃ¹ng láº¡i káº¿t quáº£ cá»§a phiÃªn báº£n trÆ°á»›c.

### E2E-06 â€” Chat theo context Ä‘Ã£ phÃ¢n tÃ­ch

**Thá»±c hiá»‡n:** táº¡o chat context cho CV/matching Ä‘Ã£ hoÃ n thÃ nh; gá»­i cÃ¢u há»i liÃªn quan skill gap;
Ä‘á»c response vÃ  lá»‹ch sá»­; thá»­ reconnect náº¿u cÃ³ streaming.

**Expected:** cÃ¢u tráº£ lá»i dÃ¹ng Ä‘Ãºng context cá»§a owner vÃ  revision; khÃ´ng tráº£ lá»i nhÆ° dá»¯ liá»‡u
chung chung khi context cÃ³ evidence; streaming cÃ³ chunk káº¿t thÃºc Ä‘Ãºng; reconnect khÃ´ng gá»­i
trÃ¹ng message; dá»¯ liá»‡u chÆ°a hoÃ n táº¥t khÃ´ng bá»‹ coi lÃ  quyáº¿t Ä‘á»‹nh Ä‘Ã£ lÆ°u.

### E2E-07 â€” Lá»‹ch sá»­ vÃ  xÃ³a dá»¯ liá»‡u

**Thá»±c hiá»‡n:** má»Ÿ history; Ä‘á»c CV/result; xÃ³a má»™t CV hoáº·c workflow; refresh history; thá»­ Ä‘á»c
resource Ä‘Ã£ xÃ³a báº±ng URL cÅ©.

**Expected:** chá»‰ owner tháº¥y dá»¯ liá»‡u; xÃ³a yÃªu cáº§u xÃ¡c nháº­n; resource biáº¿n máº¥t khá»i history;
object, result, cache, outbox/chat phá»¥ thuá»™c Ä‘Æ°á»£c dá»n theo contract; worker/message Ä‘áº¿n muá»™n
khÃ´ng tÃ¡i táº¡o dá»¯ liá»‡u.

### E2E-08 â€” CV Builder: GitHub/repo Ä‘áº¿n PDF

**Tiá»n Ä‘iá»u kiá»‡n:** báº­t `cv-builder`, Ã¡p migration test cáº§n thiáº¿t, GitHub App test vÃ  storage
private Ä‘Ã£ cáº¥u hÃ¬nh.

**Thá»±c hiá»‡n:** liÃªn káº¿t GitHub test; láº¥y repository; táº¡o collection job; kiá»ƒm tra evidence;
xÃ¡c nháº­n skill/project; táº¡o draft; chá»‰nh profile/template; preview; approve; generate/export;
táº£i PDF; má»Ÿ láº¡i lá»‹ch sá»­.

**Expected:** job kiá»ƒm tra owner/quyá»n vÃ  pin HEAD/SHA; evidence cÃ³ citation; khÃ´ng gá»­i code/diff
hoáº·c token khÃ´ng cáº§n thiáº¿t cho LLM; draft/version/approval Ä‘Ãºng thá»© tá»±; preview khÃ´ng tá»± approve;
PDF chá»‰ táº£i Ä‘Æ°á»£c khi completed, approved vÃ  source/version cÃ²n há»£p lá»‡; PDF tráº£ `no-store` vÃ 
khÃ´ng lÃ m lá»™ object key.

### E2E-09 â€” Admin vÃ  phÃ¢n quyá»n

**Tiá»n Ä‘iá»u kiá»‡n:** tÃ i khoáº£n admin test riÃªng.

**Thá»±c hiá»‡n:** admin Ä‘á»c overview, user stats, matcher catalog/stats, service stats/audit;
tÃ i khoáº£n thÆ°á»ng thá»­ cÃ¡c route admin; thá»­ truy cáº­p resource cá»§a user khÃ¡c.

**Expected:** admin há»£p lá»‡ truy cáº­p Ä‘Æ°á»£c Ä‘Ãºng scope; user thÆ°á»ng nháº­n 403; resource khÃ¡c owner
tráº£ 404/403 theo contract; khÃ´ng cÃ³ PII hoáº·c token trong audit/log.

## 5. Ká»‹ch báº£n lá»—i vÃ  báº£o máº­t báº¯t buá»™c

| ID | Thao tÃ¡c | Expected |
|---|---|---|
| NEG-01 | KhÃ´ng JWT, JWT sai chá»¯ kÃ½, háº¿t háº¡n | 401; khÃ´ng ghi dá»¯ liá»‡u |
| NEG-02 | Origin/CSRF sai, method khÃ´ng há»— trá»£, body quÃ¡ lá»›n | 403/400/413 theo contract |
| NEG-03 | User A Ä‘á»c/sá»­a/xÃ³a CV cá»§a User B | KhÃ´ng lá»™ tá»“n táº¡i hoáº·c ná»™i dung |
| NEG-04 | Upload TXT, file rá»—ng, signature giáº£, PDF/DOCX há»ng | Tá»« chá»‘i cÃ³ error code; khÃ´ng gá»i LLM |
| NEG-05 | Upload vÆ°á»£t 10 MB hoáº·c DOCX nÃ©n báº¥t thÆ°á»ng | Dá»«ng á»Ÿ giá»›i háº¡n; khÃ´ng gÃ¢y tÄƒng RAM khÃ´ng giá»›i háº¡n |
| NEG-06 | CV/JD chá»©a prompt injection hoáº·c HTML/script | KhÃ´ng thá»±c thi chá»‰ dáº«n; output khÃ´ng tá»± thÃªm facts; UI escape ná»™i dung |
| NEG-07 | JD lá»—i hoáº·c thiáº¿u xÃ¡c nháº­n CV | KhÃ´ng fallback Ã¢m tháº§m sang career-reference |
| NEG-08 | Gá»­i trÃ¹ng idempotency key/requestId | Tráº£ cÃ¹ng káº¿t quáº£/task; khÃ´ng táº¡o báº£n ghi thá»© hai |
| NEG-09 | Gá»­i revision/version cÅ© sau khi Ä‘Ã£ cÃ³ báº£n má»›i | Conflict/reject; khÃ´ng ghi Ä‘Ã¨ báº£n má»›i |
| NEG-10 | Truy cáº­p PDF chÆ°a approve, sai owner hoáº·c source Ä‘Ã£ Ä‘á»•i | Tá»« chá»‘i; khÃ´ng Ä‘á»c storage |
| NEG-11 | Gá»i `/internal/*` hoáº·c RPC báº±ng client public | KhÃ´ng Ä‘Æ°á»£c Gateway route/proxy |
| NEG-12 | Cá»‘ chÃ¨n host/upstream tÃ¹y Ã½ vÃ o request | Bá»‹ allowlist cháº·n |

## 6. Äá»™ tin cáº­y vÃ  tÃ¬nh huá»‘ng báº¥t Ä‘á»“ng bá»™

Thá»±c hiá»‡n trÃªn mÃ´i trÆ°á»ng test cÃ³ thá»ƒ khÃ´i phá»¥c vÃ  ghi timestamp theo `workflowId`:

1. Táº¯t worker sau khi job Ä‘Æ°á»£c nháº­n: job khÃ´ng máº¥t; restart worker tiáº¿p tá»¥c hoáº·c chuyá»ƒn
   terminal failure theo retry budget.
2. LÃ m Parser/LLM timeout, 429, 5xx: retry cÃ³ giá»›i háº¡n/backoff; háº¿t retry táº¡o `FAILED` vÃ 
   failure event Ä‘Ãºng má»™t láº§n.
3. Ngáº¯t broker trÆ°á»›c vÃ  sau publish: outbox Ä‘Æ°á»£c publish láº¡i vá»›i eventId á»•n Ä‘á»‹nh; consumer
   xá»­ lÃ½ duplicate idempotent.
4. Ngáº¯t DB trong lÃºc lÆ°u result + outbox: cáº£ transaction rollback; khÃ´ng cÃ³ success event má»“ cÃ´i.
5. Hai worker claim cÃ¹ng job: chá»‰ má»™t lease há»£p lá»‡ vÃ  má»™t terminal result.
6. Gá»­i result cÅ© sau khi táº¡o revision/attempt má»›i: result cÅ© bá»‹ bá» qua.
7. XÃ³a owner trong khi worker Ä‘ang cháº¡y: job muá»™n bá»‹ cháº·n vÃ  dá»¯ liá»‡u phá»¥ thuá»™c Ä‘Æ°á»£c dá»n.

Evidence báº¯t buá»™c gá»“m state history, retry/attempt, eventId, outbox status vÃ  log Ä‘Ã£ loáº¡i bá»
PII; khÃ´ng lÆ°u body CV, prompt, token, signed URL hoáº·c object key.

## 7. Kiá»ƒm thá»­ giao diá»‡n báº±ng Playwright

Cháº¡y tá»« `frontend` sau khi stack Ä‘Ã£ sáºµn sÃ ng:

```powershell
npm run test:e2e
```

Kiểm thử API qua Gateway thật dùng project riêng:

```powershell
npm run test:e2e:system
```

Các ca cần xác thực/mutation chỉ bật khi đã chuẩn bị tài khoản và fixture test:

```powershell
$env:E2E_ACCESS_TOKEN = '<JWT-test>'
$env:E2E_RUN_MUTATIONS = '1'
$env:E2E_CV_PATH = 'D:\fixtures\cv-test.pdf'
$env:E2E_JD_PATH = 'D:\fixtures\jd-test.pdf'
npm run test:e2e:system
```

Không ghi JWT hoặc đường dẫn chứa dữ liệu cá nhân vào log, commit hay evidence.

Tá»‘i thiá»ƒu pháº£i cÃ³ cÃ¡c nhÃ³m: landing/public demo; auth; upload CV/JD; loading/error/retry;
review/confirm; matching hai mode; history/delete; chat; GitHub/CV Builder; admin; mobile;
light/dark; keyboard focus; reduced motion; khÃ´ng trÃ n ngang. Test UI pháº£i phÃ¢n biá»‡t dá»¯ liá»‡u
mock vá»›i API tháº­t vÃ  khÃ´ng fallback sang mock khi API tháº­t lá»—i.

## 8. Hiá»‡u nÄƒng vÃ  cháº¥t lÆ°á»£ng AI

- Cháº¡y 10 phiÃªn test báº±ng fixture, gá»“m hai mode vÃ  cÃ¡c cáº·p ngÃ´n ngá»¯ Viá»‡tâ€“Viá»‡t,
  Anhâ€“Anh, Viá»‡tâ€“Anh, Anhâ€“Viá»‡t.
- Ghi thá»i gian upload, queue, parse, matching, chat/PDF vÃ  tá»•ng thá»i gian mÃ¡y xá»­ lÃ½;
  loáº¡i thá»i gian ngÆ°á»i dÃ¹ng chá» Ä‘á»ƒ xÃ¡c nháº­n.
- BÃ¡o cÃ¡o median vÃ  p95, sá»‘ retry, timeout, quota vÃ  lá»—i provider. KhÃ´ng dÃ¹ng benchmark mock
  Ä‘á»ƒ káº¿t luáº­n latency E2E tháº­t.
- Vá»›i matching/skill gap, cháº¡y bá»™ ground truth riÃªng vÃ  ghi precision, recall, F1,
  Top-1/Top-3/Top-5. Má»—i thay Ä‘á»•i model hoáº·c trá»ng sá»‘ pháº£i lÆ°u baseline Ä‘á»ƒ so sÃ¡nh.

## 9. Biá»ƒu máº«u ghi káº¿t quáº£

| TrÆ°á»ng | Ná»™i dung |
|---|---|
| Test ID | VÃ­ dá»¥ `E2E-03` |
| Thá»i Ä‘iá»ƒm/commit | SHA hoáº·c phiÃªn báº£n build |
| MÃ´i trÆ°á»ng | local/staging, cáº¥u hÃ¬nh provider test |
| Input | TÃªn fixture vÃ  revision/attempt, khÃ´ng ghi ná»™i dung PII |
| Expected/Actual | Káº¿t quáº£ mong Ä‘á»£i vÃ  thá»±c táº¿ |
| Status | PASS/FAIL/BLOCKED/NOT_RUN |
| Evidence | requestId/workflowId, screenshot, log Ä‘Ã£ lá»c, state/event |
| Issue | Link issue hoáº·c mÃ´ táº£ lá»—i tÃ¡i hiá»‡n |

TiÃªu chÃ­ nghiá»‡m thu: toÃ n bá»™ E2E-01 Ä‘áº¿n E2E-09 vÃ  NEG-01 Ä‘áº¿n NEG-12 pháº£i `PASS`; khÃ´ng cÃ³
`BLOCKED` bá»‹ ghi thay thÃ nh `PASS`; cÃ¡c ca Ä‘á»™ tin cáº­y pháº£i chá»©ng minh khÃ´ng máº¥t, trÃ¹ng hoáº·c
lá»™ dá»¯ liá»‡u; hiá»‡u nÄƒng vÃ  AI quality pháº£i bÃ¡o sá»‘ Ä‘o thá»±c táº¿ cÃ¹ng giá»›i háº¡n Ä‘o.



