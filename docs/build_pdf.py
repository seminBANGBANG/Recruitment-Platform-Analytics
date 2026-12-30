from pathlib import Path
import argparse, math, os, tempfile
import pymupdf as fitz
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.ttLib import TTFont
from fontTools import subset

INK="#17352D"; DARK="#103B30"; BLUE="#176149"; MID="#627A52"; MUTED="#52675E"
PAPER="#FAF8EF"; WHITE="#FFFEF8"; PALE="#E7EFE3"; RULE="#CBD6C8"; LIGHT="#DFE8D7"
AQUA="#D6E9A6"; ORANGE="#A75929"; GOLD="#F5C17C"; LGRAY="#F0F3E8"
FACES={}; FONTS={}
S=.75

def c(h):
    h=h.lstrip("#"); return tuple(int(h[i:i+2],16)/255 for i in (0,2,4))

def font_path(weight):
    directory=Path(os.environ.get("PORTFOLIO_FONT_DIR","/usr/share/fonts/opentype/noto"))
    for name in (f"NotoSansCJK-{weight}.ttc",f"NotoSansCJKkr-{weight}.otf"):
        p=directory/name
        if p.exists(): return p
    windows = Path(os.environ.get("WINDIR", "/nonexistent")) / "Fonts" / "NotoSansKR-VF.ttf"
    if windows.exists():
        return windows
    raise FileNotFoundError(f"Set PORTFOLIO_FONT_DIR to Noto Sans CJK KR fonts: {directory}")

def prepare_fonts(tmp):
    source=Path(__file__).read_text(encoding="utf-8") + "".join(chr(i) for i in range(32,127))+"≤≥−×Δ·•→←"
    for k,w in [("R","Regular"),("B","Bold")]:
        p=font_path(w); f=TTFont(str(p),fontNumber=1 if p.suffix==".ttc" else -1)
        if "fvar" in f:
            instantiateVariableFont(f, {"wght": 700 if k == "B" else 400}, inplace=True)
        sub=subset.Subsetter(options=subset.Options(retain_gids=True))
        sub.populate(text=source); sub.subset(f)
        dest=Path(tmp)/(w + (".ttf" if p.suffix == ".ttf" else ".otf")); f.save(dest)
        FACES[k]=str(dest); FONTS[k]=fitz.Font(fontfile=str(dest))

