#!/usr/bin/env python3
# 모닝논문 목업 빌더: data/NN.json -> NN-<slug>.html + index.html
# Claude 가 JSON 만 읽어 렌더 (원문 추론 금지). viewport width=920 (모바일=PC 비율 + 핀치줌).
import json, os, glob, html, base64, urllib.request, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
CACHE = os.path.normpath(os.path.join(HERE, "..", "assets", "figures", "_cache"))

def e(s):
    return html.escape(str(s)) if s is not None else ""

def data_uri(rel):
    if not rel: return ""
    if rel.startswith("http"):
        os.makedirs(CACHE, exist_ok=True)
        fp=os.path.join(CACHE, hashlib.md5(rel.encode()).hexdigest()+(os.path.splitext(rel.split("?")[0])[1] or ".png"))
        if not os.path.exists(fp):
            try:
                req=urllib.request.Request(rel, headers={"User-Agent":"Mozilla/5.0"})
                open(fp,"wb").write(urllib.request.urlopen(req,timeout=25).read())
            except Exception as ex:
                print("  ! figure fetch fail:",rel,ex); return rel
    else:
        fp=os.path.normpath(os.path.join(HERE, rel))
        if not os.path.exists(fp): return rel
    ext=os.path.splitext(fp)[1].lower().lstrip(".") or "png"
    mime={"png":"png","jpg":"jpeg","jpeg":"jpeg","gif":"gif","svg":"svg+xml"}.get(ext,"png")
    b=base64.b64encode(open(fp,"rb").read()).decode()
    return f"data:image/{mime};base64,{b}"

def _box(x,y,w,h,lines,fill,stroke,tcol="#1a202c",fs=12.5):
    cx=x+w/2; y0=y+h/2-(len(lines)-1)*7.5+4
    ts="".join(f'<tspan x="{cx}" dy="{0 if i==0 else 15}">{e(ln)}</tspan>' for i,ln in enumerate(lines))
    return (f'<rect x="{x:.0f}" y="{y}" width="{w:.0f}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
            f'<text x="{cx:.0f}" y="{y0:.0f}" text-anchor="middle" font-size="{fs}" font-weight="700" fill="{tcol}">{ts}</text>')

def _wrap_txt(text, mx):
    raw=str(text or "").split()
    words=[]
    for w in raw:                      # 공백 없는 긴 토큰(슬래시 나열 등)은 문자 단위로 강제 분할
        while len(w)>mx:
            words.append(w[:mx]); w=w[mx:]
        if w: words.append(w)
    if not words: return []
    lines=[]; cur=""
    for w in words:
        cand=(cur+" "+w).strip()
        if len(cand)<=mx or not cur: cur=cand
        else: lines.append(cur); cur=w
    if cur: lines.append(cur)
    return lines

def schematic_spec(spec):
    # spec={"nodes":[{"title","sub"}...], "loop_label", "note"}. 텍스트 자동 줄바꿈 + 박스 높이 자동(겹침 방지).
    if not isinstance(spec, dict): return ""
    nodes=spec.get("nodes") or []
    n=len(nodes)
    if not n: return ""
    W=820; gap=16; y=24
    bw=(W-(n+1)*gap)/n
    fs=12.5 if bw<150 else 13.5
    subfs=round(fs-1.5,1)
    cpl_t=max(5,int(bw/(fs*0.62)))      # 박스 폭에 맞는 줄당 글자수(한글 폭 보수적 추정)
    cpl_s=max(6,int(bw/(subfs*0.60)))
    wrapped=[]; maxlines=1
    for nd in nodes:
        tl=_wrap_txt(nd.get("title",""),cpl_t) or [""]
        sl=_wrap_txt(nd.get("sub",""),cpl_s)[:3]
        wrapped.append((tl,sl)); maxlines=max(maxlines,len(tl)+len(sl))
    lh=fs+3
    h=max(52, 14+maxlines*lh)
    has_loop=bool(spec.get("loop_label")); has_note=bool(spec.get("note"))
    loopY=y+h+28; noteY=(loopY+22) if has_loop else (y+h+18)
    H=(noteY+13) if has_note else ((loopY+15) if has_loop else y+h+12)
    a='stroke="#475569" stroke-width="1.8" fill="none" marker-end="url(#ar)"'
    s=[f'<svg viewBox="0 0 {W} {H:.0f}" width="100%" style="max-width:820px">',
       '<defs><marker id="ar" markerWidth="9" markerHeight="9" refX="7" refY="3.2" orient="auto"><path d="M0,0 L7,3.2 L0,6.4 Z" fill="#475569"/></marker></defs>']
    xs=[]
    for i,(tl,sl) in enumerate(wrapped):
        x=gap+i*(bw+gap); xs.append(x); cx=x+bw/2
        if i==0: fill,st,tc="#eef2f7","#94a3b8","#1a202c"
        elif i==n-1: fill,st,tc="#dcfce7","#15803d","#14532d"
        else: fill,st,tc="#ede9fe","#6d28d9","#4c1d95"
        s.append(f'<rect x="{x:.0f}" y="{y}" width="{bw:.0f}" height="{h:.0f}" rx="10" fill="{fill}" stroke="{st}" stroke-width="1.5"/>')
        total=len(tl)+len(sl)
        ty=y+h/2-(total-1)*lh/2+fs*0.34
        tsp=""; first=True
        for ln in tl:
            dy=0 if first else lh
            tsp+=f'<tspan x="{cx:.0f}" dy="{dy:.0f}" font-size="{fs}" font-weight="800" fill="{tc}">{e(ln)}</tspan>'; first=False
        for ln in sl:
            dy=0 if first else lh
            tsp+=f'<tspan x="{cx:.0f}" dy="{dy:.0f}" font-size="{subfs}" font-weight="600" fill="#5b677a">{e(ln)}</tspan>'; first=False
        s.append(f'<text x="{cx:.0f}" y="{ty:.0f}" text-anchor="middle">{tsp}</text>')
    for i in range(n-1):
        s.append(f'<line x1="{xs[i]+bw:.0f}" y1="{y+h/2:.0f}" x2="{xs[i+1]-6:.0f}" y2="{y+h/2:.0f}" {a}/>')
    if has_loop:
        lc=xs[-1]+bw/2; fc=xs[0]+bw/2
        s.append(f'<polyline points="{lc:.0f},{y+h:.0f} {lc:.0f},{loopY:.0f} {fc:.0f},{loopY:.0f} {fc:.0f},{y+h+2:.0f}" {a}/>')
        s.append(f'<text x="{(fc+lc)/2:.0f}" y="{loopY+13:.0f}" text-anchor="middle" font-size="11.5" font-weight="700" fill="#1e40af">{e(spec["loop_label"])}</text>')
    if has_note:
        s.append(f'<text x="{W/2:.0f}" y="{noteY+8:.0f}" text-anchor="middle" font-size="11.5" fill="#64748b">{e(spec["note"])}</text>')
    s.append('</svg>')
    return "".join(s)

