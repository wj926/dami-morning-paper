# dami-morning-paper

키워드 기반 **데일리 논문 다이제스트**. 사람마다 관심 키워드를 등록해 두면, 매일 새벽 그 키워드로 최신 AI 학회 논문을 웹검색해 "성실한 학생의 브리핑" 형태 보고서로 정리해 준다. 메타데이터 나열이 아니라 "읽을 논문을 30초~2분 안에 고르게" 하는 줄글 브리핑을 지향한다.

> 통합 연구실 관리 시스템의 모닝논문 모듈을 독립 패키지로 떼어내 **익명화**한 데모판입니다. 실데이터는 포함하지 않습니다(데모 유저 = `연구원1~13` / `데모관리자`).

## 동작 흐름

1. 사람이 **관심 키워드**(고정) + **그날만 요청**(선택)을 등록
2. 새벽 2시 cron 이 **구독중 + 키워드 있는 사람**만 추려
3. 각자 키워드를 한 줄 의도(intent)로 합쳐 **codex CLI** 로 웹검색 + grounded 보고서 JSON 생성
4. 리치 HTML 로 렌더, **이미 본 논문은 제외**(dedup)
5. 결과(성공/실패/대상 0명)를 **관리자 알림**으로 통보

## 구성

| 파일 | 역할 |
|---|---|
| `generate.py` | 보고서 1건 생성: 키워드 intent → codex 웹검색 → grounded JSON → HTML |
| `cron.py` | 새벽 자동 생성: 구독·키워드 게이팅, 순차 실행, dedup, 그날 요청 1회 소비, 결과 알림 |
| `render.py` | 보고서 JSON → 리치 HTML 렌더러 |
| `glossary.py` | 학술 용어 hover 툴팁 주입 |
| `morning_db.py` | sqlite 스키마 + 헬퍼 (키워드/구독/보고서/알림) |
| `web/morning_page.html` | 키워드 입력·구독·등록 현황판 UI (통합 앱의 `/api/morning/*` 라우트 기준 프런트엔드 예시) |
| `systemd/` | 새벽 2시 자동화 timer/service 예시 |

## 요구 사항

- Python 3.9+ (표준 라이브러리만 사용)
- [codex CLI](https://github.com/openai/codex) — 웹검색 가능한 에이전트 CLI. 실제 보고서 생성에 필요.

## 빠른 시작

```bash
# 1) DB 초기화 (데모 유저 시드)
python morning_db.py

# 2) 한 사람에게 키워드 등록 + running 보고서 row 생성
python - <<'PY'
import morning_db as db, uuid, datetime
con = db.get_db()
now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
db.morning_interest_set(con, "m01", ["diffusion policy", "world model"], now)
rid = "mr" + uuid.uuid4().hex[:12]
db.morning_create_running(con, rid, "m01",
    "관심 분야 키워드: diffusion policy, world model. 최신 논문 위주로, 심화 카드 2편.", now)
con.commit(); con.close()
print("report id:", rid)
PY

# 3) 생성 (codex CLI 필요, 약 2분) → reports/m01/<rid>.html
python generate.py <rid>

# 4) 새벽 자동 생성 전체 흐름을 수동으로 한 번
python cron.py
```

## 새벽 2시 자동화

`systemd/morning-paper.timer` + `morning-paper.service` 를 user systemd 에 등록하면 매일 새벽 2시에 `cron.py` 가 돈다(`OnCalendar=*-*-* 02:00:00`, `Persistent=true`). 경로는 설치 위치에 맞게 수정한다.

## 설계 메모

- **precision > recall**: 정말 관련된 논문만. 키워드가 넓으면 codex 가 좁히고 노트를 남긴다.
- **AI 탑티어 학회 위주**: NeurIPS/ICLR/ICML/AAAI/ACL/EMNLP/CVPR/CoRL/RSS. arXiv preprint 도 venue 확인 후 포함.
- **grounded only**: 수치/우위 주장은 근거 문장으로, 확인 못한 값은 `verified=false`.
- **dedup**: 사람별 과거 보고서의 논문 제목을 모아 프롬프트에서 제외해 매번 새 논문만.

## 라이선스
MIT
