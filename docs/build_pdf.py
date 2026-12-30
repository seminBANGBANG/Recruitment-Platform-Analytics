from pathlib import Path
import argparse, math, os, tempfile
import pymupdf as fitz
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.ttLib import TTFont
from fontTools import subset

INK="#18253A"; DARK="#101C30"; BLUE="#214BE5"; MID="#45607F"; MUTED="#56677B"
PAPER="#FAFBFE"; WHITE="#FFFFFF"; PALE="#EDF2FF"; RULE="#D7DFE8"; LIGHT="#AFC1EA"
AQUA="#79E0CC"; ORANGE="#B85927"; GOLD="#F5C17C"; LGRAY="#F0F3F7"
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
    def __init__(self,doc,w,h,bg=WHITE):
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
        self.line(64,675,1216,675,"#46536C" if dark else RULE)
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
    p.rect(920,0,360,720,"#152A53")
    p.text(70,65,"PRODUCT ANALYTICS  /  CASE STUDY",20,AQUA,True)
    p.text(70,180,"채용 플랫폼의\n첫 지원 확보 문제",62,WHITE,True,lead=83)
    p.text(70,405,"공고별 관찰 기간을 맞추고 개선 우선순위를 정하다",25,LIGHT)
    p.text(70,574,"방세민  /  데이터 분석 부트캠프 팀 프로젝트",21,WHITE)
    for i,w in enumerate([180,250,110,205,150]):
        p.bar(965,190+i*67,w,12,AQUA if i==2 else BLUE)
    p=slide(d,2,"첫 지원이 없는 공고를 어디서부터 줄일까","개인 분석의 출발점은 비교 가능한 공고 성과 지표였습니다.")
    pair(p,("개인 담당","등록 후 30일 코호트와 고유 지원자 기준을 설계했습니다. 직군별 미확보 규모와 비율, 경력조건 차이를 비교하고 외부 직종 통계를 검토했습니다."),("팀 공동 작업","공통 전처리와 품질 점검, 발표 구성에 참여했습니다. 팀원들의 조회·북마크 분석과 공고 유형 분류를 함께 검토해 개선 가설을 논의했습니다."))
    p=slide(d,3,"조회 로그에서 공고 단위로 질문을 바꿨다","조회 주소를 공고 ID에 안정적으로 연결할 수 없었습니다.")
    for i,(a,b) in enumerate([("조회 기록","공고 연결 불충분"),("공고 등록","비교 시작 시각"),("지원 기록","공고별 고유 지원자")]):
        x=66+i*394
        p.rect(x,254,338,162,PALE)
        p.text(x+22,281,a,27,BLUE,True)
        p.text(x+22,346,b,21)
        if i<2:p.arrow(x+345,337,x+387)
    p.para(66,480,"공고마다 같은 기간을 관찰해 첫 지원 기록의 유무를 비교했습니다. 조회에서 지원으로 이어지는 전환율은 계산하지 않았습니다.",1120,23)
    p=slide(d,4,"등록 시각부터 30일을 비교한다","관찰창 개념도  /  등록 시각 포함, 종료 시각 제외")
    p.line(95,334,1180,334,RULE,4)
    p.line(310,334,930,334,BLUE,7)
    for x,lab in [(130,"등록 전 제외"),(310,"등록 시각 포함"),(930,"정확히 30일 뒤 제외")]:
        p.dot(x,334,10,BLUE if x==310 else MID)
        p.text(x-45,365,lab,20,bold=True)
    p.text(445,245,"같은 공고에 반복 지원해도 한 명",23,BLUE,True)
    p.para(66,496,"관찰 기간이 부족한 공고는 제외하고, 지원 기록이 없는 공고는 분모에 남겼습니다. 실제 노출 기간이나 조기 마감 여부는 확인할 수 없었습니다.",1120,22)
    p=slide(d,5,"건수와 비율이 가리키는 직군은 다르다","독립 합성 예제  /  가상 직군별 첫 지원 미확보")
    for i,(name,count,rate) in enumerate([("A",4,50),("B",3,75),("C",1,16.7)]):
        y=247+i*85
        p.text(80,y,name,24,bold=True)
        p.bar(170,y+6,count*80,22,BLUE)
        p.text(520,y,str(count)+"건",20)
        p.bar(686,y+6,rate*5,22,MID)
        p.text(1090,y,f"{rate:g}%",20)
    p.text(170,185,"미확보 공고 수",21,BLUE,True)
    p.text(686,185,"직군 내 미확보 비율",21,MID,True)
    p.para(66,537,"합성 예제에서는 A가 규모 우선, B가 비율 우선입니다. 실제 분석에서도 두 기준을 나눠 비교했습니다.",1120,21)
    p=slide(d,6,"개선 후보를 더 좁혀 봤다","실제 프로젝트의 정성적 판단")
    pair(p,("직군 안에서 비교","미확보 공고가 많이 모인 직군에서 경력 전용 공고와 신입·경력 공고를 비교했습니다. 경력 전용 공고의 첫 지원 확보율이 낮았습니다."),("외부 통계로 맥락 확인","KECO 직종 매핑이 가능한 범위에서 구인배수를 살폈습니다. 시장 통계와 플랫폼 공고는 모집단과 분모가 달라 직접 비교하지 않았습니다."))
    p=slide(d,7,"공고 작성 가이드의 효과를 어떻게 볼까","팀의 후속 실험 제안  /  실제 개입은 수행하지 않음")
    pair(p,("비교 설계","대상 기업을 무작위로 나누고 한 집단에만 직무 요건과 업무 설명을 구체화하는 가이드를 제공합니다. 같은 기업의 공고는 같은 집단에 둡니다."),("판단 기준","등록 후 첫 지원 확보율을 비교하고 지원 품질과 조기 마감도 기록합니다. 노출·조회·지원에 공통 공고 키를 남겨 행동 경로를 확인합니다."))
    p=P(d,1280,720,DARK)
    p.text(68,65,"DECISION  /  NEXT STEP",21,AQUA,True)
    p.text(68,175,"비교 기준을 먼저 정하고\n개선할 공고를 선택했습니다.",48,WHITE,True,lead=72)
    p.para(68,410,"지원 미확보는 채용 실패를 뜻하지 않습니다. 경력조건에 따른 차이는 공고 구성과 노출의 영향을 받을 수 있어 실제 실험으로 검증해야 합니다.",1100,24,LIGHT)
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
            y=p.para(55,y+43,body,684,17)+46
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
("경력조건 비교","선정 직군의 경력 전용 공고와 신입·경력 공고를 연도별로 비교했습니다. 경력 전용 공고의 첫 지원 확보율이 낮았지만 직무 구성, 노출, 기업 특성 등 다른 설명이 남습니다."),
("시장 맥락","공공 직업분류 KECO와 내부 직군의 대응 범위를 점검했습니다. 비교 가능한 직종에서 연간 신규 구인인원 합계를 신규 구직신청 건수 합계로 나눴습니다. 월별 비율을 단순 평균하지 않았습니다."),
("해석 범위","공공 통계와 플랫폼 데이터는 모집단이 다릅니다. 구인배수는 노동시장 상황을 설명하는 참고 자료로만 사용했고 내부 지표의 원인으로 해석하지 않았습니다.")]),
("합성 예제로 검증한 계산","아래 숫자는 실제 플랫폼과 무관한 가상 사례입니다.",[
("입력 검증","가상 공고 19건 가운데 관찰 기간이 부족한 1건을 제외했습니다. 등록 전과 종료 경계의 지원 2건, 연결되지 않은 지원 1건을 구분했습니다. 유효 기록 16건에서 공고와 지원자 조합은 15개입니다."),
("공고별 집계","적격 공고 18건 중 10건이 첫 지원을 확보했습니다. 같은 사람이 여러 공고에 지원할 수 있으므로 공고별 고유 지원자 수의 합은 플랫폼 전체 고유 인원과 다릅니다."),
("순위 비교","A는 8건 중 4건이 미확보이고 B는 4건 중 3건이 미확보입니다. 규모 기준은 A, 비율 기준은 B가 우선입니다. 소규모 직군은 분모를 함께 제시합니다.")]),
("검증 한계와 후속 실험","관측된 차이를 실제 제품 개선으로 연결하는 조건",[
("기록의 한계","지원 기록이 없더라도 실제 노출이나 채용 여부를 알 수 없습니다. 수집 조건이 같은지 확인하기 전에는 연도 간 차이를 서비스 효과로 단정하지 않습니다."),
("팀 결과의 해석","조회 경험별 비교는 극단값에 민감하고 북마크 경험별 비교는 사용자 모집단에 따라 달라졌습니다. 모집기간 밖 지원도 포함돼 해당 분석은 개선안의 직접 근거에서 제외했습니다."),
("실험 제안","경력 전용 공고의 작성 가이드를 기업 단위로 무작위 배정해 첫 지원 확보율을 비교합니다. 기업별 공고 수 차이와 동일 기업 내 상관을 반영하고 지원 품질과 조기 마감도 확인합니다."),
("추가 계측","공고 키를 노출·조회·지원 이벤트에 일관되게 기록하고 게시·마감 시점과 수집 종료를 명시합니다. 실제 개입 효과는 측정하지 않았습니다.")])]

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--out",default="deliverables");args=ap.parse_args()
    dest=Path(args.out);dest.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        prepare_fonts(tmp)
        presentation(dest/"presentation.pdf")
        report(dest/"analysis-report.pdf")
    print("PDFs created:",dest.resolve())

if __name__=="__main__": main()