class P:
    def __init__(self,doc,w,h,bg=PAPER):
        self.w=w; self.h=h; self.p=doc.new_page(width=w*S,height=h*S)
        for k in FACES: self.p.insert_font(fontname="NS"+k,fontfile=FACES[k])
        self.rect(0,0,w,h,bg)
    def r(self,x,y,w,h): return fitz.Rect(x*S,y*S,(x+w)*S,(y+h)*S)
    def pt(self,x,y): return fitz.Point(x*S,y*S)
    def rect(self,x,y,w,h,fill=None,stroke=None,sw=1):
        self.p.draw_rect(self.r(x,y,w,h), color=c(stroke) if stroke else None,fill=c(fill) if fill else None,width=sw*S)
    def line(self,x1,y1,x2,y2,color=RULE,sw=1,dash=None):
        self.p.draw_line(self.pt(x1,y1),self.pt(x2,y2),color=c(color),width=sw*S,dashes=dash)
    def dot(self,x,y,r=4,fill=BLUE):
        self.p.draw_circle(self.pt(x,y),r*S,color=None,fill=c(fill))
    def arrow(self,x1,y,x2,color=BLUE,sw=2):
        self.line(x1,y,x2,y,color,sw)
        self.line(x2-8,y-5,x2,y,color,sw); self.line(x2-8,y+5,x2,y,color,sw)
    def measure(self,t,size,bold=False): return FONTS["B" if bold else "R"].text_length(t,fontsize=size)
    def wrap(self,t,size,width,bold):
        lines=[]
        for para in t.split("\n"):
            if not width or self.measure(para,size,bold)<=width:
                lines.append(para); continue
            words=para.split(" "); cur=""
            for word in words:
                cand=(cur+" "+word).strip()
                if self.measure(cand,size,bold)>width and cur:
                    lines.append(cur);cur=word
                else: cur=cand
                while self.measure(cur,size,bold)>width:
                    i=1
                    while i<len(cur) and self.measure(cur[:i+1],size,bold)<=width:i+=1
                    lines.append(cur[:i]);cur=cur[i:]
            lines.append(cur)
        return lines
    def text(self,x,y,t,size=22,color=INK,bold=False,width=None,lead=None,align="left"):
        lead=lead or size*1.48
        lines=self.wrap(t,size,width,bold)
        for i,line in enumerate(lines):
            tw=self.measure(line,size,bold)
            xx=x if align=="left" else x+(width-tw)/2 if align=="center" else x+width-tw
            yy=y+i*lead+size*1.03
            if xx<-0.1 or xx+tw>self.w+0.1 or yy+size*.30>self.h+.1:
                raise ValueError(f"Bounds: {line!r} ({xx},{yy}) {tw}, page {self.w}x{self.h}")
            self.p.insert_text(self.pt(xx,yy),line,fontname="NS"+("B" if bold else "R"),fontsize=size*S,color=c(color))
        return y+len(lines)*lead
    def head(self,title,subtitle=None):
        self.text(64,46,title,39,bold=True,width=1152,lead=49)
        if subtitle: self.text(66,108,subtitle,22,MUTED,width=1150,lead=30)
    def foot(self,n,total,dark=False,note=None):
        col=LIGHT if dark else MUTED
        if note:self.text(65,638,note,14,col,width=1070,lead=21)
        self.line(64,675,1216,675,"#658476" if dark else RULE)
        self.text(64,686,"방세민  /  채용 플랫폼 첫 지원 확보",13,col)
        self.text(1130,686,f"{n:02d} / {total:02d}",13,col,width=86,align="right")
    def rh(self,title,n,sub=None):
        self.text(55,40,"BANG SEMIN  /  DATA ANALYTICS PORTFOLIO",13,BLUE,True)
        self.text(55,76,title,36,bold=True,width=684,lead=46)
        if sub:self.text(57,131,sub,15,MUTED,width=680,lead=22)
        self.line(55,166,739,166,RULE)
        self.rf(n)
    def rf(self,n):
        self.line(55,1053,739,1053,RULE)
        self.text(55,1065,"채용 플랫폼의 첫 지원 확보 문제 진단",12,MUTED,width=600)
        self.text(683,1065,f"{n:02d} / 05",12,MUTED,width=56,align="right")
    def section(self,x,y,title,width=684):
        self.text(x,y,title,19,BLUE,True,width=width)
    def para(self,x,y,t,width=684,size=17,color=INK):
        return self.text(x,y,t,size,color,width=width,lead=size*1.60)
    def bar(self,x,y,w,h,color=BLUE): self.rect(x,y,w,h,color)


def slide(doc, n, title, lead):
    p = P(doc,1280,720)
    p.head(title,lead)
    p.foot(n,8)
    return p

def pair(p, left, right):
    for x,(title,body) in zip([66,654],[left,right]):
        p.line(x,225,x+548,225,BLUE,3)
        p.text(x,254,title,28,BLUE,True,width=540)
        p.para(x,334,body,535,23)