DIAMOND_SPEC={"nodes":[{"title":"과거 프레임 Lₜ","sub":"+ 현재 행동 aₜ"},
 {"title":"Diffusion U-Net (EDM)","sub":"Euler 3-step 디노이징"},
 {"title":"다음 프레임 예측","sub":"픽셀·디테일 보존"},
 {"title":"액터-크리틱 정책","sub":"REINFORCE + λ-return"}],
 "loop_label":"행동 aₜ로 환경 진행","note":"바깥 루프: 실데이터 수집 → diffusion WM 학습 → 상상 롤아웃서 정책 학습"}

def schematic(sid):
    return schematic_spec(DIAMOND_SPEC) if sid=="diamond_loop" else ""

def visual_block(v):
    if not v: return ""
    out='<div class="visual"><span class="lab">논문 메인 그림 + 핵심 아이디어 도식</span>'
    mf=v.get("main_figure") or {}
    imgs=mf.get("images") or []
    if imgs:
        cells="".join(f'<figure><img src="{data_uri(im.get("src",""))}" alt=""><figcaption>{e(im.get("label",""))}</figcaption></figure>' for im in imgs)
        out+=f'<div class="figrow">{cells}</div>'
        if mf.get("caption"): out+=f'<div class="figcap">{e(mf["caption"])}</div>'
    sch=v.get("schematic"); sid=v.get("schematic_id")
    svg=schematic_spec(sch) if isinstance(sch,dict) else (schematic(sid) if sid else "")
    if svg:
        out+=f'<div class="schem"><div class="figcap" style="margin:0 0 6px;font-weight:700;color:#1f3a5f">▸ 우리 도식: 핵심 작동 흐름</div>{svg}</div>'
    out+='</div>'
    return out

SLUG = {
 "content_deep_single":"deep-single","content_landscape":"landscape","content_compare":"compare",
 "content_crossfield":"crossfield","ops_morning_push":"push","ops_intake":"intake",
 "ops_dashboard":"dashboard","ops_multiuser":"multiuser","content_student_lldm":"lldm-safety",
}
KIND = {  # (그룹, 라벨)
 "content_deep_single":("콘텐츠","초딥 1편 해부"),"content_landscape":("콘텐츠","랜드스케이프 6선"),
 "content_compare":("콘텐츠","비교형 매치업"),"content_crossfield":("콘텐츠","타분야 교차"),
 "ops_morning_push":("운영","아침 푸시 카드"),"ops_intake":("운영","대화형 인테이크"),
 "ops_dashboard":("운영","누적 지형도 대시보드"),"ops_multiuser":("운영","멀티유저 홈"),
 "content_student_lldm":("학생","LLDM 세이프티"),
}

