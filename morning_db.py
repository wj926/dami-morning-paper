#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
모닝논문 독립 패키지용 경량 DB (sqlite). users + morning_* 테이블만 담는다.
원본(통합 ERP)의 db.py 에서 모닝논문에 필요한 스키마/헬퍼만 떼어내 익명화한 버전.
데모 유저는 연구원1~13 / 데모관리자로 시드한다(실데이터 없음).
"""
import sqlite3, json, pathlib

DB_PATH = pathlib.Path(__file__).resolve().parent / "morning.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id TEXT PRIMARY KEY, name TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'researcher', is_active INTEGER NOT NULL DEFAULT 1);

-- 사람별 온디맨드/자동 생성 보고서
CREATE TABLE IF NOT EXISTS morning_reports(
  id TEXT PRIMARY KEY, user_id TEXT NOT NULL, intent TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'running', title_topic TEXT NOT NULL DEFAULT '',
  report_json TEXT NOT NULL DEFAULT '{}', html_path TEXT NOT NULL DEFAULT '',
  error_text TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL);

-- 사람별 고정 관심 키워드(한 번 적어두면 매일 새벽 생성에 반영)
CREATE TABLE IF NOT EXISTS morning_interest(
  user_id TEXT PRIMARY KEY, keywords TEXT NOT NULL DEFAULT '[]', updated_at TEXT NOT NULL DEFAULT '');

-- 구독(끄면 새벽 생성 제외). 행 없으면 기본 구독.
CREATE TABLE IF NOT EXISTS morning_sub(
  user_id TEXT PRIMARY KEY, subscribed INTEGER NOT NULL DEFAULT 1, updated_at TEXT NOT NULL DEFAULT '');

-- 그날만 요청(1회성, 생성에 쓰면 소비)
CREATE TABLE IF NOT EXISTS morning_next(
  user_id TEXT NOT NULL, topic_slug TEXT NOT NULL DEFAULT '', text TEXT NOT NULL DEFAULT '',
  chips TEXT NOT NULL DEFAULT '[]', n_papers INTEGER NOT NULL DEFAULT 2, updated_at TEXT NOT NULL,
  PRIMARY KEY(user_id, topic_slug));

-- 알림(새벽 자동생성 결과 통보 등)
CREATE TABLE IF NOT EXISTS notifications(
  id TEXT PRIMARY KEY, ord INTEGER NOT NULL, to_role TEXT NOT NULL, to_id TEXT, from_id TEXT,
  kind TEXT NOT NULL, title TEXT NOT NULL, link TEXT, is_new INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL);
"""

# 데모 시드(익명) — 실데이터 대신 연구원1~13 / 데모관리자
DEMO_USERS = [("admin", "데모관리자", "admin")] + [("m%02d" % i, "연구원%d" % i, "researcher") for i in range(1, 14)]


def get_db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    con = get_db()
    con.executescript(SCHEMA)
    for uid, name, role in DEMO_USERS:
        con.execute("INSERT OR IGNORE INTO users(id,name,role,is_active) VALUES(?,?,?,1)", (uid, name, role))
    con.commit()
    con.close()


def list_users():
    con = get_db()
    rs = con.execute("SELECT id,name,role FROM users WHERE is_active=1 ORDER BY role DESC,id").fetchall()
    con.close()
    return [dict(r) for r in rs]


def next_ord(con, table):
    r = con.execute("SELECT COALESCE(MAX(ord),-1)+1 AS n FROM " + table).fetchone()
    return r["n"]


# ----- morning_reports -----
def morning_create_running(con, rid, uid, intent, now):
    con.execute("INSERT INTO morning_reports(id,user_id,intent,status,created_at,updated_at) "
                "VALUES(?,?,?, 'running', ?, ?)", (rid, uid, intent, now, now))


def morning_set_result(con, rid, status, title_topic, report_json_str, html_path, error_text, now):
    con.execute("UPDATE morning_reports SET status=?, title_topic=?, report_json=?, html_path=?, "
                "error_text=?, updated_at=? WHERE id=?",
                (status, title_topic, report_json_str, html_path, error_text, now, rid))


def morning_running_count(con, uid):
    return con.execute("SELECT COUNT(*) c FROM morning_reports WHERE user_id=? AND status='running'",
                       (uid,)).fetchone()["c"]


# ----- 관심 키워드 -----
def morning_interest_get(con, uid):
    r = con.execute("SELECT keywords FROM morning_interest WHERE user_id=?", (uid,)).fetchone()
    if not r:
        return []
    try:
        return json.loads(r["keywords"]) or []
    except Exception:
        return []


def morning_interest_set(con, uid, keywords, now):
    clean = [str(k).strip() for k in (keywords or []) if str(k).strip()][:30]
    kw = json.dumps(clean, ensure_ascii=False)
    con.execute("INSERT INTO morning_interest(user_id,keywords,updated_at) VALUES(?,?,?) "
                "ON CONFLICT(user_id) DO UPDATE SET keywords=excluded.keywords,updated_at=excluded.updated_at",
                (uid, kw, now))
    return clean


def morning_interest_all(con):
    out = {}
    for r in con.execute("SELECT user_id, keywords FROM morning_interest").fetchall():
        try:
            out[r["user_id"]] = json.loads(r["keywords"]) or []
        except Exception:
            out[r["user_id"]] = []
    return out


# ----- 구독 -----
def morning_sub_get(con, uid):
    r = con.execute("SELECT subscribed FROM morning_sub WHERE user_id=?", (uid,)).fetchone()
    return True if r is None else bool(r["subscribed"])  # 행 없으면 기본 구독


def morning_sub_set(con, uid, enabled, now):
    con.execute("INSERT INTO morning_sub(user_id,subscribed,updated_at) VALUES(?,?,?) "
                "ON CONFLICT(user_id) DO UPDATE SET subscribed=excluded.subscribed,updated_at=excluded.updated_at",
                (uid, 1 if enabled else 0, now))
    return bool(enabled)


# ----- 그날 요청 -----
def morning_next_set(con, uid, slug, text, chips, now, n_papers=2):
    con.execute("INSERT INTO morning_next(user_id,topic_slug,text,chips,n_papers,updated_at) VALUES(?,?,?,?,?,?) "
                "ON CONFLICT(user_id,topic_slug) DO UPDATE SET text=excluded.text,chips=excluded.chips,"
                "n_papers=excluded.n_papers,updated_at=excluded.updated_at",
                (uid, slug or "", text, chips, int(n_papers), now))


if __name__ == "__main__":
    init_db()
    print("initialized", DB_PATH, "users:", len(list_users()))
