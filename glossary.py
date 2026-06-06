#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Glossary tooltip post-processor for Morning Paper reports."""
import html
import re
from html.parser import HTMLParser


TIP_CSS = (
    ".tip{position:relative;display:inline-flex;align-items:center;border-bottom:1px dotted #64748b;cursor:help}"
    ".tip::after{content:attr(data-tip);position:absolute;left:0;bottom:calc(100% + 7px);width:min(320px,72vw);"
    "background:#101828;color:#fff;border-radius:6px;padding:9px 10px;font-size:12px;line-height:1.4;"
    "box-shadow:0 8px 20px rgba(16,24,40,.25);opacity:0;pointer-events:none;transform:translateY(4px);"
    "transition:.12s;z-index:80;white-space:normal}.tip:hover::after,.tip:focus::after{opacity:1;transform:translateY(0)}"
    "@media print{.tip::after{display:none}}"
)


DEFAULT_TERMS = {
    "ablation": "모델 구성요소를 하나씩 제거하거나 바꿔 성능 변화로 기여도를 확인하는 실험입니다.",
    "action prediction": "다음에 클릭, 입력, 스크롤 등 어떤 행동을 해야 하는지 예측하는 평가입니다.",
    "AndroidWorld": "Android 앱 환경에서 agent task setup, success check, teardown을 제공하는 mobile CUA benchmark입니다.",
    "benchmark": "모델이나 방법을 같은 조건에서 비교하기 위해 만든 표준 평가 세트입니다.",
    "calibration": "모델의 confidence가 실제 정답 확률과 얼마나 맞는지 보는 성질입니다.",
    "Computer-Use Agent": "브라우저나 OS 화면을 읽고 클릭, 입력, 도구 호출로 작업을 수행하는 agent입니다.",
    "contrastive learning": "비슷한 샘플은 가깝게, 다른 샘플은 멀게 표현을 학습하는 방식입니다.",
    "CUA": "Computer-Use Agent. 브라우저, 데스크톱, 모바일 GUI를 직접 조작해 작업을 수행하는 agent 계열입니다.",
    "diffusion policy": "노이즈를 점진적으로 제거하는 diffusion 방식으로 행동 시퀀스를 생성하는 정책입니다.",
    "evaluator reliability": "사람 또는 judge model이 agent trajectory를 일관되게 채점하는 정도입니다.",
    "embedding": "텍스트, 이미지, 상태 등을 모델이 계산하기 쉬운 벡터로 표현한 값입니다.",
    "execution-based evaluation": "정답 문자열 대신 실제 앱 상태, 파일, UI 상태 변화 등을 검사하는 평가입니다.",
    "evaluation protocol": "데이터, baseline, metric, 반복 횟수 등 평가 절차를 정한 규칙입니다.",
    "fine-tuning": "이미 학습된 모델을 특정 데이터나 작업에 맞게 추가 학습하는 과정입니다.",
    "GUI-only": "agent가 외부 도구 없이 화면 관찰과 클릭/입력 같은 GUI primitive만 사용하는 설정입니다.",
    "GUI grounding": "화면의 버튼, 입력창, 아이콘 같은 UI 요소를 자연어 지시나 좌표와 연결하는 능력입니다.",
    "human-centric": "leaderboard 점수보다 실제 사용자의 task, preference, 판단 비용을 중심에 둔 평가 방식입니다.",
    "in-context learning": "파라미터 업데이트 없이 prompt 안의 예시와 문맥만으로 새 작업을 수행하는 능력입니다.",
    "interactive computer environment": "실제 OS, 브라우저, 모바일 앱 안에서 agent가 연속 행동을 수행하고 상태 변화를 검사하는 평가 환경입니다.",
    "leaderboard": "모델 또는 agent를 같은 benchmark score로 순위화한 표입니다. 비교 조건 차이를 숨길 수 있습니다.",
    "long-horizon": "한두 단계가 아니라 여러 행동이 이어져야 성공하는 긴 작업 설정입니다.",
    "long-horizon trajectory": "한 번의 정답 예측이 아니라 여러 단계 행동 trajectory 전체에서 성공과 오류 전파를 보는 설정입니다.",
    "MCP": "Model Context Protocol. agent가 외부 도구나 서버와 연결되는 표준적 인터페이스로 쓰입니다.",
    "metric": "성공률, 정확도, 비용처럼 성능을 숫자로 측정하는 기준입니다.",
    "OOD": "Out-of-distribution. 학습 때 보던 분포와 다른 상황이나 데이터입니다.",
    "OSWorld": "real computer environment에서 open-ended task를 수행하게 하는 대표 CUA benchmark입니다.",
    "policy": "관찰된 상태에서 어떤 행동을 할지 정하는 모델 또는 의사결정 규칙입니다.",
    "policy compliance": "task를 수행하면서 서비스 정책, 사용자 의도, 안전 규칙을 지키는지 보는 기준입니다.",
    "process reward": "최종 성공뿐 아니라 중간 행동 과정의 품질에도 보상을 주는 방식입니다.",
    "reinforcement learning": "행동 결과로 받은 보상을 최대화하도록 정책을 학습하는 방법입니다.",
    "retrieval": "외부 문서나 데이터베이스에서 관련 정보를 찾아 모델 입력에 넣는 과정입니다.",
    "reward model": "출력이나 행동이 얼마나 좋은지 점수화하는 모델입니다.",
    "side effect": "목표 task 외에 파일 변경, 메일 발송, 설정 변경처럼 원치 않는 환경 변화를 만든 결과입니다.",
    "tool invocation": "agent가 GUI 조작 외에 API, MCP server, automation tool을 호출하는 행동입니다.",
    "trajectory": "agent가 관찰, 추론, 클릭, 입력, 도구 호출을 거쳐 남기는 행동 sequence입니다.",
    "WebArena": "웹사이트 기반 agent benchmark의 대표 계열입니다. web-agent 평가 논문들의 baseline으로 자주 쓰입니다.",
    "VLA": "Vision-Language-Action 모델. 이미지와 언어 지시를 받아 로봇 행동까지 예측하는 계열입니다.",
    "world model": "환경이 다음에 어떻게 변할지 예측하는 모델입니다.",
    "zero-shot": "해당 작업 예시로 추가 학습하지 않고 바로 수행하는 설정입니다.",
}