CSS = """
:root{--navy:#1f3a5f;--navy2:#2c5282;--ink:#1a202c;--mut:#64748b;--line:#e2e8f0;--bg:#f1f5f9;--card:#fff;
--green:#15803d;--green-bg:#dcfce7;--amber:#b45309;--amber-bg:#fef3c7;--red:#b91c1c;--red-bg:#fee2e2;
--blue:#1e40af;--blue-bg:#dbeafe;--purple:#6d28d9;--purple-bg:#ede9fe;--cyan:#0369a1;--cyan-bg:#e0f2fe;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Apple SD Gothic Neo","Noto Sans KR",sans-serif;line-height:1.62;-webkit-font-smoothing:antialiased}
.wrap{max-width:880px;margin:0 auto;padding:18px 20px 80px}
.backbar{max-width:880px;margin:0 auto;padding:10px 20px 0;font-size:13px}
.backbar a{color:var(--navy2);text-decoration:none;font-weight:600}
header.top{background:linear-gradient(135deg,var(--navy),var(--navy2));color:#fff;border-radius:16px;padding:22px 24px;box-shadow:0 8px 24px rgba(31,58,95,.18)}
.brand{display:flex;align-items:center;gap:9px;font-size:13px;opacity:.92;letter-spacing:.02em}
.brand .tag{margin-left:auto;background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.25);border-radius:999px;padding:3px 11px;font-size:11px;font-weight:700}
header.top h1{margin:8px 0 2px;font-size:27px;font-weight:800;letter-spacing:-.01em}
.submeta{font-size:13.5px;opacity:.9}
.intake{margin-top:14px;background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.22);border-radius:12px;padding:13px 15px;font-size:13px}
.intake .ititle{font-weight:700;font-size:11px;text-transform:uppercase;letter-spacing:.08em;opacity:.85;margin-bottom:7px}
.intake ul{margin:0;padding:0;list-style:none}
.intake li{padding:3px 0;display:flex;gap:8px}.intake li b{color:#cfe0f5;min-width:62px;flex-shrink:0}
.ratio{display:inline-flex;gap:4px}.ratio span{border-radius:5px;padding:1px 7px;font-weight:700;font-size:12px}
.r-ex{background:#fde68a;color:#78350f}.r-tr{background:#bfdbfe;color:#1e3a8a}.r-de{background:#c7d2fe;color:#3730a3}
h2.sec{font-size:12.5px;font-weight:800;letter-spacing:.1em;text-transform:uppercase;color:var(--navy);margin:30px 0 11px;display:flex;align-items:center;gap:9px}
h2.sec .layer{background:var(--navy);color:#fff;border-radius:6px;font-size:11px;padding:2px 8px}
.land{background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden}
.lrow{display:flex;gap:11px;align-items:baseline;padding:11px 14px;border-bottom:1px solid var(--line)}
.lrow:last-child{border-bottom:none}
.pill{flex-shrink:0;font-size:11px;font-weight:700;border-radius:6px;padding:3px 8px;white-space:nowrap;background:var(--cyan-bg);color:var(--cyan)}
.lbody .ptit{font-weight:700;font-size:14.5px}.lbody .pven{font-size:12px;color:var(--mut);font-weight:600}
.lbody .pintu{font-size:13px;color:#334155;margin-top:2px}
.trend{margin-top:13px;background:#fffbeb;border:1px solid #fde68a;border-left:4px solid var(--amber);border-radius:10px;padding:12px 15px;font-size:13.5px}
.trend b{color:var(--amber)}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px 22px;box-shadow:0 4px 18px rgba(15,23,42,.06);margin-bottom:14px}
.card.compact{padding:15px 17px;box-shadow:none}
.vbadge{display:inline-block;font-size:11.5px;font-weight:800;border-radius:999px;padding:4px 12px;letter-spacing:.02em}
.v-pick{background:var(--green-bg);color:var(--green)}.v-bord{background:var(--amber-bg);color:var(--amber)}.v-skip{background:#f1f5f9;color:var(--mut)}
.flag{display:inline-block;font-size:10.5px;font-weight:700;border-radius:5px;padding:2px 7px;margin-left:5px}
.f-unv{background:var(--amber-bg);color:var(--amber)}.f-npr{background:#f1f5f9;color:var(--mut)}
.card h3{margin:11px 0 2px;font-size:18px;font-weight:800;letter-spacing:-.01em}
.card.compact h3{font-size:15.5px;margin:8px 0 2px}
.auth{font-size:12.5px;color:var(--mut);font-weight:600}.auth .ven{color:var(--navy);font-weight:800}
.switch{margin:13px 0;background:#f8fafc;border:1px dashed #cbd5e1;border-radius:10px;padding:10px 13px;font-size:13px}
.switch .lab{font-weight:800;color:var(--navy);font-size:10.5px;letter-spacing:.06em;text-transform:uppercase;display:block;margin-bottom:3px}
.lead{font-size:14.5px;margin:12px 0}
.how{font-size:13.5px;background:#fbfdff;border:1px solid #e6eef7;border-radius:10px;padding:12px 14px;margin:12px 0;color:#27384d}
.how .lab{font-weight:800;color:var(--navy);font-size:10.5px;letter-spacing:.06em;text-transform:uppercase;display:block;margin-bottom:5px}
.readout{display:grid;grid-template-columns:84px 1fr;gap:7px 13px;font-size:13.5px;margin-top:12px;border-top:1px solid var(--line);padding-top:12px}
.readout .k{font-weight:800;color:var(--navy);font-size:12px}
.evid{margin-top:11px;font-size:12.5px;border-top:1px dashed var(--line);padding-top:9px}
.evid .e{display:flex;gap:7px;padding:3px 0;color:#475569}
.evid .ok{color:var(--green);font-weight:800}.evid .no{color:var(--amber);font-weight:800}
.num{background:#fef9c3;font-weight:800;padding:0 5px;border-radius:4px}
.visual{margin:14px 0;border:1px solid #e6eef7;border-radius:10px;padding:14px;background:#fbfdff}
.visual>.lab{font-weight:800;color:var(--navy);font-size:10.5px;letter-spacing:.06em;text-transform:uppercase;display:block;margin-bottom:9px}
.figrow{display:flex;gap:10px;flex-wrap:wrap}
.figrow figure{margin:0;flex:1;min-width:150px}
.figrow img{width:100%;border:1px solid #e2e8f0;border-radius:8px;display:block}
.figrow figcaption{font-size:11px;color:#64748b;margin-top:4px;text-align:center;font-weight:600}
.figcap{font-size:11.5px;color:#64748b;margin-top:8px;line-height:1.5}
.schem{margin-top:14px}.schem svg{display:block;margin:0 auto}
.scen{background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:17px 18px;margin-bottom:15px;box-shadow:0 4px 18px rgba(15,23,42,.06)}
.scen h3{margin:0 0 3px;font-size:16.5px}.scen .sub{font-size:12.5px;color:#64748b;margin-bottom:13px}
.flow{display:grid;grid-template-columns:1fr 28px 1.25fr 28px 1.05fr;align-items:stretch}
.fcol{background:#fbfdff;border:1px solid #e6eef7;border-radius:10px;padding:12px 13px}
.fcol .ct{font-size:10px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:#1f3a5f;margin-bottom:8px;display:flex;align-items:center;gap:5px}
.farrow{display:flex;align-items:center;justify-content:center}
.kw{display:inline-block;background:#1f3a5f;color:#fff;border-radius:7px;padding:4px 10px;font-weight:800;font-size:13px;margin-bottom:9px}
.brow{display:flex;align-items:center;gap:7px;margin:5px 0;font-size:11.5px}.brow .l{width:34px;font-weight:800;color:#1f3a5f}
.bnd{font-size:11.5px;margin-top:9px;line-height:1.5}.bnd .inc{color:#15803d;font-weight:700}.bnd .exc{color:#b91c1c;font-weight:700}
.steps{margin:0;padding:0;list-style:none;counter-reset:s}
.steps li{position:relative;padding:6px 0 6px 26px;font-size:12px;border-bottom:1px dashed #e6eef7;color:#334155}
.steps li:last-child{border-bottom:none}
.steps li:before{counter-increment:s;content:counter(s);position:absolute;left:0;top:6px;width:18px;height:18px;border-radius:50%;background:#1f3a5f;color:#fff;font-size:10.5px;font-weight:800;display:flex;align-items:center;justify-content:center}
.steps b{color:#1f3a5f}.tk{background:#fef9c3;font-weight:800;padding:0 4px;border-radius:3px}
.outt{font-weight:800;font-size:14px;margin-bottom:6px}
.outb{font-size:12px;color:#334155;margin:3px 0;padding-left:13px;position:relative}.outb:before{content:"·";position:absolute;left:3px;color:#94a3b8}
.openbtn{margin-top:11px;background:#1f3a5f;color:#fff;border:none;border-radius:9px;padding:9px 13px;font-size:12.5px;font-weight:800;cursor:pointer;width:100%}
.openbtn:hover{background:#2c5282}
.qa{background:#fff7ed;border:1px solid #fed7aa;border-radius:8px;padding:9px 11px;font-size:11.5px;margin:8px 0}
.qa .q{color:#b45309;font-weight:700}.qa .a{color:#1f3a5f;font-weight:700;margin-top:3px}
.watch{background:#f8fafc;border:1px solid var(--line);border-left:4px solid var(--mut);border-radius:10px;padding:11px 14px;font-size:13px;color:#475569;margin-bottom:8px}
.watch b{color:var(--ink)}
details.excl{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:2px 16px;margin-top:6px}
details.excl summary{cursor:pointer;font-weight:700;font-size:13px;color:var(--mut);padding:9px 0;list-style:none}
details.excl summary::-webkit-details-marker{display:none}
details.excl summary:before{content:"▸ ";color:var(--navy)}
details.excl[open] summary:before{content:"▾ "}
details.excl ul{margin:4px 0 12px;padding-left:18px;font-size:13px;color:#475569}
details.excl li{margin:6px 0}details.excl b{color:var(--red)}
.tmr{background:linear-gradient(135deg,#0f172a,#1e293b);color:#e2e8f0;border-radius:14px;padding:18px 20px;margin-top:18px}
.tmr .why{font-size:13.5px;margin-bottom:12px;opacity:.92}
.btns{display:flex;flex-wrap:wrap;gap:8px}
.btn{background:#1e293b;border:1px solid #475569;color:#e2e8f0;border-radius:9px;padding:8px 12px;font-size:12.5px;font-weight:600;cursor:pointer;transition:.15s}
.btn:hover{background:#334155;border-color:#94a3b8;transform:translateY(-1px)}
.btn .t{display:block;font-size:9.5px;font-weight:800;letter-spacing:.05em;color:#7dd3fc;margin-bottom:2px;text-transform:uppercase}
.recs{margin-top:13px;font-size:12.5px;opacity:.85;border-top:1px solid #334155;padding-top:11px}
.recs p{margin:4px 0}.recs b{color:#7dd3fc}
footer{margin-top:26px;font-size:11.5px;color:var(--mut);text-align:center;line-height:1.7}
a{color:var(--navy2)}
/* compare table */
.cmp{width:100%;border-collapse:collapse;font-size:13px;background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden}
.cmp th,.cmp td{border:1px solid var(--line);padding:9px 11px;text-align:left;vertical-align:top}
.cmp th{background:#f8fafc;color:var(--navy);font-weight:800;font-size:12px}
.cmp td.nm{font-weight:800;color:var(--ink)}
/* push */
.push{display:flex;flex-direction:column;gap:12px}
.pcard{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:15px 17px;display:flex;gap:13px;align-items:flex-start}
.pcard .rk{flex-shrink:0;width:30px;height:30px;border-radius:50%;background:var(--navy);color:#fff;font-weight:800;display:flex;align-items:center;justify-content:center;font-size:14px}
.pickbtn{margin-top:14px;background:var(--green);color:#fff;border:none;border-radius:10px;padding:13px;width:100%;font-size:15px;font-weight:800;cursor:pointer}
/* intake chat */
.chat{display:flex;flex-direction:column;gap:10px;margin-top:6px}
.bub{max-width:78%;padding:11px 14px;border-radius:14px;font-size:13.5px}
.bub.u{align-self:flex-end;background:var(--navy);color:#fff;border-bottom-right-radius:4px}
.bub.a{align-self:flex-start;background:var(--card);border:1px solid var(--line);border-bottom-left-radius:4px}
.bub .who{font-size:10px;font-weight:800;letter-spacing:.05em;text-transform:uppercase;opacity:.6;margin-bottom:3px}
.bub.a .intent{display:inline-block;margin-top:5px;font-size:10.5px;font-weight:700;background:var(--blue-bg);color:var(--blue);border-radius:5px;padding:1px 7px}
.sliders{margin-top:16px;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:15px 17px}
.slrow{display:flex;align-items:center;gap:10px;margin:9px 0;font-size:13px}
.slrow .lab{width:46px;font-weight:800;color:var(--navy)}
.bar{flex:1;height:10px;background:#eef2f7;border-radius:6px;overflow:hidden}
.bar i{display:block;height:100%}
.bar .ex{background:#f59e0b}.bar .tr{background:#3b82f6}.bar .de{background:#6366f1}
/* dashboard */
.dgrid{display:grid;grid-template-columns:1fr 1fr;gap:13px}
.dcard{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:15px 16px}
.dcard .dt{font-weight:800;font-size:14px;display:flex;justify-content:space-between;align-items:baseline}
.dcard .trendup{color:var(--green);font-weight:800;font-size:12px}.dcard .trenddn{color:var(--red);font-weight:800;font-size:12px}
.spark{margin-top:10px}
.dmeta{font-size:11.5px;color:var(--mut);margin-top:8px}
/* multiuser */
.pgrid{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px}
.pcol{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:15px 15px}
.pcol .nm{font-weight:800;font-size:15px}.pcol .role{font-size:11.5px;color:var(--mut);font-weight:700}
.pcol .foc{margin:8px 0;display:flex;flex-wrap:wrap;gap:5px}
.pcol .foc span{font-size:11px;font-weight:700;background:var(--cyan-bg);color:var(--cyan);border-radius:5px;padding:2px 7px}
.pcol .pk{font-size:13px;margin-top:9px}.pcol .pk .l{font-size:10.5px;font-weight:800;color:var(--navy);text-transform:uppercase;letter-spacing:.05em}
.pcol .rsn{font-size:12px;color:#475569;margin-top:8px;border-top:1px solid var(--line);padding-top:8px}
@media(max-width:560px){.dgrid,.pgrid{grid-template-columns:1fr}}
"""