def presentation(out):
    d=fitz.open()
    p=P(d,1280,720,DARK)
    p.rect(920,0,360,720,"#1E5543")
    p.text(70,65,"PRODUCT ANALYTICS  /  CASE STUDY",20,AQUA,True)
    p.text(70,180,"채용 플랫폼의\n첫 지원 확보 문제",62,WHITE,True,lead=83)
    p.text(70,405,"공고별 관찰 기간을 맞추고 개선 우선순위를 정했습니다.",25,LIGHT)
    p.text(70,574,"방세민  /  데이터 분석 부트캠프 팀 프로젝트",21,WHITE)
    for i,label in enumerate(["등록", "첫 지원", "복수 지원"]):
        y = 194 + i*145
        p.dot(978,y,8,AQUA)
        p.text(1010,y-21,label,27,WHITE,True)
        if i < 2:
            p.line(978,y+9,978,y+135,LIGHT,2)
    p=slide(d,2,"첫 지원이 없는 공고를 어디서부터 줄일까?","개인 담당과 팀 공동 작업")
    pair(p,("개인 담당","등록 후 30일 코호트와 고유 지원자 기준을 설계했습니다. 직군별 미확보 규모와 비율, 경력조건 차이를 비교하고 외부 직종 통계를 검토했습니다."),("팀 공동 작업","공통 전처리와 품질 점검, 발표 구성에 참여했습니다. 팀원들의 조회·북마크 분석과 공고 유형 분류를 함께 검토해 개선 가설을 논의했습니다."))
    p=slide(d,3,"조회 대신 공고별 첫 지원을 측정했습니다","조회 주소를 공고 ID에 안정적으로 연결할 수 없었습니다.")
    for i,(label,body) in enumerate([("조회 기반 전환율","조회한 공고를 식별할 수 없어 조회와 지원을 연결하기 어렵습니다."),("공고별 첫 지원 확보율","등록 공고를 기준으로 지원 기록을 연결하면 지원이 없는 공고까지 비교할 수 있습니다.")]):
        y=212+i*135
        p.text(66,y,label,26,MUTED if i==0 else BLUE,True)
        p.para(430,y,body,750,23)
        p.line(66,y+100,1214,y+100,RULE)
    p.text(66,535,"첫 지원을 얻은 공고 수   /   30일 관찰 가능한 전체 공고 수",29,BLUE,True)
    p=slide(d,4,"등록 시각부터 30일을 비교합니다","관찰창 개념도  /  등록 시각 포함, 종료 시각 제외")
    p.line(95,334,1180,334,RULE,4)
    p.rect(310,311,620,46,PALE)
    p.line(310,334,930,334,BLUE,7)
    for x,lab in [(130,"등록 전 제외"),(310,"등록 시각 포함"),(930,"정확히 30일 뒤 제외")]:
        p.dot(x,334,10,BLUE if x==310 else MID)
        p.text(x-45,365,lab,20,bold=True)
    p.text(445,245,"같은 공고에 반복 지원해도 한 명",23,BLUE,True)
    p.para(66,496,"관찰 기간이 부족한 공고는 제외하고, 지원 기록이 없는 공고는 분모에 남겼습니다. 실제 노출 기간이나 조기 마감 여부는 확인할 수 없었습니다.",1120,22)
    for i,label in enumerate(["0명  /  미확보", "1명  /  첫 지원", "2명 이상  /  복수 확보"]):
        p.text(66+i*390,588,label,21,BLUE,True)
    p=slide(d,5,"건수와 비율이 가리키는 직군은 다릅니다","독립 합성 예제  /  가상 직군별 첫 지원 미확보")
    for i,(name,count,rate) in enumerate([("A",4,50),("B",3,75),("C",1,16.7)]):
        y=247+i*85
        p.text(80,y,name,24,bold=True)
        p.bar(170,y+6,count*80,22,BLUE)
        p.text(520,y,str(count)+"건",20)
        p.bar(686,y+6,rate*5,22,MID)
        p.text(1090,y,f"{rate:g}%",20)
    p.text(170,185,"미확보 공고 수",21,BLUE,True)
    p.text(686,185,"직군 내 미확보 비율",21,MID,True)
    p.para(66,537,"가상 직군 A는 8건 중 4건, B는 4건 중 3건이 미확보입니다. 규모 기준은 A, 비율 기준은 B가 우선입니다.",1120,21)
    p=slide(d,6,"경력 전용 공고에서 첫 지원 확보율이 낮았습니다","실제 프로젝트  /  소프트웨어 개발 직군 내 비교")
    for i,(label,detail) in enumerate([("경력 전용","두 해 모두 확보율이 낮음"),("신입·경력","비교 기준")]):
        x=66+i*585
        p.bar(x,218,538,5,BLUE if i==0 else MID)
        p.text(x,252,label,29,BLUE,True)
        p.text(x,310,detail,24)
    p.para(66,414,"한 기업의 공고를 함께 뽑아 다시 비교해도 차이의 방향은 같았습니다. 공고 구성과 노출 차이가 남아 경력 요건 자체의 효과는 판단할 수 없습니다.",1120,23)
    p.para(66,550,"공공 직종 통계는 모집단이 달라 시장 배경으로만 참고했습니다.",1120,20,MUTED)
    p=slide(d,7,"공고 작성 가이드의 효과를 어떻게 볼까?","팀의 후속 실험 제안  /  실제 개입은 수행하지 않음")
    p.text(68,309,"기업 단위\n무작위 배정",26,BLUE,True)
    p.line(272,350,331,350,BLUE,2)
    p.line(331,245,331,455,BLUE,2)
    for y,label in [(245,"기존 작성 화면"),(455,"작성 가이드 제공")]:
        p.arrow(331,y,408)
        p.text(435,y-19,label,26,BLUE,True)
        p.arrow(676,y,769)
        p.text(795,y-19,"30일 첫 지원 확보율",25,INK,True)
    p.para(66,555,"같은 기업의 공고는 같은 집단에 둡니다. 지원 품질과 작성 중 이탈도 확인합니다.",1120,21)
    p=P(d,1280,720,DARK)
    p.text(68,65,"DECISION  /  NEXT STEP",21,AQUA,True)
    p.text(68,175,"첫 실험 대상은 소프트웨어 개발\n경력 전용 공고입니다.",48,WHITE,True,lead=72)
    p.para(68,410,"미확보 공고가 가장 많은 직군에서 경력 전용 공고의 확보율이 두 해 모두 낮았습니다. 작성 가이드로 이 차이를 줄일 수 있는지 기업 단위 실험으로 확인합니다.",1100,24,LIGHT)
    p.foot(8,8,True)
    finish(d,out,"발표자료")