EXTRA_DENSE_TERMS = {
    "Aave": "암호화폐 예치와 대출을 스마트컨트랙트로 수행하는 대표 DeFi lending protocol입니다.",
    "agent-based market simulator": "여러 거래 주체의 주문 행동을 흉내 내 시장 변화를 만드는 시뮬레이터입니다.",
    "ALFWorld": "가정 내 물체 찾기·조작 과제를 텍스트/시각 환경에서 푸는 embodied AI 벤치마크입니다.",
    "Blocksworld": "블록을 쌓고 옮기는 고전 계획 문제로, planner의 논리적 강건성을 보기에 좋습니다.",
    "censored data": "관찰 기간 안에 사건이 아직 일어나지 않아 정확한 발생 시간을 모르는 데이터입니다.",
    "closed-loop": "행동 결과가 환경에 반영되고, 그 바뀐 상태를 다시 보며 다음 행동을 정하는 구조입니다.",
    "conditional diffusion model": "조건 정보를 넣어 원하는 성질의 데이터를 생성하도록 만든 diffusion model입니다.",
    "controllability": "생성 모델이 목표 변동성·수익률 같은 조건을 따라 결과를 만들 수 있는 정도입니다.",
    "crypto": "블록체인 기반 자산과 그 시장 데이터를 가리키는 축약 표현입니다.",
    "DeFi": "은행 없이 스마트컨트랙트로 대출, 거래, 예치 등을 수행하는 탈중앙 금융입니다.",
    "diffusion model": "노이즈에서 시작해 점진적으로 데이터를 복원하며 샘플을 생성하는 모델 계열입니다.",
    "downstream": "생성이나 표현 학습 뒤 실제로 적용하는 후속 작업 또는 평가입니다.",
    "embodied": "텍스트만 다루지 않고 관측, 이동, 조작처럼 환경 안 행동이 포함된 설정입니다.",
    "embodied AI": "시뮬레이터나 로봇 환경에서 보고 움직이며 과제를 수행하는 AI 분야입니다.",
    "event-time": "고정된 초 단위가 아니라 주문·취소·체결 같은 이벤트 발생 순서로 시간을 보는 방식입니다.",
    "execution timing": "주문을 지금 낼지, 기다릴지, 쪼갤지 결정하는 실행 시점 문제입니다.",
    "foundation simulator": "대규모 데이터로 학습해 여러 시장 상황을 범용적으로 흉내 내는 시뮬레이터입니다.",
    "goal-action misalignment": "사용자 목표 표현과 실제 가능한 행동 표현이 다르게 적혀 생기는 불일치입니다.",
    "grounding": "추상적 언어 지시를 실제 물체, 상태, 화면 요소, 행동과 연결하는 과정입니다.",
    "GRPO": "여러 후보 행동의 상대적 보상으로 정책을 업데이트하는 강화학습 최적화 계열입니다.",
    "inter-arrival time": "연속된 두 주문 이벤트 사이의 시간 간격입니다.",
    "latent": "모델 내부에서 직접 관찰되지 않지만 정보를 압축해 담는 숨은 표현입니다.",
    "LIBERO": "로봇 조작 정책의 공간·물체·목표·긴 과제 일반화를 평가하는 시뮬레이션 벤치마크입니다.",
    "Limit Order Book": "거래소에 쌓인 매수·매도 지정가 주문을 가격 수준별로 보여주는 장부입니다.",
    "LOB": "Limit Order Book. 가격별 대기 주문과 체결 우선순위를 담은 주문 장부입니다.",
    "LOBSTER": "실제 거래소 limit order book 데이터를 연구용 형식으로 제공하는 대표 데이터 소스입니다.",
    "market impact": "내 주문 자체가 가격과 LOB 상태를 움직이는 효과입니다.",
    "market regime": "상승장, 하락장, 고변동성 구간처럼 시장이 보이는 상태 구간입니다.",
    "matching engine": "매수·매도 주문을 거래소 규칙에 따라 체결시키는 시스템입니다.",
    "mid-price": "최우선 매수호가와 최우선 매도호가의 중간값으로 보는 기준 가격입니다.",
    "MLLM": "Multimodal Large Language Model. 이미지와 텍스트 등 여러 입력을 함께 다루는 대형 모델입니다.",
    "NL-PDDL": "PDDL의 행동 조건과 효과를 자연어 표현으로 확장한 계획 표현입니다.",
    "on-chain data": "블록체인에 공개 기록된 거래, 지갑, 계약 실행 같은 원장 기반 데이터입니다.",
    "open-world planning": "모든 물체·상태·행동을 미리 안다고 가정하지 않는 계획 설정입니다.",
    "order arrival rate": "단위 시간에 새 주문 이벤트가 얼마나 자주 들어오는지를 나타냅니다.",
    "order flow": "시장에 들어오는 주문·취소·체결 이벤트의 시간순 흐름입니다.",
    "PDDL": "Planning Domain Definition Language. 행동의 조건과 효과를 논리식으로 적는 계획 언어입니다.",
    "price-time priority": "더 좋은 가격, 같은 가격이면 더 먼저 낸 주문이 우선 체결되는 거래소 규칙입니다.",
    "queue position": "같은 가격에 대기 중인 주문들 사이에서 내 주문이 체결될 순서입니다.",
    "restricted mean survival time": "정해진 시간 범위 안에서 평균적으로 얼마나 생존하는지 요약하는 지표입니다.",
    "rollout": "정책이나 planner가 실제 또는 시뮬레이션 환경에서 끝까지 행동을 실행해 보는 과정입니다.",
    "self-correction": "모델이 자신의 이전 판단이나 실행 결과를 보고 계획을 수정하는 능력입니다.",
    "SimplerEnv": "로봇 조작 모델을 표준화된 시뮬레이션 장면에서 비교하기 위한 평가 환경입니다.",
    "stress simulation": "급변동, 유동성 부족, 마감 임박 같은 어려운 조건을 일부러 만들어 실험하는 시뮬레이션입니다.",
    "Success Rate": "시뮬레이션 과제 중 목표를 끝까지 성공한 비율로, embodied benchmark의 핵심 지표입니다.",
    "survival modeling": "어떤 사건이 발생하기까지 걸리는 시간을 예측하는 통계·머신러닝 문제입니다.",
    "task success rate": "주어진 작업을 최종 상태 기준으로 성공한 비율입니다.",
    "time-series generation": "실제 시계열과 비슷한 흐름을 갖는 새 시계열 데이터를 생성하는 과제입니다.",
    "token usage": "모델이 입력과 출력을 처리하며 사용한 토큰 수로, 비용과 지연시간에 영향을 줍니다.",
    "visual plan latent": "긴 언어 계획을 action model이 쓰기 쉬운 압축된 시각적 궤적 표현으로 바꾼 것입니다.",
}