def head(title, vp=True):
    vpm = '<meta name="viewport" content="width=920">' if vp else ''
    return f"""<!DOCTYPE html><html lang="ko"><head><meta charset="UTF-8">{vpm}
<title>{e(title)}</title><style>{CSS}</style></head><body>"""

def backbar():
    return '<div class="backbar"><a href="index.html">← 모닝논문 목업 8개 비교</a></div>'

def vbadge(j):
    m={"pick_now":("v-pick","읽기 권장"),"borderline":("v-bord","경계"),"skip":("v-skip","스킵")}
    c,l=m.get(j,("v-skip",e(j)))
    return f'<span class="vbadge {c}">판정 · {l}</span>'

def flags_html(flags):
    out=""
    for f in flags or []:
        if f=="unverified": out+='<span class="flag f-unv">근거 미확인</span>'
        elif f=="not_peer_reviewed": out+='<span class="flag f-npr">비심사</span>'
    return out

def header_block(d, vp_layer=""):
    m=d["report_meta"]; ik=d.get("intake",{}); b=ik.get("budget",{}) or {}
    grp,lab=KIND.get(m["mockup_type"],("",""))
    ratio=""
    if b:
        ratio=(f'<span class="ratio"><span class="r-ex">탐색 {int(b.get("explore",0)*100)}</span>'
               f'<span class="r-tr">추적 {int(b.get("track",0)*100)}</span>'
               f'<span class="r-de">심화 {int(b.get("deep",0)*100)}</span></span>')
    inc=", ".join(ik.get("must_include",[]) or [])
    exc=", ".join(ik.get("must_exclude",[]) or [])
    tri=d.get("triage",{}) or {}
    items=[]
    if ik.get("topic_query"): items.append(f'<li><b>질의</b><span>{e(ik["topic_query"])}</span></li>')
    if ratio: items.append(f'<li><b>예산</b><span>{ratio}</span></li>')
    if inc or exc: items.append(f'<li><b>경계</b><span>포함: {e(inc) or "·"} / 제외: {e(exc) or "·"}</span></li>')
    if tri: items.append(f'<li><b>선별</b><span>후보 {tri.get("candidates_total","?")}편 → 채택 {tri.get("included","?")} / 제외 {tri.get("excluded","?")}</span></li>')
    return f"""{backbar()}<div class="wrap">
<header class="top">
<div class="brand"><span>🌅 모닝논문 · MORNING PAPER DIGEST</span><span class="tag">{e(grp)} · {e(lab)}</span></div>
<h1>{e(m.get("title_topic",""))} <span style="font-weight:500;opacity:.7;font-size:17px">{e(m.get("mode_label",""))}</span></h1>
<div class="submeta">{e(m.get("date",""))} · {e(m.get("user_id",""))}</div>
<div class="intake"><div class="ititle">오늘 인테이크</div><ul>{''.join(items)}</ul></div>
</header>"""

def landscape_block(d, title="1층 · 랜드스케이프 (10초 스캔)", layer="1층"):
    ls=d.get("landscape",[]) or []
    if not ls: return ""
    rows=""
    for x in ls:
        rows+=(f'<div class="lrow"><span class="pill">{e(x.get("cluster",""))}</span>'
               f'<div class="lbody"><span class="ptit">{e(x.get("paper_short",""))}</span> '
               f'<span class="pven">{e(x.get("venue_year",""))}</span>'
               f'<div class="pintu">{e(x.get("intuition",""))}</div></div></div>')
    tr=""
    if d.get("trend_one_liner"):
        tr=f'<div class="trend"><b>오늘의 한 줄 트렌드.</b> {e(d["trend_one_liner"])}</div>'
    return f'<h2 class="sec"><span class="layer">{e(layer)}</span> {e(title)}</h2><div class="land">{rows}</div>{tr}'