def finish(d,out,kind):
    d.set_metadata({"title":"채용 플랫폼의 첫 지원 확보 문제 진단 - "+kind,"author":"방세민"})
    d.save(out,garbage=4,deflate=True)
    d.close()

def report(out):
    d=fitz.open()
    for n,(title,sub,blocks) in enumerate(notes,1):
        p=P(d,794,1123)
        p.rh(title,n,sub)
        y=207
        for h,body in blocks:
            p.section(55,y,h)
            y=p.para(55,y+38,body,684,17)+36
            p.line(55,y-20,739,y-20,RULE)
        if n==4:
            p.rect(55,y,684,135,DARK)
            p.text(78,y+20,"합성 공고의 성과 상태",18,AQUA,True)
            p.text(78,y+64,"0명  8건     /     1명  6건     /     2명 이상  4건",22,WHITE,True)
            y+=135
        assert y<1040,(n,y)
    finish(d,out,"분석보고서")

notes=[
("첫 지원 확보 문제 진단","방세민  /  채용 플랫폼 데이터 분석 팀 프로젝트",[
("분석 질문","공고를 등록한 뒤 첫 지원 기록을 확보하지 못한 경우가 얼마나 되는지, 어떤 직군에서 개선을 먼저 시험할지 검토했습니다. 공고별 등록 시점이 달라 누적 지원 건수를 그대로 비교하면 관찰 시간이 긴 공고에 유리합니다."),
("개인 기여","공고별 30일 코호트와 고유 지원자 지표를 설계했습니다. 직군별 미확보 규모와 비율을 비교하고 경력조건별 차이를 살폈습니다. 공공 직종 분류와 내부 직군을 연결할 수 있는 범위도 검토했습니다."),
("공동 작업","공통 전처리와 데이터 품질 점검, 발표 구성에 참여했습니다. 조회·북마크·공고 조건 검정과 공고 세그먼트 분석은 팀원의 결과로 구분했습니다."),
("데이터 보호","부트캠프에서 제공한 실제 기업의 마스킹된 데이터를 활용했습니다. 기업 식별 정보와 내부 지표는 공개하지 않습니다. 공개 코드와 수치 예제는 별도로 설계한 합성 데이터입니다.")]),
("관측 단위와 지표 정의","공고 등록 시각을 기준으로 비교 가능한 관찰창 설정",[
("로그의 한계","상세 조회 주소와 개별 공고 ID를 안정적으로 연결하기 어려웠습니다. 조회를 분모로 전환율을 계산하는 대신 등록 공고를 분모로 첫 지원 확보 여부를 정의했습니다."),
("관찰창","등록 시각부터 30일 뒤 시각 직전까지를 봅니다. 같은 시각의 지원은 포함하고 정확히 30일 뒤의 지원은 제외합니다. 시각은 동일한 시간대로 맞추고 공고 키가 유일한지 확인합니다."),
("분모 구성","마지막 지원 기록 시각을 관측 종료의 대리 기준으로 사용했습니다. 관찰 기간이 부족한 공고를 제외한 뒤 지원 기록을 왼쪽 조인해 무지원 공고를 보존했습니다. 실제 수집 종료와 노출 기간은 확인되지 않았습니다."),
("성과 상태","공고별 고유 지원자를 세어 0명, 1명, 2명 이상으로 구분했습니다. 첫 지원 확보율은 한 명 이상 지원한 공고를 전체 적격 공고로 나눈 값입니다. 복수 확보율은 전체 공고 기준과 첫 지원 확보 공고 기준을 구분합니다.")]),
("개선 우선순위의 근거","규모와 비율을 함께 비교한 이유",[
("직군 비교","미확보 공고가 가장 많은 직군과 미확보 비율이 가장 높은 직군이 달랐습니다. 영향을 받는 공고의 규모를 기준으로 첫 검토 대상을 정하고 비율이 높은 소규모 직군은 별도 진단 대상으로 남겼습니다."),
("경력조건 비교","소프트웨어 개발 직군에서 두 해의 같은 달 범위를 비교했습니다. 경력 전용 공고의 첫 지원 확보율이 두 해 모두 낮았습니다. 기업 단위로 공고를 묶어 재표집한 격차의 95% 구간도 두 해 모두 0보다 낮았습니다. 직무 구성과 노출 차이는 남습니다."),
("원본 재검산", "원본은 세 지표에 같은 제외 조건을 적용했습니다. 두 연도 모두 전체 기업과 두 조건을 함께 게시한 기업에서 제외된 반복이 없어 지표별 조건으로 재검산한 구간과 기존 결론이 일치했습니다."),
("시장 맥락","공공 직업분류 KECO와 내부 직군의 대응 범위를 점검했습니다. 비교 가능한 직종에서 연간 신규 구인인원 합계를 신규 구직신청 건수 합계로 나눴습니다. 월별 비율을 단순 평균하지 않았습니다."),
("해석 범위","공공 통계와 플랫폼 데이터는 모집단이 다릅니다. 구인배수는 노동시장 상황을 설명하는 참고 자료로만 사용했고 내부 지표의 원인으로 해석하지 않았습니다.")]),
("합성 예제로 검증한 계산","아래 숫자는 실제 플랫폼과 무관한 가상 사례입니다.",[
("입력 검증","가상 공고 19건 가운데 관찰 기간이 부족한 1건을 제외했습니다. 등록 전과 종료 경계의 지원 2건, 연결되지 않은 지원 1건을 구분했습니다. 유효 기록 16건에서 공고와 지원자 조합은 15개입니다."),
("공고별 집계","적격 공고 18건 중 10건이 첫 지원을 확보했습니다. 같은 사람이 여러 공고에 지원할 수 있으므로 공고별 고유 지원자 수의 합은 플랫폼 전체 고유 인원과 다릅니다."),
("순위 비교","A는 8건 중 4건이 미확보이고 B는 4건 중 3건이 미확보입니다. 규모 기준은 A, 비율 기준은 B가 우선입니다. 소규모 직군은 분모를 함께 제시합니다."),
("재표집 예제","가상 직군 A의 기업을 2,000회 복원추출했습니다. 첫 지원율과 전체 복수 확보율은 두 조건에 공고가 있으면 유효합니다. 각각 1,985회가 유효했고 15회가 제외됐습니다. 첫 지원 후 복수 확보율은 두 조건 모두 첫 지원이 필요해 1,389회가 유효했고 611회가 제외됐습니다."),
("합성 예제의 첫 지원율 차이","경력 전용에서 신입·경력의 첫 지원율을 뺀 차이의 95% 구간은 -100~0%p입니다. 가상 기업이 적고 0을 포함하므로 실제 효과를 추론할 수 없습니다.")]),
("검증 한계와 후속 실험","관측된 차이를 실제 제품 개선으로 연결하는 조건",[
("기록의 한계","지원 기록이 없더라도 실제 노출이나 채용 여부를 알 수 없습니다. 수집 조건이 같은지 확인하기 전에는 연도 간 차이를 서비스 효과로 단정하지 않습니다."),
("팀 결과의 해석","전체 표본에서 조회 기록이 없는 집단의 평균 지원 건수가 높았지만 웰치 검정에서 유의하지 않았습니다. 최다 지원자 한 명을 제외하면 평균이 더 낮아졌고 차이가 유의했습니다. 이 민감도 분석만으로 조회 효과를 판단하기 어렵습니다. 모집기간 밖 지원이 포함된 비교는 탐색으로 남겼습니다."),
("실험 제안","경력 전용 공고의 작성 가이드를 기업 단위로 무작위 배정해 첫 지원 확보율을 비교합니다. 기업별 공고 수 차이와 동일 기업 내 상관을 반영하고 지원 품질과 조기 마감도 확인합니다."),
("추가 계측","공고 키를 노출·조회·지원 이벤트에 일관되게 기록하고 게시·마감 시점과 수집 종료를 명시합니다. 실제 개입 효과는 측정하지 않았습니다.")])]