SKIP_TAGS = {"a", "head", "title", "script", "style", "svg", "math", "code", "pre", "textarea", "button"}


def _term_items(data):
    terms = dict(DEFAULT_TERMS)
    terms.update(EXTRA_DENSE_TERMS)
    for key in ("glossary", "glossary_terms", "terms"):
        raw = data.get(key) if isinstance(data, dict) else None
        if not isinstance(raw, list):
            continue
        for item in raw:
            if isinstance(item, dict):
                term = (item.get("term") or item.get("name") or "").strip()
                definition = (item.get("definition") or item.get("explanation") or item.get("tip") or "").strip()
            else:
                term, definition = "", ""
            if term and definition:
                terms[term] = definition
    return [(t, d) for t, d in terms.items() if len(t) >= 2 and len(d) >= 4]


def _compile_terms(items):
    if not items:
        return None, {}
    # Prefer longer terms so "GUI grounding" wins before "grounding".
    items = sorted(items, key=lambda x: len(x[0]), reverse=True)
    defs = {t.lower(): d for t, d in items}
    parts = []
    for term, _ in items:
        escaped = re.escape(term)
        if re.search(r"[\w]", term, re.ASCII):
            parts.append(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % escaped)
        else:
            parts.append(escaped)
    return re.compile("|".join(parts), re.I), defs


