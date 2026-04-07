import streamlit as st
import anthropic
import json
import re
from datetime import datetime

# ── 페이지 설정 ────────────────────────────────────────────
st.set_page_config(
    page_title="클라우드바우처 이용계획서 자동 작성기",
    page_icon="📋",
    layout="wide"
)

# ── 스타일 ─────────────────────────────────────────────────
st.markdown("""
<style>
    .main-header {
        background: linear-gradient(135deg, #1e3a8a, #2563eb);
        color: white; padding: 24px; border-radius: 10px;
        margin-bottom: 24px; text-align: center;
    }
    .part-header {
        background: #1e3a8a; color: white; padding: 10px 16px;
        border-radius: 6px; font-weight: 800; font-size: 16px;
        margin: 24px 0 12px;
    }
    .sec-header {
        background: #374151; color: white; padding: 8px 14px;
        border-radius: 5px; font-weight: 700; font-size: 14px;
        margin: 14px 0 8px;
    }
    .sec-header-hi {
        background: #1d4ed8; color: white; padding: 8px 14px;
        border-radius: 5px; font-weight: 700; font-size: 14px;
        margin: 14px 0 8px;
    }
    .badge { background: #fbbf24; color: black; border-radius: 99px;
        padding: 1px 8px; font-size: 11px; font-weight: 800; margin-left: 8px; }
    .content-box {
        background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px;
        padding: 14px; white-space: pre-wrap; line-height: 1.9;
        font-size: 14px; margin-bottom: 8px;
    }
    .as-is-box {
        background: #fff1f2; border: 1px solid #fecaca; border-radius: 6px;
        padding: 10px 12px; margin-bottom: 8px; color: #7f1d1d; line-height: 1.7;
    }
    .to-be-box {
        background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 6px;
        padding: 10px 12px; margin-bottom: 8px; color: #14532d; line-height: 1.7;
    }
    .company-badge {
        background: linear-gradient(135deg, #ecfdf5, #d1fae5);
        border: 1px solid #6ee7b7; border-radius: 10px;
        padding: 14px 18px; margin-bottom: 16px;
    }
    .success-box {
        background: linear-gradient(135deg, #1e3a8a, #2563eb);
        color: white; border-radius: 12px; padding: 20px;
        text-align: center; margin-top: 24px;
    }
    .chk-checked { color: #1d4ed8; font-weight: 700; }
    .chk-unchecked { color: #94a3b8; }
</style>
""", unsafe_allow_html=True)

# ── 상수 ───────────────────────────────────────────────────
COMMERCE_OS = """CommerceOS (SaaS) - AI 올인원 비즈니스 플랫폼:
1. Multi-LLM 통합: Claude, Gemini, GPT-4o 등 50종+ AI 모델을 팀 계정 하나로 통합 제공
2. AI 에이전트 빌더: 데이터 취합→분석→리포트 자동 전송 등 반복업무 100% 자동화
3. 데이터 시각화 대시보드: 사내 데이터 분석, 커스텀 대시보드, 데이터 기반 경영 지원"""

SYSTEM_PROMPT = f"""당신은 클라우드바우처 이용계획서 작성 전문가입니다.
수요기업이 제출한 사전진단 설문 PDF를 분석하여 클라우드바우처 이용계획서를 작성합니다.
반드시 순수 JSON만 반환하고, 마크다운 백틱 없이 응답하세요.

공급 서비스: {COMMERCE_OS}

작성 원칙:
- 배점 최고: 서비스 이용 계획 적절성(30점), 디지털 전환 및 선도사례 가능성(30점)
- PDF 기업의 실제 언어와 현황을 그대로 반영하여 구체적으로 작성
- CommerceOS 3가지 기능을 기업 실제 업무와 1:1 연결
- AS-IS는 실제 문제를, TO-BE는 CommerceOS 도입 후 변화를 명확히 대비
- 심화컨설팅은 SaaS 도입 외 데이터 이관·AI 활용 전략 포함
- 정보 없는 항목은 null
- 본문 형태: "1)\\n⃝ 내용\\n⃝ 내용\\n2)\\n⃝ 내용" 사용"""