def card_block(c, deep=False, compact=False):
    cls="card"+(" compact" if compact else "")
    h=f'<div class="{cls}">{vbadge(c.get("judgment","skip"))}{flags_html(c.get("flags"))}'
    h+=f'<h3>{e(c.get("title",""))}</h3>'
    h+=f'<div class="auth">{e(c.get("authors",""))} · <span class="ven">{e(c.get("venue",""))} {e(c.get("year",""))}</span>'
    if c.get("url"): h+=f' · <a href="{e(c["url"])}">link</a>'
    h+='</div>'
    if c.get("transition_one_liner"):
        h+=f'<div class="switch"><span class="lab">한 줄 전환</span>{e(c["transition_one_liner"])}</div>'
    lead=c.get("lead_two_sentences",[]) or []
    if lead: h+=f'<p class="lead">{" ".join(e(s) for s in lead)}</p>'
    if deep and c.get("how_it_works"):
        h+=f'<div class="how"><span class="lab">어떻게 작동하나</span>{e(c["how_it_works"])}</div>'
    if c.get("visual"):
        h+=visual_block(c["visual"])
    r=c.get("readout",{}) or {}
    if r:
        h+='<div class="readout">'
        for k,lbl in [("lineage","계열"),("experiment","실험"),("core_value","핵심가치"),("limitations","한계")]:
            if r.get(k): h+=f'<div class="k">{lbl}</div><div class="v">{e(r[k])}</div>'
        h+='</div>'
    if deep:
        ev=c.get("evidence",[]) or []
        if ev:
            h+='<div class="evid">'
            for x in ev:
                mark='<span class="ok">✓검증</span>' if x.get("verified") else '<span class="no">○미확인</span>'
                h+=f'<div class="e">{mark}<span>{e(x.get("claim",""))} — <span style="color:#94a3b8">"{e(x.get("source_sentence",""))}"</span></span></div>'
            h+='</div>'
    h+='</div>'
    return h

def watch_excl(d):
    out=""
    for w in d.get("watchlist",[]) or []:
        out+=f'<div class="watch"><b>{e(w.get("paper_short",""))}</b> ({e(w.get("venue_year",""))}): {e(w.get("reason",""))}</div>'
    ex=d.get("excluded",[]) or []
    if ex:
        lis="".join(f'<li><b>{e(x.get("paper_short",""))}</b>: {e(x.get("reason",""))}</li>' for x in ex)
        out+=f'<details class="excl"><summary>제외된 후보 {len(ex)}편 (게이트 투명성)</summary><ul>{lis}</ul></details>'
    return out

def reco_block(d):
    r=d.get("recommendation",{}) or {}
    if not r: return ""
    btns=""
    for b in r.get("feedback_buttons",[]) or []:
        btns+=f'<button class="btn"><span class="t">{e(b.get("tag",""))}</span>{e(b.get("label",""))}</button>'
    why=f'<div class="why">{e(r.get("why_now",""))}</div>' if r.get("why_now") else ""
    recs=""
    if r.get("explore_rec"): recs+=f'<p><b>탐색.</b> {e(r["explore_rec"])}</p>'
    if r.get("verify_rec"): recs+=f'<p><b>검증.</b> {e(r["verify_rec"])}</p>'
    return (f'<h2 class="sec"><span class="layer">3층</span> 내일 추천 · 피드백 즉시 강반영</h2>'
            f'<div class="tmr">{why}<div class="btns">{btns}</div>'
            f'{("<div class=recs>"+recs+"</div>") if recs else ""}</div>')

def footer(d):
    v=d.get("validation",{}) or {}
    unv=v.get("unverified_items",[]) or []
    u=f' · 미확인 {len(unv)}건 표기' if unv else ""
    return (f'<footer>검색: research_hub paper-hunt 방식(AI 학회 whitelist) · grounded only, 미확인은 뱃지{u}<br>'
            f'모닝논문 목업 · {e(d["report_meta"].get("report_id",""))}</footer></div></body></html>')

def cardmap(d):
    return {c.get("paper_id"):c for c in d.get("cards",[]) or []}

# ---------- per-type renderers ----------
def r_deep(d):
    body=header_block(d)
    body+=landscape_block(d,"1층 · 월드모델 지형","1층")
    cards=d.get("cards",[]) or []
    body+='<h2 class="sec"><span class="layer">2층</span> 오늘의 심화</h2>'
    if cards: body+=card_block(cards[0],deep=True)
    for c in cards[1:]:
        body+=card_block(c,deep=False,compact=True)
    body+=watch_excl(d)+reco_block(d)+footer(d)
    return body

def r_landscape(d):
    body=header_block(d)
    body+=landscape_block(d,"1층 · 지형 6선 (스캔)","1층")
    body+='<h2 class="sec"><span class="layer">2층</span> 카드 6선</h2>'
    for c in d.get("cards",[]) or []:
        body+=card_block(c,deep=False,compact=True)
    body+=watch_excl(d)+reco_block(d)+footer(d)
    return body

def shortname(c):
    t=c.get("title","")
    return e(t.split(":")[0].split(" - ")[0][:28])

def r_compare(d):
    body=header_block(d)
    if d.get("trend_one_liner"):
        body+=f'<div class="wrap" style="padding:0"><div class="trend" style="margin-top:16px"><b>비교 관점.</b> {e(d["trend_one_liner"])}</div></div>'
    cards=d.get("cards",[]) or []
    body+='<h2 class="sec"><span class="layer">비교</span> 접근 매치업</h2>'
    th="".join(f'<th>{shortname(c)}<br><span style="font-weight:600;color:#64748b">{e(c.get("venue",""))} {e(c.get("year",""))}</span></th>' for c in cards)
    rows={"계열":lambda c:(c.get("readout",{}) or {}).get("lineage",""),
          "전환 한 줄":lambda c:c.get("transition_one_liner",""),
          "실험·수치":lambda c:(c.get("readout",{}) or {}).get("experiment",""),
          "판정":lambda c:{"pick_now":"읽기 권장","borderline":"경계","skip":"스킵"}.get(c.get("judgment"),"")}
    trs=""
    for lbl,fn in rows.items():
        tds="".join(f'<td>{e(fn(c))}</td>' for c in cards)
        trs+=f'<tr><td class="nm">{lbl}</td>{tds}</tr>'
    body+=f'<div class="wrap" style="padding:0;overflow-x:auto"><table class="cmp"><tr><th>축</th>{th}</tr>{trs}</table></div>'
    body+='<h2 class="sec">카드 상세</h2>'
    for c in cards: body+=card_block(c,deep=False,compact=True)
    body+=watch_excl(d)+reco_block(d)+footer(d)
    return body

def r_crossfield(d):
    body=header_block(d)
    body+=landscape_block(d,"1층 · 타분야 지형 (NLP·멀티모달)","1층")
    body+='<h2 class="sec"><span class="layer">2층</span> 카드 상세</h2>'
    for c in d.get("cards",[]) or []:
        body+=card_block(c,deep=False,compact=True)
    body+=watch_excl(d)+reco_block(d)+footer(d)
    return body