class _TooltipHTMLParser(HTMLParser):
    def __init__(self, pattern, definitions, max_hits=180, max_per_term=3):
        super().__init__(convert_charrefs=False)
        self.pattern = pattern
        self.definitions = definitions
        self.max_hits = max_hits
        self.max_per_term = max_per_term
        self.out = []
        self.skip_depth = 0
        self.tip_depth = 0
        self.used = {}
        self.hits = 0

    def handle_starttag(self, tag, attrs):
        attr_txt = "".join(" %s" % k if v is None else ' %s="%s"' % (k, html.escape(v, quote=True)) for k, v in attrs)
        self.out.append("<%s%s>" % (tag, attr_txt))
        classes = " ".join(v for k, v in attrs if k == "class" and v)
        if tag.lower() in SKIP_TAGS:
            self.skip_depth += 1
        if "tip" in classes.split():
            self.tip_depth += 1

    def handle_startendtag(self, tag, attrs):
        attr_txt = "".join(" %s" % k if v is None else ' %s="%s"' % (k, html.escape(v, quote=True)) for k, v in attrs)
        self.out.append("<%s%s/>" % (tag, attr_txt))

    def handle_endtag(self, tag):
        self.out.append("</%s>" % tag)
        if tag.lower() in SKIP_TAGS and self.skip_depth:
            self.skip_depth -= 1
        if self.tip_depth and tag.lower() == "span":
            self.tip_depth -= 1

    def handle_entityref(self, name):
        self.out.append("&%s;" % name)

    def handle_charref(self, name):
        self.out.append("&#%s;" % name)

    def handle_comment(self, data):
        self.out.append("<!--%s-->" % data)

    def handle_decl(self, decl):
        self.out.append("<!%s>" % decl)

    def handle_data(self, data):
        if self.skip_depth or self.tip_depth or self.hits >= self.max_hits:
            self.out.append(data)
            return

        def repl(m):
            if self.hits >= self.max_hits:
                return m.group(0)
            term = m.group(0)
            key = term.lower()
            if self.used.get(key, 0) >= self.max_per_term:
                return term
            definition = self.definitions.get(key)
            if not definition:
                return term
            self.used[key] = self.used.get(key, 0) + 1
            self.hits += 1
            return '<span class="tip" data-tip="%s" tabindex="0">%s</span>' % (
                html.escape(definition, quote=True),
                html.escape(term),
            )

        self.out.append(self.pattern.sub(repl, data))


def _inject_css(doc):
    if ".tip::after" in doc:
        return doc
    pos = doc.rfind("</style>")
    if pos >= 0:
        return doc[:pos] + TIP_CSS + doc[pos:]
    head = doc.find("</head>")
    if head >= 0:
        return doc[:head] + "<style>%s</style>" % TIP_CSS + doc[head:]
    return "<style>%s</style>" % TIP_CSS + doc


def apply_glossary(html_doc, data):
    pattern, definitions = _compile_terms(_term_items(data or {}))
    if not pattern:
        return html_doc
    parser = _TooltipHTMLParser(pattern, definitions)
    parser.feed(html_doc)
    parser.close()
    return _inject_css("".join(parser.out))