def team_presentation(out):
    """Public edit of the final team presentation, in the original 18-slide order."""
    green = DARK
    leaf = "#438447"
    tint = PAPER
    slides = [
        ("첫 지원이 없는 공고에 주목했습니다", "팀의 핵심 판단", [
            ("공고 성과", "등록 후 첫 지원이 기록되지 않은 공고가 가장 큰 집단이었습니다."),
            ("우선 대상", "첫 지원이 없는 공고가 많이 모인 소프트웨어 개발 직군을 먼저 살폈습니다."),
            ("후속 과제", "공고 작성 가이드, 관심 행동 계측, 초기 공고 관리를 실험 과제로 제안했습니다.")]),
        ("기업과 구직자의 연결을 어디서 개선할까", "세 가지 관점에서 플랫폼을 살펴봤습니다.", [
            ("구직자 행동", "상세 조회나 북마크 경험에 따라 지원 행동이 달라지는지 비교했습니다."),
            ("공고 조건", "급여 표시 가능 여부와 원격근무 조건에 따라 지원 건수가 달라지는지 살폈습니다."),
            ("공고 성과", "기업이 등록한 공고 가운데 첫 지원을 확보한 공고의 비율을 비교했습니다.")]),
        ("공고마다 같은 기간을 관찰했습니다", "등록 시점에 따른 관찰 기간 차이를 줄였습니다.", [
            ("대상", "마지막 지원 기록 시각까지 등록 후 30일을 확보할 수 있는 공고를 선택했습니다."),
            ("집계", "등록 시각부터 30일 직전까지 공고별로 서로 다른 지원자를 셌습니다."),
            ("한계", "마지막 지원 시각은 수집 종료의 대리값입니다. 실제 노출과 조기 마감은 확인하기 어렵습니다.")]),
        ("첫 지원 확보율을 핵심 지표로 선택했습니다", "공고별 고유 지원자 수로 세 집단을 구분했습니다.", [
            ("지원자 없음", "첫 지원을 확보하지 못한 공고입니다. 이 집단을 줄이는 것이 첫 목표입니다."),
            ("한 명", "첫 지원을 확보했지만 선택할 수 있는 후보가 한 명인 공고입니다."),
            ("두 명 이상", "서로 다른 지원자를 여럿 확보한 공고입니다. 복수 확보율을 보조 지표로 둡니다.")]),
        ("조회 기록에 따른 차이는 극단값에 민감했습니다", "사용자별 지원 건수 비교", [
            ("전체 표본", "조회 기록이 없는 집단의 평균 지원 건수가 높았지만 웰치 검정에서 유의한 차이는 없었습니다."),
            ("극단값 제외", "지원 건수가 가장 많은 사용자 한 명을 제외하면 조회 기록이 없는 집단의 평균이 더 낮았고 차이가 유의했습니다."),
            ("판단", "한 명의 포함 여부에 따라 결론이 달라졌습니다. 기록 누락 가능성도 있어 조회의 효과를 단정하기 어렵습니다.")]),
        ("북마크 경험과 지원 직군의 연관성은 작았습니다", "사용자별 북마크 경험과 지원 직군 분포를 비교했습니다.", [
            ("분포 비교", "카이제곱 검정에서 두 집단의 직군별 지원 분포에 차이가 있었습니다."),
            ("효과 크기", "크래머 V로 확인한 연관성은 작았습니다. 한 사용자의 반복 지원도 고려해야 합니다."),
            ("해석 범위", "같은 공고의 북마크와 지원을 시간순으로 연결할 수 없어 개인별 전환율은 계산하지 않았습니다.")]),
        ("공고 조건별 평균 지원 건수를 비교했습니다", "조건이 다른 공고 집단에서 관측한 차이입니다.", [
            ("급여 표시", "급여를 표시할 수 있는 공고의 평균 지원 건수가 더 높았습니다. 실제 표시 여부는 별도 확인이 필요합니다."),
            ("원격근무", "원격근무가 가능한 공고에서 평균 지원 건수가 더 높았습니다."),
            ("판단", "두 비교 모두 웰치 검정에서 차이가 나타났습니다. 직무와 기업 구성에 따른 차이가 남습니다.")]),
        ("미확보 공고 수로 첫 검토 직군을 정했습니다", "건수는 개선 범위를, 비율은 직군 내 문제의 빈도를 보여줍니다.", [
            ("소프트웨어 개발", "첫 지원이 없는 공고가 가장 많아 우선 검토했습니다."),
            ("운영", "미확보 비율이 소프트웨어 개발보다 높아 후속 진단 대상으로 남겼습니다."),
            ("하드웨어 개발", "미확보 비율이 가장 높았지만 공고 수가 적어 분모를 함께 살폈습니다.")]),
        ("경력 전용 공고에서 첫 지원 확보율이 낮았습니다", "소프트웨어 개발 직군 안에서 같은 달 범위를 연도별로 비교했습니다.", [
            ("비교 대상", "경력 전용 공고와 신입도 지원 가능한 공고를 나누어 비교했습니다."),
            ("반복 확인", "두 해 모두 경력 전용 공고의 확보율이 낮았습니다. 기업 단위 재표집에서도 방향이 같았습니다."),
            ("해석", "공고 내용과 노출 조건이 다를 수 있습니다. 경력 요건의 효과는 별도 실험이 필요합니다.")]),
        ("공공 통계로 노동시장 상황을 살폈습니다", "직종 분류가 대응되는 소프트웨어 개발자와 디자이너를 비교했습니다.", [
            ("구인배수", "신규 구인인원의 연간 합계를 신규 구직신청 건수의 연간 합계로 나눴습니다."),
            ("시장 변화", "두 직종 모두 비교한 두 해 사이에 구인배수가 하락했습니다."),
            ("범위", "공공 통계와 플랫폼 공고는 모집단과 분모가 달라 시장 배경으로만 참고했습니다.")]),
        ("관심과 지원이 모두 낮은 공고가 가장 많았습니다", "북마크한 사람 수와 고유 지원자 수를 기준으로 공고를 네 유형으로 나눴습니다.", [
            ("관심 높음", "지원도 높으면 관심과 지원이 함께 나타난 공고입니다. 지원이 낮으면 지원 과정의 장애물을 살펴볼 후보입니다."),
            ("관심 낮음", "지원이 높은 공고는 직접 지원 경로를 살펴볼 후보입니다. 지원도 낮은 공고가 가장 많았습니다."),
            ("해석", "낮은 지원 집단에도 지원자가 있는 공고가 포함됩니다. 첫 지원 미확보와 구분합니다.")]),
        ("모집기간별 지원 패턴은 재집계가 필요합니다", "게시와 마감 시각에 맞춰 기록을 다시 확인해야 합니다.", [
            ("발견", "모집기간 밖의 지원 기록이 있었고, 기간 밖 기록만 있는 공고도 있었습니다."),
            ("판단", "모집기간별 지원 시점 비교는 탐색 결과로 남겼습니다."),
            ("다음 검증", "게시 및 마감 기준을 확인한 뒤 기간 안의 지원만 재집계합니다.")]),
        ("세 가지 개선 가설을 제안했습니다", "관측 결과에서 출발해 실험 대상을 정했습니다.", [
            ("공고 작성", "경력 전용 공고에서 지원 요건과 실제 업무를 구체화합니다."),
            ("관심 행동", "직군별로 같은 공고의 관심 행동과 지원 완료를 연결해 살핍니다."),
            ("초기 공고", "지원이 없는 공고를 일찍 발견해 정보 보강이나 노출 점검을 제안합니다.")]),
        ("공고 작성 가이드를 기업 단위로 실험합니다", "제안 1  /  소프트웨어 개발 경력 전용 공고", [
            ("가이드", "필수 조건과 우대 조건을 나누고 실제 업무와 경력이 필요한 이유를 명시합니다."),
            ("배정", "같은 기업의 공고가 서로 다른 실험군에 섞이지 않도록 기업 단위로 무작위 배정합니다."),
            ("평가", "30일 첫 지원 확보율을 비교하고 지원 품질과 공고 작성 중 이탈을 함께 점검합니다.")]),
        ("관심에서 지원까지의 경로를 계측합니다", "제안 2  /  직군별 지원 경로", [
            ("기록", "사용자와 공고를 함께 식별할 수 있는 키로 북마크, 지원 진입, 완료 시각을 기록합니다."),
            ("실험", "사용자 단위로 정보 배치나 지원 진입 화면을 다르게 보여줍니다."),
            ("평가", "지원 완료율을 비교하면서 지원 품질이 떨어지는지 확인합니다.")]),
        ("첫 지원이 없는 초기 공고를 관리합니다", "제안 3  /  초기 운영 개입", [
            ("대상", "실제 노출 기록을 기준으로 일정 기간 지원이 없는 공고를 찾습니다."),
            ("실험", "공고 단위로 무작위 배정해 정보 보강 안내나 노출 점검을 제공합니다."),
            ("평가", "첫 지원까지 걸린 시간을 비교하고 관찰 종료까지 지원이 없는 공고도 고려합니다.")]),
        ("첫 지원 확보율을 중심으로 다시 측정합니다", "팀의 최종 제안  /  실제 서비스 개입이나 효과 측정은 수행하지 않았습니다.", [
            ("먼저 확인할 것", "공고별 등록과 마감 시각, 실제 노출, 수집 종료를 일관되게 기록합니다."),
            ("첫 실험", "경력 전용 공고의 작성 가이드가 첫 지원 확보율을 높이는지 검증합니다."),
            ("함께 볼 지표", "복수 지원자 확보와 지원 품질을 함께 살펴 기업에 도움이 되는 변화인지 판단합니다.")])]
    d = fitz.open()
    p = P(d,1280,720,tint)
    p.text(72,66,"TEAM PROJECT   /   공개용 재구성",19,leaf,True)
    p.text(72,182,"채용 플랫폼은 기업과 구직자를\n잘 연결하고 있을까?",55,green,True,lead=82)
    p.text(74,425,"구직자 행동과 공고별 첫 지원 확보를 함께 살펴본 팀 분석",26,green)
    p.text(74,607,"최종 발표의 본문 흐름을 유지하고 내부 수치와 원본 화면은 제외했습니다.",18,MUTED)
    for n,(title,subtitle,rows) in enumerate(slides,2):
        p = P(d,1280,720)
        p.bar(0,0,1280,8,leaf)
        p.text(66,60,title,38,green,True)
        p.text(67,128,subtitle,22,MUTED)
        if n in (3, 5, 9, 14, 15, 16, 17):
            for i,(label,body) in enumerate(rows):
                x=68+i*397
                p.text(x,230,label,28,green,True,width=338)
                p.bar(x,295,336,4,leaf)
                p.para(x,339,body,330,22)
                if i<2 and n>=14:
                    p.arrow(x+343,297,x+385,leaf)
        elif n in (2, 6, 7, 8, 10, 11, 13, 18):
            label,body=rows[0]
            p.rect(66,207,440,367,green)
            p.text(98,249,label,31,AQUA,True,width=370)
            p.para(98,339,body,366,23,WHITE)
            for i,(label,body) in enumerate(rows[1:]):
                y=220+i*190
                p.text(560,y,label,25,green,True)
                p.para(560,y+52,body,630,22)
                if i==0:
                    p.line(560,386,1214,386,RULE)
        elif n==12:
            for i,label in enumerate(["지원 높음","지원 낮음"]):
                p.text(285+i*455,205,label,23,green,True)
            for i,(label,body) in enumerate(rows[:2]):
                y=260+i*134
                p.text(68,y+34,label,24,green,True)
                for j,detail in enumerate(body.split(". ")[:2]):
                    x=263+j*455
                    highlight=i==1 and j==1
                    p.rect(x,y,440,122,green if highlight else PALE)
                    p.para(x+20,y+20,detail.rstrip(".")+".",398,20,WHITE if highlight else INK)
            p.para(68,552,rows[2][1],1140,20,MUTED)
        elif n==4:
            p.line(90,270,1180,270,RULE,4)
            p.line(285,270,910,270,leaf,8)
            for x,label in [(285,"등록 시각 포함"),(910,"30일 뒤 제외")]:
                p.dot(x,270,10,green)
                p.text(x-65,302,label,22,green,True)
            for i,(label,body) in enumerate(rows):
                y=390+i*64
                p.text(68,y,label,21,green,True)
                p.para(210,y,body,982,20)
        else:
            for i,(label,body) in enumerate(rows):
                y=210+i*132
                p.line(66,y,1214,y,RULE)
                p.text(68,y+30,label,25,green,True,width=275)
                p.para(365,y+30,body,830,23)
        p.line(66,606,1214,606,RULE)
        p.text(66,663,"채용 플랫폼   /   팀 최종 발표 공개용 재구성",15,leaf,True)
        p.text(1110,663,f"{n:02d} / 18",15,MUTED,width=104,align="right")
    finish(d,out,"팀 발표 공개용 재구성")


def main():
    ap=argparse.ArgumentParser();ap.add_argument("--out",default="deliverables");args=ap.parse_args()
    dest=Path(args.out);dest.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        prepare_fonts(tmp)
        team_presentation(dest/"team-presentation.pdf")
        presentation(dest/"presentation.pdf")
        report(dest/"analysis-report.pdf")
    print("PDFs created:",dest.resolve())

if __name__=="__main__": main()