def r_push(d):
    body=header_block(d)
    cm=cardmap(d); cards=d.get("cards",[]) or []
    order=d.get("ops_extra",{}).get("push_cards_order",[]) or []
    body+='<h2 class="sec">⏱ 90초 · 오늘의 카드</h2><div class="wrap" style="padding:0"><div class="push">'
    for i,o in enumerate(order):
        c=cm.get(o.get("paper_id")) or (cards[i] if i<len(cards) else None)
        title=c.get("title") if c else o.get("paper_id","")
        ven=f'{c.get("venue","")} {c.get("year","")}' if c else ""
        tl=c.get("transition_one_liner","") if c else ""
        body+=(f'<div class="pcard"><div class="rk">{o.get("rank",i+1)}</div><div>'
               f'<div style="font-weight:800;font-size:14.5px">{e(title)}</div>'
               f'<div class="auth" style="margin:2px 0">{e(ven)}</div>'
               f'<div style="font-size:13px;color:#334155">{e(tl)}</div>'
               f'<div style="font-size:12px;color:#64748b;margin-top:4px">▸ {e(o.get("reason",""))}</div></div></div>')
    body+='</div><button class="pickbtn">📖 오늘 읽을 1편으로 — '+ (e(cards[0].get("title","")[:30]) if cards else "")+'</button></div>'
    body+=footer(d)
    return body

def r_intake(d):
    body=header_block(d)
    dlg=d.get("ops_extra",{}).get("intake_dialog",[]) or []
    body+='<h2 class="sec">💬 대화형 인테이크 · 넓으면 되묻기</h2><div class="wrap" style="padding:0"><div class="chat">'
    for t in dlg:
        sp=t.get("speaker"); who="나" if sp=="user" else "모닝논문"
        cls="u" if sp=="user" else "a"
        intent=f'<span class="intent">{e(t.get("intent",""))}</span>' if sp!="user" and t.get("intent") else ""
        body+=f'<div class="bub {cls}"><div class="who">{who}</div>{e(t.get("utterance",""))}{intent}</div>'
    body+='</div>'
    b=d.get("intake",{}).get("budget",{}) or {}
    if b:
        def row(lab,cls,val): return f'<div class="slrow"><span class="lab">{lab}</span><div class="bar"><i class="{cls}" style="width:{int(val*100)}%"></i></div><b>{int(val*100)}</b></div>'
        body+=('<div class="sliders"><div style="font-weight:800;color:#1f3a5f;font-size:13px;margin-bottom:6px">재계산된 오늘 예산</div>'
               +row("탐색","ex",b.get("explore",0))+row("추적","tr",b.get("track",0))+row("심화","de",b.get("deep",0))+'</div>')
    body+='</div>'+footer(d)
    return body

def spark(vals, color, w=150, h=34):
    if not vals: return ""
    mx=max(vals); mn=min(vals); rng=(mx-mn) or 1
    n=len(vals); step=w/(n-1) if n>1 else w
    pts=" ".join(f'{i*step:.1f},{h-2-((v-mn)/rng)*(h-6):.1f}' for i,v in enumerate(vals))
    dots="".join(f'<circle cx="{i*step:.1f}" cy="{h-2-((v-mn)/rng)*(h-6):.1f}" r="2.4" fill="{color}"/>' for i,v in enumerate(vals))
    return f'<svg class="spark" width="{w}" height="{h}"><polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.2"/>{dots}</svg>'

def r_dashboard(d):
    body=header_block(d)
    ts=d.get("ops_extra",{}).get("dashboard_timeseries",[]) or []
    body+='<h2 class="sec">📈 30일 누적 지형도 (주제별 추이)</h2><div class="wrap" style="padding:0"><div class="dgrid">'
    cols={"월드모델":"#6d28d9","VLA":"#1e40af","diffusion policy":"#0369a1","NLP agent memory":"#15803d"}
    for t in ts:
        wp=t.get("weekly_papers",[]) or []; isc=t.get("interest_score",[]) or []
        col=cols.get(t.get("topic"),"#2c5282")
        up = (isc[-1]-isc[0]) if len(isc)>=2 else 0
        tl=f'<span class="trendup">▲ +{up}</span>' if up>=0 else f'<span class="trenddn">▼ {up}</span>'
        body+=(f'<div class="dcard"><div class="dt">{e(t.get("topic",""))} {tl}</div>'
               f'<div style="font-size:11.5px;color:#64748b;margin-top:4px">관심도 (4주)</div>{spark(isc,col)}'
               f'<div style="font-size:11.5px;color:#64748b;margin-top:6px">주간 논문 수: {", ".join(map(str,wp))}</div>'
               f'<div class="dmeta">⚠ {e(t.get("note","목업 더미"))} (verified=false)</div></div>')
    body+='</div></div>'+footer(d)
    return body

def r_multiuser(d):
    body=header_block(d)
    cm=cardmap(d)
    ps=d.get("ops_extra",{}).get("personas",[]) or []
    body+='<h2 class="sec">👥 멀티유저 홈 · 사용자별 추천 차이</h2><div class="wrap" style="padding:0"><div class="pgrid">'
    def pick_label(pid):
        c=cm.get(pid); return c.get("title")[:34] if c else pid
    for p in ps:
        foc="".join(f'<span>{e(x)}</span>' for x in p.get("focus",[]) or [])
        tp="".join(f'<div>· {e(pick_label(x))}</div>' for x in p.get("today_pick",[]) or [])
        sp="".join(f'<div>· {e(pick_label(x))}</div>' for x in p.get("secondary_pick",[]) or [])
        body+=(f'<div class="pcol"><div class="nm">{e(p.get("name",""))}</div><div class="role">{e(p.get("role",""))}</div>'
               f'<div class="foc">{foc}</div>'
               f'<div class="pk"><span class="l">오늘 추천</span>{tp}</div>'
               f'<div class="pk" style="margin-top:6px"><span class="l">보조</span>{sp}</div>'
               f'<div class="rsn">{e(p.get("reason",""))}</div></div>')
    body+='</div></div>'+footer(d)
    return body

RENDER={"content_deep_single":r_deep,"content_landscape":r_landscape,"content_compare":r_compare,
 "content_crossfield":r_crossfield,"ops_morning_push":r_push,"ops_intake":r_intake,
 "ops_dashboard":r_dashboard,"ops_multiuser":r_multiuser,"content_student_lldm":r_deep}