PROMPTS = [
    {
        "label": "파트 1 · 기업 현황 분석 중...",
        "key": "p0",
        "msg": """사전진단 PDF를 분석하여 아래 JSON만 반환 (백틱 없이):
{
  "companyName": "기업명",
  "contact": "담당자명 / 연락처 / 이메일",
  "companySummary": "업종 및 주력사업 한줄 요약",
  "ga_content": "가.기업비즈니스현황 (1)⃝⃝2)⃝ 형태)",
  "na_services": [{"supplier":"공급기업명","product":"제품명","cost":"월이용료","period":"계약기간"}],
  "da_checklist": {
    "cloudType": "미도입/온프레미스 or 민간클라우드 or 자체클라우드",
    "purpose": "해당하는것 쉼표구분: 신규시스템도입 / 기존시스템클라우드전환 / 서비스확장 / 기타",
    "purposeEtc": "기타내용 또는 null",
    "readiness": "조사실무검토 or 추진계획수립 or 모델설계전사준비 or 진행단계",
    "method": "PublicCloud or PrivateCloud or HybridCloud or 컨설팅후결정",
    "plan": "기도입 or 2026년상반기 or 2026년하반기 or 일정미정",
    "budget": "예산책정완료 or 예산책정중 or 컨설팅후예산책정 or 예산없음",
    "budgetAmount": "예산금액(억원숫자) 또는 null",
    "itStaff": "전담인력있음 or 외주유지보수 or 전담부재",
    "itStaffCost": "전담인력예산(억원숫자) 또는 null",
    "dataManagement": "해당하는것 쉼표구분: 개인PC/USB / 사내서버NAS / 클라우드 / ERP/MES전사통합",
    "systemScale": "운영시스템규모 추정텍스트 또는 null"
  }
}"""
    },
    {
        "label": "파트 2-1 · 이용목적 & 세부계획 작성 중...",
        "key": "p1",
        "msg": """사전진단 PDF를 분석하여 아래 JSON만 반환 (백틱 없이):
{
  "ga_content": "가.이용목적 (현한계점→클라우드필요성→CommerceOS해결, 1)⃝⃝2)⃝ 형태)",
  "na_detail": "나.세부이용계획 (CommerceOS 3기능을 기업실제업무에 각각연결, 1)⃝⃝2)⃝ 형태)"
}"""
    },
    {
        "label": "파트 2-2 · AS-IS/TO-BE & 컨설팅 작성 중...",
        "key": "p2",
        "msg": """사전진단 PDF를 분석하여 아래 JSON만 반환 (백틱 없이):
{
  "asIs": ["현황문제점1","문제점2","문제점3"],
  "toBe": ["CommerceOS도입후개선1","개선2","개선3"],
  "ra_checked": ["해당MSP컨설팅분야1","분야2"],
  "ra_reason": "선택근거 한줄",
  "ma_content": "마.MSP심화컨설팅상세 (SaaS+데이터이관+AI로드맵+보안, 매우구체적으로, 1)⃝⃝2)⃝ 형태)"
}"""
    },
    {
        "label": "파트 3~4 · 기대효과 & 향후계획 작성 중...",
        "key": "p3",
        "msg": """사전진단 PDF를 분석하여 아래 JSON만 반환 (백틱 없이):
{
  "p3_content": "기대효과 (정량+정성, 구체적수치포함, 1)⃝⃝2)⃝ 형태)",
  "p3_kpis": [{"item":"성과지표항목","target":"목표치"}],
  "p4_content": "사업종료후계획 (지속활용·기능확장·조직변화·중장기로드맵, 1)⃝⃝2)⃝ 형태)"
}"""
    },
]

MSP_ITEMS = [
    ("IaaS", "기존 시스템의 IaaS*, PaaS**, SaaS*** 등 전환 방안",
     "* IaaS : 클라우드 기반의 서버, 스토리지, 네트워크, 보안 등의 서비스 이용\n"
     "** PaaS : 클라우드 기반의 애플리케이션 개발/제공 환경 플랫폼 서비스 이용\n"
     "*** SaaS : 클라우드 기반에서 동작하는 소프트웨어 서비스 이용"),
    ("백업", "클라우드 기반의 백업 / 재해복구환경 도입(전환) 방안", ""),
    ("데스크탑", "클라우드 기반의 데스크탑 가상화 서비스 도입 방안", ""),
    ("AI", "클라우드 기반의 신기술 플랫폼(AI, BigData 등) 및 시스템 도입 방안", ""),
    ("글로벌", "글로벌 서비스 제공을 위한 해외 리전 기반 클라우드 도입 방안", ""),
]

# ── 유틸 함수 ──────────────────────────────────────────────
def inc(s, kw):
    return kw.replace(" ", "").lower() in (s or "").replace(" ", "").lower()

def chk_html(checked, label):
    if checked:
        return f'<span class="chk-checked">☑ {label}</span>'
    return f'<span class="chk-unchecked">☐ {label}</span>'

def parse_json(text):
    clean = re.sub(r'```json|```', '', text).strip()
    return json.loads(clean)

# ── API 호출 ───────────────────────────────────────────────
def call_api(client, pdf_bytes, user_msg):
    import base64
    pdf_b64 = base64.b64encode(pdf_bytes).read() if hasattr(pdf_bytes, 'read') else base64.b64encode(pdf_bytes).decode()
    
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=4000,
        system=SYSTEM_PROMPT,
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "document",
                    "source": {
                        "type": "base64",
                        "media_type": "application/pdf",
                        "data": pdf_b64
                    }
                },
                {"type": "text", "text": user_msg}
            ]
        }]
    )
    return parse_json(response.content[0].text)

