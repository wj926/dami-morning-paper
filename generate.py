#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
모닝논문 온디맨드 생성기.
  python generate.py <report_id>
흐름: DB 의 running 보고서 1건(intent) → codex exec(웹검색+grounded) → report.json 추출
      → render.py 로 리치 HTML 렌더 → reports/<uid>/<rid>.html 저장 → DB ready/failed.
codex 는 sandbox 끄고(--dangerously-bypass...) 실행, stdin 은 </dev/null 로 막아 hang 방지.
"""
import os, sys, json, re, shutil, subprocess, datetime, pathlib, traceback

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
OUT_ROOT = HERE / "reports"
CODEX_CANDIDATES = [shutil.which("codex"), "codex"]

import morning_db as db
import glossary as morning_glossary
import render

def _now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def _codex_bin():
    for c in CODEX_CANDIDATES:
        if c and os.path.exists(c):
            return c
    return "codex"

PROMPT_TMPL = """너는 교수/연구원을 위한 "모닝논문" 데일리 논문 다이제스트 생성기다. 사용자의 자연어 한 줄 의도를 받아 최근 AI 학회 논문을 웹검색으로 찾아 grounded 보고서 JSON 하나를 만든다.

사용자 의도(자연어 한 줄): "{intent}"
오늘 날짜: {today}
사용자 id: {uid}

규칙:
- 웹검색을 실제로 사용해 AI 탑티어 학회(NeurIPS/ICLR/ICML/AAAI/ACL/EMNLP/CVPR/CoRL/RSS) 위주로 찾는다. arXiv preprint 도 가능하나 venue 는 실제 확인. 짐작 금지.
- precision 우선: 정말 관련된 것만 채택, 무관은 제외.
- 의도가 넓으면 landscape(여러 갈래 1줄씩)를 5~6개로 크게 + 심화 카드 1편. 좁으면 심화 카드 2~3편 + landscape 3개로 축소. 넓이는 네가 판단.
- 의도가 너무 넓어 한 갈래로 좁혔다면 trend_one_liner 맨 앞에 "(입력이 넓어 ~로 좁혔습니다)" 한 줄을 붙여라.
- 수치/우위 주장은 evidence.source_sentence 로 근거. 확인 못한 수치는 verified=false.
- main_figure 는 이번엔 넣지 마라(생략). schematic(핵심 작동 흐름 도식)은 심화 카드에 가능하면 넣어라.
- 학술 용어/세부분야 jargon/benchmark/dataset/metric/method 이름 중 독자가 헷갈릴 만한 용어를 24~40개 골라 glossary 에 넣어라.
- 특히 영어로 남기는 용어, 약어, 논문 분야명, benchmark 이름, dataset 이름, simulator 이름, metric 이름, model family 이름은 적극적으로 glossary 에 넣어라.
- 설명은 마우스 hover 툴팁용이므로 1문장, 80자 안팎, 한국어로 쉽게 쓴다. transformer/RL/fine-tuning/LLM처럼 AI 일반 독자가 이미 아는 기초 용어도, 해당 문맥에서 세부 의미가 있으면 넣어도 된다.