def build_index(items):
    # items: list of (num, type, fname, title_topic, mode_label)
    groups={"콘텐츠":[],"운영":[]}
    for num,typ,fn,tt,ml in items:
        grp,lab=KIND.get(typ,("기타",typ))
        groups.setdefault(grp,[]).append((num,lab,fn,tt,ml))
    def tiles(arr):
        out=""
        for num,lab,fn,tt,ml in arr:
            out+=(f'<a class="tile" href="{e(fn)}"><div class="tn">{num}</div>'
                  f'<div class="tl">{e(lab)}</div><div class="tt">{e(tt)} · {e(ml)}</div></a>')
        return out
    css=CSS+"""
    .ihead{background:linear-gradient(135deg,#1f3a5f,#2c5282);color:#fff;border-radius:16px;padding:26px}
    .ihead h1{margin:0 0 6px;font-size:28px}.ihead p{margin:0;opacity:.9;font-size:14px}
    .gh{font-size:12.5px;font-weight:800;letter-spacing:.1em;text-transform:uppercase;color:#1f3a5f;margin:26px 0 12px}
    .tiles{display:grid;grid-template-columns:1fr 1fr;gap:13px}
    .tile{display:block;background:#fff;border:1px solid #e2e8f0;border-radius:13px;padding:17px 18px;text-decoration:none;color:#1a202c;transition:.15s;box-shadow:0 3px 12px rgba(15,23,42,.05)}
    .tile:hover{transform:translateY(-2px);border-color:#2c5282;box-shadow:0 8px 22px rgba(31,58,95,.15)}
    .tile .tn{font-size:12px;font-weight:800;color:#94a3b8}
    .tile .tl{font-size:17px;font-weight:800;margin:3px 0}
    .tile .tt{font-size:12.5px;color:#64748b}
    @media(max-width:560px){.tiles{grid-template-columns:1fr}}
    """
    return f"""<!DOCTYPE html><html lang="ko"><head><meta charset="UTF-8"><meta name="viewport" content="width=920">
<title>모닝논문 목업 8개</title><style>{css}</style></head><body><div class="wrap">
<div class="ihead"><h1>🌅 모닝논문 — 목업 8개</h1>
<p>같은 시스템을 8가지 형태로. 콘텐츠 4 (딥/넓게/비교/타분야) + 운영 4 (푸시/인테이크/대시보드/멀티유저). 마음에 드는 걸 고르세요.</p></div>
<div class="gh">콘텐츠 케이스 · 실제 논문 grounded</div><div class="tiles">{tiles(groups.get("콘텐츠",[]))}</div>
<div class="gh">운영 방식 · 시스템이 어떻게 돌고 보이나</div><div class="tiles">{tiles(groups.get("운영",[]))}</div>
<footer>grounded only · 미확인 수치는 각 목업서 뱃지 표기 · 2026-06-01</footer>
</div></body></html>"""

def rarrow():
    return ('<svg width="22" height="22" viewBox="0 0 22 22"><path d="M3,11 L16,11 M16,11 L11,6 M16,11 L11,16" '
            'stroke="#94a3b8" stroke-width="2" fill="none" stroke-linecap="round"/></svg>')

def _bbar(lab,cls,v):
    return f'<div class="brow"><span class="l">{lab}</span><div class="bar" style="flex:1"><i class="{cls}" style="width:{v}%"></i></div><b>{v}</b></div>'

def fcol(title, inner, icon=""):
    return f'<div class="fcol"><div class="ct">{icon}{e(title)}</div>{inner}</div>'

def scen(title, sub, in_html, proc_html, out_html):
    return (f'<div class="scen"><h3>{e(title)}</h3><div class="sub">{e(sub)}</div>'
            f'<div class="flow">{fcol("입력",in_html,"📥 ")}'
            f'<div class="farrow">{rarrow()}</div>{fcol("밤샘 처리",proc_html,"⚙ ")}'
            f'<div class="farrow">{rarrow()}</div>{fcol("아침 출력",out_html,"📤 ")}</div></div>')

def out_html(title, bullets, navid, btn):
    bl="".join(f'<div class="outb">{e(b)}</div>' for b in bullets)
    return f'<div class="outt">{e(title)}</div>{bl}<button class="openbtn" data-nav="{navid}">{e(btn)} →</button>'

def opsflow_section():
    # S1 넓게 월드모델
    s1_in=('<span class="kw">월드모델</span><div style="font-size:11.5px;color:#64748b;margin-bottom:6px">모드: 넓게 입문</div>'
           +_bbar("탐색","ex",50)+_bbar("추적","tr",30)+_bbar("심화","de",20)
           +'<div class="bnd"><span class="inc">포함</span>: 동역학이 제어·계획에 실제 사용<br><span class="exc">제외</span>: 단순 영상생성, 서베이</div>')
    s1_proc=('<ol class="steps">'
             '<li>인테이크 파싱 → <b>경계표</b> 자동 생성</li>'
             '<li>AI 학회 whitelist 검색(OpenReview·Anthology·arXiv) → 후보 <span class="tk">42편</span></li>'
             '<li>경계표 + triage(precision) → <b>6 채택 / 36 제외</b> (scope 15·약근거 11·중복 10)</li>'
             '<li>카드 정리 + 메인그림·도식 + 검증(미확인 뱃지)</li></ol>')
    s1_out=out_html("06:00 보고서 · 월드모델",
                    ["랜드스케이프 5: Dreamer·Genie·DIAMOND·Vista·V-JEPA2","심화 1: DIAMOND (메커니즘+그림+도식)","내일 추천: Diffusion WM 좁히기"],
                    "m01","이 보고서 열기 (탭 1)")
    # S2 되묻기 VLA
    s2_in=('<span class="kw">VLA</span><div style="font-size:11.5px;color:#b45309;font-weight:700;margin-bottom:6px">⚠ 키워드가 너무 넓음</div>'
           '<div style="font-size:11.5px;color:#64748b">→ 다 긁지 않고 되묻기 발동</div>')
    s2_proc=('<div class="qa"><div class="q">Q. VLA가 너무 넓어요. ① 추론효율 ② 공간추론 ③ 휴머노이드 ④ 아키텍처(행동생성) 중?</div>'
             '<div class="a">A. ④ 아키텍처 (행동 생성 방법론)</div></div>'
             '<ol class="steps"><li>좁힌 경계로 재검색 → diffusion/flow/autoregressive 후보</li>'
             '<li>triage 후 비교축 정리(행동생성 방식 대결)</li></ol>')
    s2_out=out_html("보고서 · VLA 행동생성 아키텍처",
                    ["비교표: diffusion(CogACT/RDT/Octo) vs flow(π0) vs AR(OpenVLA)","판정·전환 한 줄로 의사결정","제외: SpatialVLA·TraceVLA(공간입력)"],
                    "m03","이 보고서 열기 (탭 3)")
    # S3 피드백 → 내일
    s3_in=('<div style="font-size:12px;color:#334155;margin-bottom:9px">어제 보고서 끝 버튼 클릭:</div>'
           '<button class="btn" style="background:#1e293b;color:#e2e8f0;border:1px solid #475569;border-radius:9px;padding:8px 12px;font-size:12px;font-weight:700"><span style="display:block;font-size:9.5px;color:#7dd3fc">더 좁게</span>Diffusion WM 심화</button>'
           +'<div style="margin-top:10px">'+_bbar("탐색","ex",10)+_bbar("추적","tr",30)+_bbar("심화","de",60)+'</div>')
    s3_proc=('<ol class="steps"><li>피드백 <b>즉시 강반영</b>: 심화 20 → <span class="tk">60</span> 자동 상향</li>'
             '<li>주제 고정: diffusion policy 계열만 추적</li>'
             '<li>오늘 검색·triage 재실행 (어제 본 논문 중복 제거)</li></ol>')
    s3_out=out_html("내일 보고서 · diffusion policy 심화",
                    ["심화 카드 위주: RDT-1B·CogACT·Octo","어제 대비 새 논문만","계열 지형 갱신"],
                    "m03","관련 보고서 열기 (탭 3)")
    intro=('<div class="ihead" style="margin-bottom:16px"><h1>▶ 운영 흐름 · 입력 → 출력</h1>'
           '<p>"어떤 입력을 넣으면 뭐가 나오는지"를 실제 시나리오 3개로. 출력 박스의 버튼을 누르면 그 보고서 탭으로 이동합니다.</p></div>')
    return ('<div class="wrap">'+intro
            +scen("시나리오 1 · 넓게 입문","넓은 주제를 탐색 비율 높여 지형부터. 후보 많이 긁고 엄격히 추림.",s1_in,s1_proc,s1_out)
            +scen("시나리오 2 · 넓은 키워드 되묻기","키워드가 너무 넓으면 다 긁지 않고 어떤 갈래인지 되묻고 좁힌다.",s2_in,s2_proc,s2_out)
            +scen("시나리오 3 · 피드백 → 내일 변형","보고서 끝 1클릭 피드백이 내일 검색을 즉시 강하게 바꾼다.",s3_in,s3_proc,s3_out)
            +'</div>')

