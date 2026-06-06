#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
모닝논문 새벽 자동생성 (키워드 기반). systemd timer 가 매일 새벽 2시에 부른다.

대상 = 구독중(morning_sub != 0) AND 키워드 있는 사람
       (고정 키워드 morning_interest 또는 그날 요청 morning_next.text 중 하나라도).
각 대상마다 intent(키워드 합침) -> running row(morning_reports) -> generate.py 순차 실행.
키워드 없는 사람 / 구독 끈 사람은 스킵 (생성 안 함).

flock 으로 수동 실행과 타이머 중복을 차단한다.
실제 codex 호출은 generate.py 가 sandbox 끄고 수행.
"""
import sys, uuid, fcntl, subprocess, datetime, pathlib

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import morning_db as db

GEN = str(HERE / "generate.py")
PY = sys.executable  # 이 스크립트를 부른 파이썬으로 자식도 실행
LOGDIR = HERE / "cron_logs"; LOGDIR.mkdir(exist_ok=True)
LOCK = str(HERE / ".morning_cron.lock")
DATE = datetime.date.today().isoformat()


def log(msg):
    line = "[%s] %s" % (datetime.datetime.now().strftime("%H:%M:%S"), msg)
    print(line, flush=True)
    with (LOGDIR / (DATE + ".log")).open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def now_str():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def build_intent(kws, nxtext, n):
    parts = []
    if kws:
        parts.append("관심 분야 키워드: " + ", ".join(kws) + ".")
    if nxtext:
        parts.append("오늘 특별히 보고 싶은 것: " + nxtext + ".")
    parts.append("최신(가능하면 2025~2026) 논문 위주로, 심화 카드 %d편." % n)
    return (" ".join(parts))[:300]


def main():
    lockf = open(LOCK, "w")
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("morning_cron: already running, exit"); return

    log("=== morning cron start date=%s ===" % DATE)
    con = db.get_db()
    sub = {r["user_id"]: r["subscribed"] for r in con.execute("SELECT user_id,subscribed FROM morning_sub")}
    interest = db.morning_interest_all(con)
    users = {x["id"]: x["name"] for x in db.list_users()}

    targets = []
    for uid, name in users.items():
        if sub.get(uid, 1) == 0:                       # 행 없으면 기본 구독
            log("skip %s: 구독 꺼짐" % name); continue
        kws = interest.get(uid) or []
        nr = con.execute("SELECT text,n_papers FROM morning_next WHERE user_id=? "
                         "ORDER BY updated_at DESC LIMIT 1", (uid,)).fetchone()
        nxtext = (nr["text"].strip() if nr and nr["text"] else "")
        n = (nr["n_papers"] if nr and nr["n_papers"] else 2)
        if not kws and not nxtext:
            log("skip %s: 키워드 없음" % name); continue
        targets.append((uid, name, kws, nxtext, n))

    log("대상 %d명: %s" % (len(targets), ", ".join(t[1] for t in targets) or "(없음)"))
    ok = fail = 0
    for uid, name, kws, nxtext, n in targets:
        if db.morning_running_count(con, uid) >= 1:
            log("skip %s: 이미 running 보고서 있음" % name); continue
        intent = build_intent(kws, nxtext, n)
        rid = "mr" + uuid.uuid4().hex[:12]
        db.morning_create_running(con, rid, uid, intent, now_str()); con.commit()
        log(">> %s rid=%s intent=%s" % (name, rid, intent[:90]))
        try:
            r = subprocess.run([PY, GEN, rid], stdin=subprocess.DEVNULL,
                               capture_output=True, text=True, timeout=600)
            tail = (r.stdout or "").strip().splitlines()
            log("   %s rc=%d %s" % (name, r.returncode, tail[-1] if tail else ""))
            if r.returncode == 0:
                ok += 1
                # 그날 요청(morning_next)은 1회성 — 생성에 썼으면 소비(삭제). 고정 키워드는 유지.
                if nxtext:
                    con.execute("DELETE FROM morning_next WHERE user_id=?", (uid,)); con.commit()
                    log("   %s 그날요청 소비(삭제)" % name)
            else:
                fail += 1
        except Exception as ex:
            log("   %s EXC %s" % (name, str(ex)[:140])); fail += 1

    # 무인 점검: 결과를 관리자 알림으로 남긴다(관리자가 아침에 자동 확인).
    if targets:
        msg = "어젯밤 모닝논문 자동생성: 성공 %d명%s" % (ok, (", 실패 %d명" % fail) if fail else "")
    else:
        msg = "어젯밤 모닝논문: 키워드 등록자가 없어 생성 대상이 없었습니다."
    try:
        con.execute("INSERT INTO notifications(id,ord,to_role,to_id,from_id,kind,title,link,is_new,created_at) "
                    "VALUES(?,?,?,?,?,?,?,?,1,datetime('now','localtime'))",
                    ("nt" + uuid.uuid4().hex[:8], db.next_ord(con, "notifications"),
                     "admin", None, "system", "모닝논문", msg, "#/morning"))
        con.commit()
        log("관리자 알림: " + msg)
    except Exception as ex:
        log("알림 생성 실패: " + str(ex)[:120])

    con.close()
    log("=== morning cron END ok=%d fail=%d ===" % (ok, fail))


if __name__ == "__main__":
    main()