아래 구조의 JSON "하나"만 ```json 코드블록으로 출력. 코드블록 밖 설명 금지.
{{
 "report_meta": {{"mockup_type":"content_deep_single","title_topic":"<주제 짧게>","mode_label":"<예: 넓게 지형 / 좁게 심화>","date":"{today}","user_id":"{uid}"}},
 "intake": {{"topic_query":"<의도 요약>"}},
 "trend_one_liner":"<오늘 한 줄 트렌드>",
 "landscape":[{{"cluster":"<갈래>","paper_short":"<약칭>","venue_year":"<예: NeurIPS 2024>","intuition":"<한 줄>"}}],
 "triage":{{"candidates_total":0,"included":0,"excluded":0}},
 "cards":[{{"paper_id":"<slug>","title":"<제목>","authors":"<A, B, et al.>","venue":"<학회>","year":2025,"url":"https://arxiv.org/abs/...","judgment":"pick_now","transition_one_liner":"기존: X -> 제안: Y | 의미: Z","lead_two_sentences":["<문장1>","<문장2>"],"how_it_works":"<심화 카드는 구체 메커니즘 4~6문장>","readout":{{"lineage":"<조상+바꾼것>","experiment":"<벤치/수치>","core_value":"<가치>","limitations":"<한계 또는 not stated>"}},"evidence":[{{"type":"metric","claim":"<주장>","value":"<값>","source_sentence":"<근거 문장>","verified":true}}],"schematic":{{"nodes":[{{"title":"<짧게>","sub":"<보조>"}}],"loop_label":"","note":""}}}}],
 "glossary":[{{"term":"<본문에 실제 등장하는 용어>","definition":"<쉽고 짧은 한국어 설명>"}}],
 "recommendation":{{"feedback_buttons":[{{"tag":"더 좁게","label":"<라벨>","effect":"<효과>"}},{{"tag":"더 넓게","label":"<라벨>","effect":"<효과>"}}],"explore_rec":"<탐색 추천>","verify_rec":"<검증 추천>"}},
 "validation":{{"grounded_only":true,"unverified_items":[]}}
}}
첫 카드는 how_it_works 를 풀로(심화), 나머지 카드는 how_it_works 를 짧게(1~2문장)."""

PLACEHOLDER_MARKERS = (
    "<주제", "<의도", "<예:", "<갈래", "<약칭", "<한 줄", "<문장",
    "<제목", "<A, B", "<학회", "<주장", "<값", "<근거", "<본문에 실제",
)


def _looks_like_prompt_template(data):
    raw = json.dumps(data, ensure_ascii=False)
    if any(m in raw for m in PLACEHOLDER_MARKERS):
        return True
    meta = data.get("report_meta") or {}
    title = str(meta.get("title_topic") or "")
    if "<" in title or ">" in title:
        return True
    cards = data.get("cards")
    if not isinstance(cards, list) or not cards:
        return True
    real_titles = [str(c.get("title") or "") for c in cards if isinstance(c, dict)]
    if not any(t and "<" not in t and ">" not in t for t in real_titles):
        return True
    return False


def extract_json(text):
    # codex 출력엔 (실제 보고서 블록 + 프롬프트 echo 블록)이 순서 섞여 들어온다.
    # report_meta 를 가진, 파싱되는 블록 중 가장 큰 것을 고른다(순서 무관).
    cands = []
    for b in re.findall(r"```json\s*(.*?)```", text, re.S):
        try:
            d = json.loads(b.strip())
            if isinstance(d, dict) and "report_meta" in d and not _looks_like_prompt_template(d):
                cands.append((len(b), d))
        except Exception:
            pass
    # fenced 가 없거나 못 고르면, 본문의 모든 균형 객체에서 report_meta 가진 최대 객체
    if not cands:
        for m in re.finditer(r"\{", text):
            s = m.start(); depth = 0
            for i in range(s, len(text)):
                if text[i] == "{": depth += 1
                elif text[i] == "}":
                    depth -= 1
                    if depth == 0:
                        try:
                            d = json.loads(text[s:i+1])
                            if isinstance(d, dict) and "report_meta" in d and not _looks_like_prompt_template(d):
                                cands.append((i - s, d))
                        except Exception:
                            pass
                        break
    if not cands:
        raise ValueError("no valid non-template report json in codex output")
    cands.sort(key=lambda x: -x[0])
    return cands[0][1]

def render_html(data, title):
    mtype = data.get("report_meta", {}).get("mockup_type", "content_deep_single")
    fn = render.RENDER.get(mtype, render.RENDER["content_deep_single"])
    html = render.head("모닝논문 · " + title) + fn(data)
    return morning_glossary.apply_glossary(html, data)

def main():
    rid = sys.argv[1]
    con = db.get_db()
    row = con.execute("SELECT id,user_id,intent FROM morning_reports WHERE id=?", (rid,)).fetchone()
    if not row:
        con.close(); print("no such report", rid); return
    uid, intent = row["user_id"], row["intent"]
    try:
        # dedup: 이 사용자가 이미 본 논문 제목을 모아 프롬프트에 제외 지시(매번 새 논문만).
        seen = []
        for rr in con.execute("SELECT report_json FROM morning_reports WHERE user_id=? AND status='ready' "
                              "ORDER BY created_at DESC LIMIT 30", (uid,)).fetchall():
            try:
                for c in (json.loads(rr["report_json"]) or {}).get("cards", []):
                    t = (c.get("title") or "").strip()
                    if t and t not in seen:
                        seen.append(t)
            except Exception:
                pass
        seen_block = ""
        if seen:
            seen_block = ("\n\n[이미 지난 브리핑에서 다룬 논문 — 다시 cards 에 넣지 마라. 매번 '새' 논문만 가져온다]:\n- "
                          + "\n- ".join(seen[:120]))
        prompt = PROMPT_TMPL.format(intent=intent.replace('"', "'"),
                                    today=datetime.date.today().isoformat(), uid=uid) + seen_block
        tmp = OUT_ROOT / uid
        tmp.mkdir(parents=True, exist_ok=True)
        codex = _codex_bin()
        # codex 는 node 스크립트라 node 가 PATH 에 있어야 함. 서비스 PATH 에 node 가 없을 수 있으므로
        # codex(=node) 가 있는 디렉토리를 PATH 앞에 붙인다.
        env = dict(os.environ)
        env["PATH"] = os.path.dirname(codex) + os.pathsep + env.get("PATH", "")
        final_path = tmp / (rid + ".final.txt")
        proc = subprocess.run(
            [codex, "exec", "--dangerously-bypass-approvals-and-sandbox",
             "--skip-git-repo-check", "-C", str(HERE), "-o", str(final_path), prompt],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=420, cwd=str(tmp), env=env)
        out = (proc.stdout or "") + "\n" + (proc.stderr or "")
        if final_path.exists():
            out += "\n" + final_path.read_text(encoding="utf-8", errors="replace")
        (tmp / (rid + ".codex.txt")).write_text(out, encoding="utf-8")  # 디버그/감사용 원시 출력
        if proc.returncode != 0 or re.search(r"\bERROR:\s*\{", out):
            raise RuntimeError("codex exec failed with code %s" % proc.returncode)
        data = extract_json(out)
        title = data.get("report_meta", {}).get("title_topic", intent[:30])
        html = render_html(data, title)
        out_path = tmp / (rid + ".html")
        out_path.write_text(html, encoding="utf-8")
        db.morning_set_result(con, rid, "ready", title,
                              json.dumps(data, ensure_ascii=False), str(out_path), "", _now())
        con.commit(); con.close()
        print("ready:", rid, "->", out_path)
    except Exception as ex:
        err = f"{type(ex).__name__}: {ex}\n{traceback.format_exc()[-800:]}"
        try:
            db.morning_set_result(con, rid, "failed", "", "{}", "", err[:1500], _now())
            con.commit()
        finally:
            con.close()
        print("failed:", rid, err[:300])
        sys.exit(1)

if __name__ == "__main__":
    main()