def build_bundle(parts, items):
    # parts: list of (num, typ, body_inner). body_inner = <div class=wrap>..</div>
    tabs=[("home","개요","개요"),("flow","▶","운영 흐름")]
    for num,typ,_ in parts:
        grp,lab=KIND.get(typ,("",typ)); tabs.append((f"m{num}",f"{num}",lab))
    nav="".join(f'<button class="tab" data-nav="{tid}">{e(short)}<span class="tlab">{e(lab)}</span></button>'
                for tid,short,lab in tabs)
    # home tiles
    groups={"콘텐츠":[],"운영":[]}
    for num,typ,fn,tt,ml in items:
        grp,lab=KIND.get(typ,("기타",typ)); groups.setdefault(grp,[]).append((num,lab,tt,ml))
    def tiles(arr):
        return "".join(f'<a class="tile" href="#m{num}" data-nav="m{num}"><div class="tn">{num}</div>'
                       f'<div class="tl">{e(lab)}</div><div class="tt">{e(tt)} · {e(ml)}</div></a>' for num,lab,tt,ml in arr)
    glabels={"콘텐츠":"콘텐츠 케이스 · 실제 논문 grounded","운영":"운영 방식 · 시스템이 어떻게 돌고 보이나","학생":"학생 맞춤 · 개인 관심사 보고서"}
    gblocks="".join(f'<div class="gh">{glabels.get(g,g)}</div><div class="tiles">{tiles(groups[g])}</div>'
                    for g in ["콘텐츠","운영","학생"] if groups.get(g))
    home=(f'<section class="page" id="home"><div class="wrap"><div class="ihead"><h1>🌅 모닝논문 — 목업 모음</h1>'
          f'<p>같은 시스템을 여러 형태로. 콘텐츠(딥/넓게/비교/타분야) + 운영(푸시/인테이크/대시보드/멀티유저) + 학생 맞춤. 위 탭으로 넘기며 마음에 드는 걸 고르세요.</p></div>'
          f'{gblocks}<footer>grounded only · 미확인 수치는 각 목업서 뱃지 표기 · 2026-06-01</footer></div></section>')
    flowsec=f'<section class="page" id="flow">{opsflow_section()}</section>'
    secs=home+flowsec+"".join(f'<section class="page" id="m{num}">{body}</section>' for num,typ,body in parts)
    bcss=CSS+"""
    .ihead{background:linear-gradient(135deg,#1f3a5f,#2c5282);color:#fff;border-radius:16px;padding:24px}
    .ihead h1{margin:0 0 6px;font-size:26px}.ihead p{margin:0;opacity:.9;font-size:14px}
    .gh{font-size:12.5px;font-weight:800;letter-spacing:.1em;text-transform:uppercase;color:#1f3a5f;margin:24px 0 12px}
    .tiles{display:grid;grid-template-columns:1fr 1fr;gap:13px}
    .tile{display:block;background:#fff;border:1px solid #e2e8f0;border-radius:13px;padding:16px 17px;text-decoration:none;color:#1a202c;transition:.15s}
    .tile:hover{transform:translateY(-2px);border-color:#2c5282;box-shadow:0 8px 22px rgba(31,58,95,.15)}
    .tile .tn{font-size:12px;font-weight:800;color:#94a3b8}.tile .tl{font-size:16px;font-weight:800;margin:3px 0}.tile .tt{font-size:12.5px;color:#64748b}
    .navbar{position:sticky;top:0;z-index:50;background:rgba(255,255,255,.95);backdrop-filter:blur(6px);border-bottom:1px solid #e2e8f0;display:flex;gap:4px;overflow-x:auto;padding:8px 12px}
    .tab{flex-shrink:0;background:#f1f5f9;border:1px solid #e2e8f0;border-radius:9px;padding:6px 11px;font-size:12px;font-weight:700;color:#475569;cursor:pointer;display:flex;flex-direction:column;align-items:center;line-height:1.25}
    .tab .tlab{font-size:9.5px;font-weight:600;color:#94a3b8}
    .tab.active{background:#1f3a5f;color:#fff;border-color:#1f3a5f}.tab.active .tlab{color:#cfe0f5}
    .page{display:none}.page.active{display:block}
    .backbar{display:none}
    @media(max-width:560px){.tiles{grid-template-columns:1fr}}
    """
    js="""<script>
    function nav(id){document.querySelectorAll('.page').forEach(p=>p.classList.toggle('active',p.id===id));
    document.querySelectorAll('.tab').forEach(t=>t.classList.toggle('active',t.dataset.nav===id));window.scrollTo(0,0);}
    document.addEventListener('click',function(ev){var el=ev.target.closest('[data-nav]');if(el){ev.preventDefault();nav(el.dataset.nav);}});
    nav('home');
    </script>"""
    return (f'<!DOCTYPE html><html lang="ko"><head><meta charset="UTF-8"><meta name="viewport" content="width=920">'
            f'<title>모닝논문 목업 8개</title><style>{bcss}</style></head><body>'
            f'<div class="navbar">{nav}</div>{secs}{js}</body></html>')

def main():
    items=[]; parts=[]
    for path in sorted(glob.glob(os.path.join(DATA,"0*.json"))):
        d=json.load(open(path,encoding="utf-8"))
        m=d["report_meta"]; typ=m["mockup_type"]; num=os.path.basename(path)[:2]
        fn=f'{num}-{SLUG.get(typ,"x")}.html'
        body=RENDER[typ](d)
        open(os.path.join(HERE,fn),"w",encoding="utf-8").write(head(f'모닝논문 · {m.get("title_topic","")}')+body)
        inner=body.replace('<div class="backbar"><a href="index.html">← 모닝논문 목업 8개 비교</a></div>',"")
        inner=inner.replace("</body></html>","")
        parts.append((num,typ,inner))
        items.append((num,typ,fn,m.get("title_topic",""),m.get("mode_label","")))
        print("built",fn)
    open(os.path.join(HERE,"index.html"),"w",encoding="utf-8").write(build_index(items))
    open(os.path.join(HERE,"all.html"),"w",encoding="utf-8").write(build_bundle(parts,items))
    print("built index.html + all.html")

if __name__=="__main__":
    main()