# ── PDF 출력 생성 ──────────────────────────────────────────
def build_html_output(parts):
    p0 = parts.get("p0", {})
    p1 = parts.get("p1", {})
    p2 = parts.get("p2", {})
    p3 = parts.get("p3", {})
    cl = p0.get("da_checklist", {})

    msp_rows = ""
    for key, label, sub in MSP_ITEMS:
        checked = any(inc(r, key) for r in (p2.get("ra_checked") or []))
        icon = "☑" if checked else "☐"
        color = "#1d4ed8" if checked else "#6b7280"
        sub_html = f"<div style='font-size:11px;color:#94a3b8;margin-top:3px;white-space:pre-line'>{sub}</div>" if sub else ""
        msp_rows += f"<tr><td style='padding:9px 14px;border:1px solid #e2e8f0;'><span style='color:{color};font-weight:700'>{icon}</span> {label}{sub_html}</td></tr>"

    na_services_rows = "".join(
        f"<tr><td>{s.get('supplier','-')}</td><td>{s.get('product','-')}</td>"
        f"<td>{s.get('cost','-')}</td><td>{s.get('period','-')}</td></tr>"
        for s in (p0.get("na_services") or [])
    )

    kpi_rows = "".join(
        f"<tr><td>{k.get('item','')}</td><td style='color:#1e40af;font-weight:700'>{k.get('target','')}</td></tr>"
        for k in (p3.get("p3_kpis") or [])
    )

    asis_html = "".join(f"<div style='background:#fff1f2;border:1px solid #fecaca;border-radius:5px;padding:8px 10px;margin-bottom:6px;color:#7f1d1d'>{v}</div>" for v in (p2.get("asIs") or []))
    tobe_html = "".join(f"<div style='background:#f0fdf4;border:1px solid #bbf7d0;border-radius:5px;padding:8px 10px;margin-bottom:6px;color:#14532d'>{v}</div>" for v in (p2.get("toBe") or []))

    html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<title>클라우드바우처 이용계획서 - {p0.get('companyName','')}</title>
<style>
  body {{ font-family: 'Malgun Gothic','Apple SD Gothic Neo',sans-serif; font-size:13px; color:#1e293b; margin:40px; line-height:1.8; }}
  h1 {{ font-size:20px; text-align:center; margin-bottom:4px; }}
  .sub {{ text-align:center; font-size:12px; color:#64748b; margin-bottom:28px; }}
  .ph {{ background:#1e3a8a; color:#fff; padding:8px 14px; border-radius:4px; font-weight:800; font-size:14px; margin:24px 0 12px; }}
  .sh {{ background:#374151; color:#fff; padding:7px 12px; border-radius:4px; font-weight:700; font-size:13px; margin:14px 0 8px; }}
  .sh.hi {{ background:#1d4ed8; }}
  .cb {{ background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:12px 14px; white-space:pre-wrap; line-height:1.9; margin-bottom:8px; }}
  table {{ width:100%; border-collapse:collapse; margin-bottom:8px; }}
  th,td {{ border:1px solid #e2e8f0; padding:7px 10px; }}
  th {{ background:#f1f5f9; font-weight:600; text-align:center; font-size:12px; }}
  .grid2 {{ display:grid; grid-template-columns:1fr 1fr; gap:12px; }}
  .sup {{ background:#fefce8; }}
  .note {{ font-size:11px; color:#64748b; margin-top:6px; line-height:1.7; }}
  @media print {{ body {{ margin:20px; }} }}
</style>
</head>
<body>
<h1>클라우드서비스 이용계획서</h1>
<div class="sub">{p0.get('companyName','')} {('| ' + p0.get('contact','')) if p0.get('contact') else ''}</div>

<div class="ph">1. 기업 현황</div>
<div class="sh">가. 기업 비즈니스 현황</div>
<div class="cb">{(p0.get('ga_content') or '').replace('<','&lt;')}</div>

<div class="sh">나. IT 인프라 현황</div>
<table><thead><tr><th>공급기업명</th><th>제품/서비스명</th><th>이용료(월간)</th><th>이용(계약) 기간</th></tr></thead>
<tbody>{na_services_rows}</tbody></table>

<div class="sh">다. IT 인프라 체크리스트</div>
<table>
  <tr><td style="width:155px;background:#f8fafc;font-weight:600;">클라우드 컴퓨팅<br>구성 유형(현황)</td>
  <td>{chk_html(inc(cl.get('cloudType',''),'미도입') or inc(cl.get('cloudType',''),'온프레미스'),'미도입/온프레미스')} &nbsp;
  {chk_html(inc(cl.get('cloudType',''),'민간'),'민간 클라우드')} &nbsp;
  {chk_html(inc(cl.get('cloudType',''),'자체'),'자체 클라우드')}</td></tr>
  <tr><td style="background:#f8fafc;font-weight:600;">클라우드 컴퓨팅<br>도입 목적</td>
  <td>{chk_html(inc(cl.get('purpose',''),'신규'),'신규 시스템 도입')} &nbsp;
  {chk_html(inc(cl.get('purpose',''),'기존') or inc(cl.get('purpose',''),'전환'),'기존 시스템의 클라우드 전환')}<br>
  {chk_html(inc(cl.get('purpose',''),'서비스확장'),'서비스 확장')} &nbsp;
  {chk_html(inc(cl.get('purpose',''),'기타'),'기타')}</td></tr>
  <tr><td style="background:#f8fafc;font-weight:600;">클라우드 컴퓨팅<br>도입 준비도</td>
  <td>{chk_html(inc(cl.get('readiness',''),'조사') or inc(cl.get('readiness',''),'실무검토'),'클라우드 도입을 위한 조사 또는 실무 검토 단계')}<br>
  {chk_html(inc(cl.get('readiness',''),'추진계획') or inc(cl.get('readiness',''),'계획수립'),'정보화 담당 부서내 클라우드 도입 추진 계획 수립 단계')}<br>
  {chk_html(inc(cl.get('readiness',''),'모델설계') or inc(cl.get('readiness',''),'전사준비'),'클라우드 도입/전환 모델 설계 또는 전사적 도입 준비 단계')}<br>
  {chk_html(inc(cl.get('readiness',''),'진행단계') or inc(cl.get('readiness',''),'진행'),'클라우드 도입/전환 진행 단계')}</td></tr>
  <tr><td style="background:#f8fafc;font-weight:600;">클라우드 컴퓨팅<br>도입 방식</td>
  <td>{chk_html(inc(cl.get('method',''),'Public'),'Public Cloud : 클라우드 서비스 이용(Multi Cloud 포함)')}<br>
  {chk_html(inc(cl.get('method',''),'Private'),'Private Cloud : 자체 전산실에 클라우드 환경 구축')}<br>
  {chk_html(inc(cl.get('method',''),'Hybrid'),'Hybrid Cloud : Public Cloud + Private Cloud')}<br>
  {chk_html(inc(cl.get('method',''),'컨설팅'),'컨설팅 결과에 따라 도입 방식 결정 예정')}</td></tr>
  <tr><td style="background:#f8fafc;font-weight:600;">클라우드 컴퓨팅<br>도입 계획</td>
  <td>{chk_html(inc(cl.get('plan',''),'기도입'),'기도입')} &nbsp;
  {chk_html(inc(cl.get('plan',''),'상반기'),'2026년 상반기')}<br>
  {chk_html(inc(cl.get('plan',''),'하반기'),'2026년 하반기')} &nbsp;
  {chk_html(inc(cl.get('plan',''),'미정'),'도입 일정 미정')}</td></tr>
  <tr><td style="background:#f8fafc;font-weight:600;">클라우드 컴퓨팅<br>도입 예산 책정</td>
  <td>{chk_html(inc(cl.get('budget',''),'책정완료') or inc(cl.get('budget',''),'책정되어있음'), f"예산이 책정되어 있음 (예산 : {cl.get('budgetAmount','___')}억원)")} &nbsp;
  {chk_html(inc(cl.get('budget',''),'책정중'),'예산 책정 중임')}<br>
  {chk_html(inc(cl.get('budget',''),'컨설팅후'),'컨설팅 결과에 따라 예산 책정 예정')} &nbsp;
  {chk_html(inc(cl.get('budget',''),'예산없음') or inc(cl.get('budget',''),'있지않음'),'예산이 책정되어 있지 않음')}</td></tr>
  <tr><td style="background:#f8fafc;font-weight:600;">IT 전담인력 유무</td>
  <td>{chk_html(inc(cl.get('itStaff',''),'전담인력있음'),'전담인력 있음')} &nbsp;
  {chk_html(inc(cl.get('itStaff',''),'외주'),'외주 유지보수')} &nbsp;
  {chk_html(inc(cl.get('itStaff',''),'부재'),'전담 부재')}</td></tr>
  <tr><td style="background:#f8fafc;font-weight:600;">데이터 관리체계</td>
  <td>{chk_html(inc(cl.get('dataManagement',''),'개인PC') or inc(cl.get('dataManagement',''),'USB'),'개인 PC, USB 개별 저장')} &nbsp;
  {chk_html(inc(cl.get('dataManagement',''),'사내서버') or inc(cl.get('dataManagement',''),'NAS'),'사내 서버 또는 NAS')}<br>
  {chk_html(inc(cl.get('dataManagement',''),'클라우드') or inc(cl.get('dataManagement',''),'구글') or inc(cl.get('dataManagement',''),'네이버'),'클라우드(네이버, 구글드라이브 등)')} &nbsp;
  {chk_html(inc(cl.get('dataManagement',''),'ERP') or inc(cl.get('dataManagement',''),'MES'),'전사 통합관리 시스템(ERP, MES 등)')}</td></tr>
  <tr><td style="background:#f8fafc;font-weight:600;">운영시스템<br>(보유 IT자산) 규모</td>
  <td>{cl.get('systemScale') or '응용시스템 #개, 서버 #대, 스토리지 #대 — 수요기업 직접 확인 필요'}</td></tr>
</table>

<div class="ph">2. 클라우드서비스 지원 필요성</div>
<div class="sh hi">가. 이용목적 <span style="background:#fbbf24;color:#000;border-radius:99px;padding:1px 7px;font-size:10px;font-weight:800">배점 높음</span></div>
<div class="cb">{(p1.get('ga_content') or '').replace('<','&lt;')}</div>

<div class="sh">나-1. 이용계획 총괄표</div>
<table>
  <tr><td rowspan="2" style="text-align:center;font-weight:600;background:#f8fafc;width:140px">서비스 분야<br><small style="font-weight:400;color:#64748b">(MES, ERP, IaaS 등)</small></td>
  <td colspan="3" style="text-align:center;font-weight:600;background:#f8fafc">지원금 이용 계획 (26년 공급기업 Pool에서 기재)</td></tr>
  <tr><th>희망 서비스</th><th>금액(월/1회)</th><th>사용기간(시작일/종료일)</th></tr>
  <tr><td style="text-align:center">SaaS</td><td style="text-align:center">CommerceOS</td><td style="text-align:center">5,880만원</td><td style="text-align:center">2026-06-01 ~ 2026-12-31</td></tr>
  <tr style="background:#f8fafc"><td colspan="2" style="text-align:center;font-weight:600">정상금액 합계(원)</td><td colspan="2" style="text-align:center">5,880만원</td></tr>
  <tr class="sup"><td colspan="2" style="text-align:center"><strong style="color:#1d4ed8">서비스 지원금 합계(원)</strong><br><small style="color:#ef4444">* 최대금액(4,410만원)을 초과할 수 없음</small></td>
  <td colspan="2" style="text-align:center"><strong style="font-size:15px">4,410만원</strong> <span style="background:#1d4ed8;color:#fff;border-radius:4px;padding:1px 8px;font-size:12px;font-weight:700">75%</span></td></tr>
</table>
<div class="note">※ 본 사업은 서비스 공급기업 규모(중소/중견 75%, 대기업 70%)에 따라 지원금 비율이 차등 지원 되나, 이용계획서는 참여 기업 편의를 위해 75%로 일괄 계산된 수치를 표기합니다.</div>

<div class="sh hi">나-2. 클라우드서비스 세부 이용계획 <span style="background:#fbbf24;color:#000;border-radius:99px;padding:1px 7px;font-size:10px;font-weight:800">배점 높음</span></div>
<div class="cb">{(p1.get('na_detail') or '').replace('<','&lt;')}</div>

<div class="sh hi">다. 클라우드 도입 및 개선 방향 (AS-IS → TO-BE) <span style="background:#fbbf24;color:#000;border-radius:99px;padding:1px 7px;font-size:10px;font-weight:800">배점 높음</span></div>
<div class="grid2">
  <div><div style="font-weight:700;font-size:11px;color:#dc2626;margin-bottom:6px">AS-IS 현황 문제점</div>{asis_html}</div>
  <div><div style="font-weight:700;font-size:11px;color:#16a34a;margin-bottom:6px">TO-BE CommerceOS 도입 후</div>{tobe_html}</div>
</div>

<div class="sh">라. MSP 심화컨설팅 이용계획 (체크리스트)</div>
<table><thead><tr><th>클라우드 컴퓨팅 도입 컨설팅 요청 분야</th></tr></thead>
<tbody>{msp_rows}<tr><td>☐ 기타 ___________</td></tr></tbody></table>

<div class="sh hi">마. MSP 심화컨설팅 이용계획 (상세) <span style="background:#fbbf24;color:#000;border-radius:99px;padding:1px 7px;font-size:10px;font-weight:800">선정 중요</span></div>
<div class="cb">{(p2.get('ma_content') or '').replace('<','&lt;')}</div>

<div class="ph">3. 클라우드서비스 도입의 기대효과</div>
<div class="cb">{(p3.get('p3_content') or '').replace('<','&lt;')}</div>
<table><thead><tr><th>성과지표 항목</th><th>성과지표 목표치</th></tr></thead>
<tbody>{kpi_rows}</tbody></table>

<div class="ph">4. 향후계획</div>
<div class="sh">사업 종료 후 사업계획</div>
<div class="cb">{(p3.get('p4_content') or '').replace('<','&lt;')}</div>

<script>window.onload = function(){{ window.print(); }}</script>
</body></html>"""
    return html

# ── 메인 UI ────────────────────────────────────────────────
st.markdown("""
<div class="main-header">
    <div style="font-size:11px;opacity:0.7;margin-bottom:4px">CommerceOS × 클라우드바우처</div>
    <div style="font-size:22px;font-weight:800">이용계획서 자동 작성기</div>
    <div style="font-size:12px;opacity:0.8;margin-top:4px">수요기업 사전진단 PDF → 이용계획서 초안 자동 생성</div>
</div>
""", unsafe_allow_html=True)

# API 키 입력
with st.sidebar:
    st.markdown("### ⚙️ 설정")
    api_key = st.text_input("Anthropic API Key", type="password", placeholder="sk-ant-...")
    st.markdown("---")
    st.markdown("**✅ 자동 작성 항목**")
    st.markdown("""
- 파트1: 기업현황 · IT인프라 · 체크리스트
- 파트2: 이용목적 · 세부이용계획 · AS-IS/TO-BE · MSP심화컨설팅
- 파트3: 기대효과 · 성과지표
- 파트4: 향후계획
    """)
    st.markdown("---")
    st.markdown("**📥 결과 저장**")
    st.markdown("작성 완료 후 PDF 다운로드 버튼이 생성됩니다.")

# 파일 업로드
uploaded_file = st.file_uploader(
    "📤 Fillout 사전진단 결과 PDF 업로드",
    type=["pdf"],
    help="수요기업이 제출한 Fillout 또는 구글폼 응답 PDF를 업로드하세요"
)

if uploaded_file:
    st.success(f"✅ {uploaded_file.name} 업로드 완료")

col1, col2, col3 = st.columns([1, 2, 1])
with col2:
    start_btn = st.button(
        "🚀 이용계획서 자동 작성 시작",
        disabled=not (uploaded_file and api_key),
        use_container_width=True,
        type="primary"
    )
    if not api_key:
        st.caption("⚠️ 사이드바에서 API Key를 먼저 입력하세요")
    elif not uploaded_file:
        st.caption("⚠️ PDF 파일을 업로드하세요")

# ── 작성 실행 ──────────────────────────────────────────────
if start_btn and uploaded_file and api_key:
    client = anthropic.Anthropic(api_key=api_key)
    pdf_bytes = uploaded_file.read()

    parts = {}
    progress_bar = st.progress(0, text="분석 시작...")

    for i, prompt in enumerate(PROMPTS):
        progress_bar.progress((i) / len(PROMPTS), text=f"⏳ {prompt['label']}")
        try:
            result = call_api(client, pdf_bytes, prompt["msg"])
            parts[prompt["key"]] = result
            st.session_state[prompt["key"]] = result
        except Exception as e:
            st.error(f"오류 발생 ({prompt['label']}): {str(e)}")
            st.stop()

    progress_bar.progress(1.0, text="✅ 작성 완료!")
    st.session_state["parts"] = parts
    st.session_state["done"] = True

# ── 결과 출력 ──────────────────────────────────────────────
if st.session_state.get("done") and st.session_state.get("parts"):
    parts = st.session_state["parts"]
    p0 = parts.get("p0", {})
    p1 = parts.get("p1", {})
    p2 = parts.get("p2", {})
    p3 = parts.get("p3", {})
    cl = p0.get("da_checklist", {})

    # 기업 뱃지
    if p0.get("companyName"):
        st.markdown(f"""
        <div class="company-badge">
            <div style="font-weight:800;color:#065f46;font-size:16px">🏢 {p0.get('companyName','')}</div>
            <div style="font-size:13px;color:#047857;margin-top:3px">{p0.get('companySummary','')}</div>
            <div style="font-size:11px;color:#047857;margin-top:2px">{p0.get('contact','')}</div>
        </div>
        """, unsafe_allow_html=True)

    # ── 파트 1 ──
    st.markdown('<div class="part-header">1. 기업 현황</div>', unsafe_allow_html=True)

    st.markdown('<div class="sec-header">가. 기업 비즈니스 현황</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="content-box">{(p0.get("ga_content") or "").replace(chr(60), "&lt;")}</div>', unsafe_allow_html=True)

    st.markdown('<div class="sec-header">나. IT 인프라 현황</div>', unsafe_allow_html=True)
    if p0.get("na_services"):
        import pandas as pd
        df = pd.DataFrame(p0["na_services"])
        df.columns = ["공급기업명", "제품/서비스명", "이용료(월간)", "이용(계약) 기간"]
        st.dataframe(df, use_container_width=True, hide_index=True)

    st.markdown('<div class="sec-header">다. IT 인프라 체크리스트</div>', unsafe_allow_html=True)
    
    def c(field, kw): return inc(cl.get(field, ""), kw)
    def row(label, content_html):
        return f"<tr><td style='width:155px;background:#f8fafc;font-weight:600;padding:9px 12px;border:1px solid #e2e8f0;vertical-align:top'>{label}</td><td style='padding:9px 14px;border:1px solid #e2e8f0;line-height:2.1'>{content_html}</td></tr>"

    checklist_html = f"""<table style='width:100%;border-collapse:collapse'><tbody>
    {row("클라우드 컴퓨팅<br>구성 유형(현황)", f"{chk_html(c('cloudType','미도입') or c('cloudType','온프레미스'),'미도입/온프레미스')} &nbsp; {chk_html(c('cloudType','민간'),'민간 클라우드')} &nbsp; {chk_html(c('cloudType','자체'),'자체 클라우드')}")}
    {row("클라우드 컴퓨팅<br>도입 목적", f"{chk_html(c('purpose','신규'),'신규 시스템 도입')} &nbsp; {chk_html(c('purpose','기존') or c('purpose','전환'),'기존 시스템의 클라우드 전환')}<br>{chk_html(c('purpose','서비스확장'),'서비스 확장')} &nbsp; {chk_html(c('purpose','기타'),'기타')}")}
    {row("클라우드 컴퓨팅<br>도입 준비도", f"{chk_html(c('readiness','조사') or c('readiness','실무검토'),'클라우드 도입을 위한 조사 또는 실무 검토 단계')}<br>{chk_html(c('readiness','추진계획') or c('readiness','계획수립'),'정보화 담당 부서내 클라우드 도입 추진 계획 수립 단계')}<br>{chk_html(c('readiness','모델설계') or c('readiness','전사준비'),'클라우드 도입/전환 모델 설계 또는 전사적 도입 준비 단계')}<br>{chk_html(c('readiness','진행'),'클라우드 도입/전환 진행 단계')}")}
    {row("클라우드 컴퓨팅<br>도입 방식", f"{chk_html(c('method','Public'),'Public Cloud')}<br>{chk_html(c('method','Private'),'Private Cloud')}<br>{chk_html(c('method','Hybrid'),'Hybrid Cloud')}<br>{chk_html(c('method','컨설팅'),'컨설팅 결과에 따라 도입 방식 결정 예정')}")}
    {row("클라우드 컴퓨팅<br>도입 계획", f"{chk_html(c('plan','기도입'),'기도입')} &nbsp; {chk_html(c('plan','상반기'),'2026년 상반기')}<br>{chk_html(c('plan','하반기'),'2026년 하반기')} &nbsp; {chk_html(c('plan','미정'),'도입 일정 미정')}")}
    {row("클라우드 컴퓨팅<br>도입 예산 책정", f"{chk_html(c('budget','책정완료') or c('budget','책정되어있음'), f'예산이 책정되어 있음 (예산 : {cl.get(chr(98)+chr(117)+chr(100)+chr(103)+chr(101)+chr(116)+chr(65)+chr(109)+chr(111)+chr(117)+chr(110)+chr(116)) or chr(95)*3}억원)')} &nbsp; {chk_html(c('budget','책정중'),'예산 책정 중임')}<br>{chk_html(c('budget','컨설팅후'),'컨설팅 결과에 따라 예산 책정 예정')} &nbsp; {chk_html(c('budget','예산없음') or c('budget','있지않음'),'예산이 책정되어 있지 않음')}")}
    {row("IT 전담인력 유무", f"{chk_html(c('itStaff','전담인력있음'),'전담인력 있음')} &nbsp; {chk_html(c('itStaff','외주'),'외주 유지보수')} &nbsp; {chk_html(c('itStaff','부재'),'전담 부재')}")}
    {row("데이터 관리체계", f"{chk_html(c('dataManagement','개인PC') or c('dataManagement','USB'),'개인 PC, USB 개별 저장')} &nbsp; {chk_html(c('dataManagement','사내서버') or c('dataManagement','NAS'),'사내 서버 또는 NAS')}<br>{chk_html(c('dataManagement','클라우드') or c('dataManagement','구글') or c('dataManagement','네이버'),'클라우드(네이버, 구글드라이브 등)')} &nbsp; {chk_html(c('dataManagement','ERP') or c('dataManagement','MES'),'전사 통합관리 시스템(ERP, MES 등)')}")}
    {row("운영시스템<br>(보유 IT자산) 규모", cl.get('systemScale') or '<span style="color:#94a3b8;font-style:italic">응용시스템 #개, 서버 #대, 스토리지 #대 — 수요기업 직접 확인 필요</span>')}
    </tbody></table>"""
    st.markdown(checklist_html, unsafe_allow_html=True)

    # ── 파트 2 ──
    st.markdown('<div class="part-header">2. 클라우드서비스 지원 필요성</div>', unsafe_allow_html=True)

    st.markdown('<div class="sec-header hi">가. 이용목적 <span class="badge">배점 높음</span></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="content-box">{(p1.get("ga_content") or "").replace(chr(60),"&lt;")}</div>', unsafe_allow_html=True)

    st.markdown('<div class="sec-header">나-1. 이용계획 총괄표</div>', unsafe_allow_html=True)
    st.markdown("""
    <table>
      <tr><td rowspan="2" style="text-align:center;font-weight:600;background:#f8fafc;width:140px">서비스 분야<br><small style="font-weight:400;color:#64748b">(MES, ERP, IaaS 등)</small></td>
      <td colspan="3" style="text-align:center;font-weight:600;background:#f8fafc">지원금 이용 계획 (26년 공급기업 Pool에서 기재)</td></tr>
      <tr><th>희망 서비스</th><th>금액(월/1회)</th><th>사용기간(시작일/종료일)</th></tr>
      <tr><td style="text-align:center">SaaS</td><td style="text-align:center">CommerceOS</td><td style="text-align:center">5,880만원</td><td style="text-align:center">2026-06-01 ~ 2026-12-31</td></tr>
      <tr style="background:#f8fafc"><td colspan="2" style="text-align:center;font-weight:600">정상금액 합계(원)</td><td colspan="2" style="text-align:center">5,880만원</td></tr>
      <tr style="background:#fefce8"><td colspan="2" style="text-align:center"><strong style="color:#1d4ed8">서비스 지원금 합계(원)</strong><br><small style="color:#ef4444">* 최대금액(4,410만원)을 초과할 수 없음</small></td>
      <td colspan="2" style="text-align:center"><strong style="font-size:15px">4,410만원</strong> <span style="background:#1d4ed8;color:#fff;border-radius:4px;padding:1px 8px;font-size:12px;font-weight:700">75%</span></td></tr>
    </table>
    <div style="font-size:11px;color:#64748b;margin-top:6px">※ 본 사업은 서비스 공급기업 규모(중소/중견 75%, 대기업 70%)에 따라 지원금 비율이 차등 지원 되나, 이용계획서는 참여 기업 편의를 위해 75%로 일괄 계산된 수치를 표기합니다.</div>
    """, unsafe_allow_html=True)

    st.markdown('<div class="sec-header hi">나-2. 클라우드서비스 세부 이용계획 <span class="badge">배점 높음</span></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="content-box">{(p1.get("na_detail") or "").replace(chr(60),"&lt;")}</div>', unsafe_allow_html=True)

    st.markdown('<div class="sec-header hi">다. 클라우드 도입 및 개선 방향 (AS-IS → TO-BE) <span class="badge">배점 높음</span></div>', unsafe_allow_html=True)
    col_as, col_to = st.columns(2)
    with col_as:
        st.markdown("<div style='font-weight:700;font-size:12px;color:#dc2626;margin-bottom:6px'>AS-IS 현황 문제점</div>", unsafe_allow_html=True)
        for item in (p2.get("asIs") or []):
            st.markdown(f'<div class="as-is-box">{item}</div>', unsafe_allow_html=True)
    with col_to:
        st.markdown("<div style='font-weight:700;font-size:12px;color:#16a34a;margin-bottom:6px'>TO-BE CommerceOS 도입 후</div>", unsafe_allow_html=True)
        for item in (p2.get("toBe") or []):
            st.markdown(f'<div class="to-be-box">{item}</div>', unsafe_allow_html=True)

    st.markdown('<div class="sec-header">라. MSP 심화컨설팅 이용계획 (체크리스트)</div>', unsafe_allow_html=True)
    msp_html = "<table><thead><tr><th>클라우드 컴퓨팅 도입 컨설팅 요청 분야</th></tr></thead><tbody>"
    for key, label, sub in MSP_ITEMS:
        checked = any(inc(r, key) for r in (p2.get("ra_checked") or []))
        icon = "☑" if checked else "☐"
        color = "#1d4ed8" if checked else "#6b7280"
        sub_part = f"<div style='font-size:11px;color:#94a3b8;margin-top:3px;white-space:pre-line'>{sub}</div>" if sub else ""
        msp_html += f"<tr><td style='padding:9px 14px;border:1px solid #e2e8f0'><span style='color:{color};font-weight:700'>{icon}</span> {label}{sub_part}</td></tr>"
    msp_html += "<tr><td style='padding:9px 14px;border:1px solid #e2e8f0'>☐ 기타 ___________</td></tr></tbody></table>"
    st.markdown(msp_html, unsafe_allow_html=True)

    st.markdown('<div class="sec-header hi">마. MSP 심화컨설팅 이용계획 (상세) <span class="badge">선정 중요</span></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="content-box">{(p2.get("ma_content") or "").replace(chr(60),"&lt;")}</div>', unsafe_allow_html=True)

    # ── 파트 3 ──
    st.markdown('<div class="part-header">3. 클라우드서비스 도입의 기대효과</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="content-box">{(p3.get("p3_content") or "").replace(chr(60),"&lt;")}</div>', unsafe_allow_html=True)
    if p3.get("p3_kpis"):
        import pandas as pd
        kpi_df = pd.DataFrame(p3["p3_kpis"])
        kpi_df.columns = ["성과지표 항목", "성과지표 목표치"]
        st.dataframe(kpi_df, use_container_width=True, hide_index=True)

    # ── 파트 4 ──
    st.markdown('<div class="part-header">4. 향후계획</div>', unsafe_allow_html=True)
    st.markdown('<div class="sec-header">사업 종료 후 사업계획</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="content-box">{(p3.get("p4_content") or "").replace(chr(60),"&lt;")}</div>', unsafe_allow_html=True)

    # ── PDF 다운로드 ──
    st.markdown("---")
    html_output = build_html_output(parts)
    company_name = p0.get("companyName", "기업")
    
    st.markdown('<div class="success-box"><div style="font-size:20px;margin-bottom:6px">🎉</div><div style="font-weight:800;font-size:16px;margin-bottom:4px">이용계획서 초안 작성 완료!</div><div style="font-size:12px;opacity:0.85">아래 버튼으로 HTML 파일을 다운로드하세요. 브라우저에서 열고 Ctrl+P → PDF 저장</div></div>', unsafe_allow_html=True)
    
    st.download_button(
        label="📥 이용계획서 다운로드 (HTML → PDF 변환용)",
        data=html_output.encode("utf-8"),
        file_name=f"{company_name}_클라우드바우처_이용계획서.html",
        mime="text/html",
        use_container_width=True,
    )
