"""Rebuild the three anonymized recruitment case-study PDFs.
Requires Python, PyMuPDF, fonttools; Noto Sans CJK KR or Noto Sans KR.
Set PORTFOLIO_FONT_DIR to a directory containing Korean fonts if needed.
No production data, private source documents, or internal metrics are read.
"""
from pathlib import Path
import os, math, io, re
import fitz
from fontTools.ttLib import TTFont
from fontTools import subset
from fontTools.varLib.instancer import instantiateVariableFont

OUT = Path(__file__).resolve().parents[1] / 'deliverables'
PAPER='#F7F6F0'; WHITE='#FFFFFF'; INK='#132D26'; FOREST='#123E31'; GREEN='#26664C'
MINT='#D4E6D9'; SAGE='#A9CBB4'; MUTED='#51655B'; RULE='#CCD6CE'; LIGHT='#E9EFE9'
CORAL='#A64F3F'; BLUSH='#F5E4DD'; OCHRE='#C5A86E'; GOLD='#F5EDD9'; DARK='#102E25'
SLIDE=(960,540); A4=(595,842)
def rgb(x):return tuple(int(x[i:i+2],16)/255 for i in (1,3,5))
# Keep original glyph IDs in embedded Korean CFF fonts. The text set comes from this source.
def font_bytes(bold):
    kind='Bold' if bold else 'Regular'; target=os.getenv('PORTFOLIO_FONT_DIR')
    dirs=[Path(target)] if target else []
    dirs += [Path('/usr/share/fonts/opentype/noto'),Path(os.getenv('WINDIR','C:/Windows'))/'Fonts']
    choices=[]
    for d in dirs:
        if not d.exists(): continue
        for name in [f'NotoSansCJK-{kind}.ttc',f'NotoSansCJKkr-{kind}.otf',f'NotoSansKR-{kind}.ttf','NotoSansKR-VF.ttf','NotoSansKR[wght].ttf']:
            if (d/name).exists(): choices.append(d/name)
        if not choices:
            choices+=list(d.glob('NotoSansKR*Variable*.ttf'))
        if choices: break
    if not choices: raise FileNotFoundError('Install Noto Sans CJK KR or set PORTFOLIO_FONT_DIR')
    path=choices[0]
    f=TTFont(path,fontNumber=1 if path.suffix.lower()=='.ttc' else 0)
    if 'fvar' in f:
        f=instantiateVariableFont(f,{'wght':700 if bold else 400},inplace=True)
    chars=set(Path(__file__).read_text(encoding='utf8'))|set(chr(i) for i in range(32,127))
    opt=subset.Options(retain_gids=True); opt.notdef_glyph=True; opt.notdef_outline=True
    ss=subset.Subsetter(options=opt); ss.populate(text=''.join(chars)); ss.subset(f)
    buf=io.BytesIO();f.save(buf);return buf.getvalue()
FB={'R':font_bytes(False),'B':font_bytes(True)}
F={k:fitz.Font(fontbuffer=b) for k,b in FB.items()}
def width(s,size,bold=False):return F['B' if bold else 'R'].text_length(s,fontsize=size)
def wrap(s,w,size,bold=False):
    lines=[]
    for paragraph in s.split('\n'):
        if not paragraph:lines.append('');continue
        line=''
        for token in paragraph.split(' '):
            tentative=token if not line else line+' '+token
            if width(tentative,size,bold)<=w:line=tentative;continue
            if line:lines.append(line);line=''
            while width(token,size,bold)>w:
                n=1
                while n<len(token) and width(token[:n+1],size,bold)<=w:n+=1
                lines.append(token[:n]);token=token[n:]
            line=token
        lines.append(line)
    return lines
class Page:
    def __init__(self,doc,size=SLIDE,bg=PAPER):
        self.p=doc.new_page(width=size[0],height=size[1]);self.w,self.h=size
        for k,b in FB.items():self.p.insert_font(fontname=k,fontbuffer=b)
        self.rect(0,0,self.w,self.h,bg)
    def rect(self,x,y,w,h,fill=None,stroke=None,sw=.8):
        self.p.draw_rect(fitz.Rect(x,y,x+w,y+h),color=rgb(stroke) if stroke else None,fill=rgb(fill) if fill else None,width=sw)
    def line(self,x,y,x2,y2,color=RULE,sw=1,dash=None):
        self.p.draw_line(fitz.Point(x,y),fitz.Point(x2,y2),color=rgb(color),width=sw,dashes=dash)
    def dot(self,x,y,r,fill=GREEN,stroke=None):
        self.p.draw_circle((x,y),r,fill=rgb(fill),color=rgb(stroke) if stroke else None,width=1)
    def arrow(self,x,y,x2,y2,color=GREEN,sw=1.8):
        self.line(x,y,x2,y2,color,sw);a=math.atan2(y2-y,x2-x);L=8
        self.line(x2,y2,x2-L*math.cos(a-.52),y2-L*math.sin(a-.52),color,sw)
        self.line(x2,y2,x2-L*math.cos(a+.52),y2-L*math.sin(a+.52),color,sw)
    def txt(self,x,y,s,size=16,color=INK,bold=False,align='left',w=None):
        s=str(s);tw=width(s,size,bold)
        if w is not None and tw>w+0.5: raise ValueError(f'text overflow {tw:.1f}/{w}: {s}')
        if align=='right':x-=tw
        elif align=='center':x-=tw/2
        if x<-0.1 or x+tw>self.w+.1 or y<0 or y+size*1.2>self.h+0.1:raise ValueError(f'outside page: {s} {x} {y}')
        self.p.insert_text((x,y+size*1.01),s,fontsize=size,fontname='B' if bold else 'R',color=rgb(color))
    def block(self,x,y,s,w,size=16,color=INK,bold=False,lh=1.55,maxh=None):
        lines=wrap(s,w,size,bold);dy=size*lh
        if maxh is not None and (len(lines)-1)*dy+size*1.25>maxh+.1:
            raise ValueError(f'block overflow {len(lines)} lines: {s}')
        for i,li in enumerate(lines):self.txt(x,y+i*dy,li,size,color,bold,w=w)
        return y+len(lines)*dy
    def header(self,title,subtitle=None,section='개인 분석',dark=False):
        c=WHITE if dark else INK; m=SAGE if dark else MUTED
        self.txt(48,25,section,11,m,True)
        self.txt(48,52,title,33,c,True,w=864)
        if subtitle:self.block(48,100,subtitle,864,15,m,lh=1.35,maxh=45)
    def footer(self,n,total,kind,foot=None,dark=False):
        c=SAGE if dark else MUTED; l='#456B5B' if dark else RULE
        if foot:self.block(48,470,foot,864,10,c,lh=1.35,maxh=30)
        self.line(48,511,912,511,l,.8)
        self.txt(48,517,kind,9,c)
        self.txt(912,517,f'{n:02d} / {total:02d}',9,c,align='right')
    def panel(self,x,y,w,h,title,body,fill=WHITE,accent=GREEN,size=16):
        self.rect(x,y,w,h,fill)
        self.rect(x,y,4,h,accent)
        self.txt(x+17,y+15,title,19,INK,True,w=w-34)
        self.block(x+17,y+50,body,w-34,size,MUTED,maxh=h-57)
    def label(self,x,y,s,c=GREEN):self.txt(x,y,s,11,c,True)
    def key(self,x,y,heading,body,w,color=GREEN):
        self.txt(x,y,heading,21,color,True,w=w)
        self.block(x,y+37,body,w,16,MUTED,maxh=120)
def docnew(title):
    d=fitz.open();d.set_metadata({'title':title,'author':'방세민','subject':'익명화한 데이터 분석 포트폴리오','keywords':'Product Analytics, Cohort, Python, pandas'});return d
def save(doc,name):
    doc.save(OUT/name,garbage=4,deflate=True,clean=True)
    doc.close()
def cover(d,kind,personal=True):
    p=Page(d,bg=FOREST if personal else PAPER)
    if personal:
        p.rect(594,0,366,540,DARK)
        p.rect(606,0,4,540,SAGE)
        tc=WHITE; sc=SAGE; tc2=MINT
    else:
        p.rect(594,0,366,540,FOREST)
        tc=INK;sc=GREEN;tc2=MUTED
    # Editorial graphic: stylized, non-data sheets for a job posting and an application.
    p.rect(667,104,205,282,SAGE)
    p.rect(635,139,205,282,WHITE)
    p.rect(635,139,205,9,GREEN)
    p.rect(655,169,72,10,GREEN);p.rect(655,191,133,6,RULE);p.rect(655,205,117,6,RULE)
    for j,(ww,col) in enumerate([(146,MINT),(111,MINT),(133,RULE)]):
        yy=248+j*25;p.rect(655,yy,ww,8,col)
    p.rect(655,349,165,39,FOREST)
    p.txt(737.5,358,'첫 지원',17,WHITE,True,'center')
    p.dot(850,114,28,OCHRE);p.line(840,114,847,121,INK,2.4);p.line(847,121,862,106,INK,2.4)
    p.txt(48,42,kind,13,sc,True)
    p.line(48,83,546,83,SAGE if personal else RULE,1)
    title='채용 플랫폼의\n첫 지원 확보 문제' if personal else '채용 플랫폼은\n기업과 구직자를\n잘 연결하고 있을까?'
    for i,line in enumerate(title.split('\n')):p.txt(48,143+i*61,line,43 if personal else 38,tc,True,w=505)
    p.block(48,299 if personal else 345,'공고별 관찰 시간을 맞추고, 개선할 대상을 좁히다' if personal else '구직자 행동과 공고 등록 후 첫 지원을 함께 살펴본 팀 분석',490,19,tc2,lh=1.5,maxh=75)
    p.line(48,440,546,440,SAGE if personal else RULE,1)
    p.txt(48,452,'방세민' if personal else '팀 프로젝트 결과',18,tc,True)
    p.txt(48,481,'데이터 분석 부트캠프 팀 프로젝트' if personal else '방세민 개인 포트폴리오용 재구성',13,tc2)
    p.txt(913,498,'개념 일러스트',9,MINT,align='right')
    return p
def timeline(p,x,y,w,small=False):
    # Equal observation window; explicit half-open boundary.
    s=x+96;e=x+w-94
    p.line(x+17,y,e+52,y,RULE,2)
    p.line(s,y,e,y,GREEN,7);p.dot(s,y,6,GREEN);p.dot(e,y,7,PAPER,GREEN)
    p.dot(x+32,y,4,CORAL);p.dot(e+36,y,4,CORAL)
    fs=12 if small else 14
    p.txt(s,y-37,'등록 시각',fs,INK,True,'center')
    p.txt(e,y-37,'30일 뒤',fs,INK,True,'center')
    p.txt(x+32,y+13,'등록 전 제외',fs-2,CORAL,False,'center')
    p.txt((s+e)/2,y+15,'포함 구간: 등록 시각 이상, 30일 뒤 미만',fs-1,GREEN,True,'center')
    p.txt(e+24,y+36,'종료 경계 제외',fs-2,CORAL,False,'center')
def metric_tiles(p,x,y,w,h,vals,labels,colors=None):
    gap=15; each=(w-gap*(len(vals)-1))/len(vals)
    for i,(v,lab) in enumerate(zip(vals,labels)):
        xx=x+i*(each+gap);fill=(colors or [WHITE]*len(vals))[i]
        p.rect(xx,y,each,h,fill)
        p.txt(xx+16,y+12,lab,13,WHITE if fill==FOREST else MUTED,True,w=each-32)
        p.txt(xx+16,y+40,v,35,WHITE if fill==FOREST else GREEN,True,w=each-32)
def rank_chart(p,x,y,w,h):
    # Dual aligned scale; same group ordering and zero origins.
    a=x+60; col=(w-100)/2; b=x+col+100
    p.txt(a,y,'미확보 공고 수',15,INK,True);p.txt(b,y,'직군 내 미확보율',15,INK,True)
    y0=y+52; step=(h-54)/3
    for i,(f,n,N) in enumerate([('A',4,8),('B',3,4),('C',1,6)]):
        yy=y0+i*step; rate=n/N
        p.txt(x,yy-1,f,18,INK,True);p.txt(x+25,yy+4,f'{N}건',10,MUTED)
        p.rect(a,yy+3,col-55,18,LIGHT);p.rect(a,yy+3,(col-55)*n/4,18,GREEN if i==0 else SAGE)
        p.txt(a+col-47,yy-1,f'{n}건',14,GREEN if i==0 else MUTED,True)
        p.rect(b,yy+3,col-55,18,LIGHT);p.rect(b,yy+3,(col-55)*rate,18,GREEN if i==1 else SAGE)
        p.txt(b+col-47,yy-1,f'{rate*100:.1f}%'.replace('.0%','%'),14,GREEN if i==1 else MUTED,True)
    p.txt(a,y+h+6,'기준: 미확보 공고 4건을 최대 막대로 표시',9,MUTED)
    p.txt(b,y+h+6,'기준: 100%를 전체 막대로 표시',9,MUTED)
def flow(p,x,y,items,w=864,h=90,colors=None):
    gap=31; bw=(w-gap*(len(items)-1))/len(items)
    for i,(head,body) in enumerate(items):
        xx=x+i*(bw+gap);c=(colors or [WHITE]*len(items))[i]
        p.rect(xx,y,bw,h,c); fg=WHITE if c==FOREST else INK; fg2=MINT if c==FOREST else MUTED
        p.txt(xx+12,y+12,head,17,fg,True,w=bw-24)
        p.block(xx+12,y+42,body,bw-24,13,fg2,lh=1.4,maxh=h-47)
        if i<len(items)-1:p.arrow(xx+bw+5,y+h/2,xx+bw+gap-5,y+h/2,GREEN)
def strip(p,x,y,w,title,body,dark=False):
    p.rect(x,y,w,64,FOREST if dark else MINT)
    p.txt(x+17,y+8,title,16,WHITE if dark else INK,True,w=w-34)
    p.block(x+17,y+34,body,w-34,13,MINT if dark else MUTED,lh=1.25,maxh=25)
def codebox(p,x,y,w,h,lines,fs=13):
    p.rect(x,y,w,h,DARK)
    for i,line in enumerate(lines):p.txt(x+16,y+13+i*fs*1.5,line,fs,MINT,False,w=w-32)
def actual_decision(p,x,y,w,h):
    p.rect(x,y,w,h,FOREST)
    p.label(x+18,y+14,'실제 프로젝트 판단',SAGE)
    p.block(x+18,y+42,'SW 개발 직군을\n첫 검토 대상으로 선정',w-36,23,WHITE,True,lh=1.45,maxh=80)
    p.block(x+18,y+120,'미확보 공고의 전체 규모가 가장 컸습니다. 높은 비율의 소규모 직군은 별도 진단 대상으로 남겼습니다.',w-36,15,MINT,maxh=h-130)

# Personal case study: 8 pages
def personal():
    d=docnew('채용 플랫폼의 첫 지원 확보 문제 - 개인 분석');cover(d,'개인 분석 사례',True)
    p=Page(d);p.header('첫 지원이 없는 공고를 어디서부터 줄일까','공고 등록 후 30일을 공통 기준으로 잡아, 개선 범위를 우선 선정했습니다.')
    p.rect(48,151,540,288,FOREST)
    p.label(70,170,'핵심 의사결정',SAGE)
    p.block(70,207,'직군별 미확보 규모를 먼저 보고\n경력 조건까지 비교했습니다',496,28,WHITE,True,lh=1.42,maxh=105)
    p.line(70,310,565,310,'#527765',1)
    p.block(70,326,'소프트웨어 개발 직군을 우선 검토하고, 경력 전용 공고의 작성 가이드를 후속 실험 후보로 좁혔습니다.',496,18,MINT,lh=1.5,maxh=101)
    p.key(617,157,'개인 담당','30일 관찰창 설계, 고유 지원자 집계, 직군 순위 비교와 경력조건 분석',290)
    p.line(617,280,912,280,RULE)
    p.key(617,299,'팀 공동 작업','전처리 품질 점검, 팀원 분석 검토, 발표 구성과 개선안 논의',290)
    p.footer(2,8,'방세민  /  채용 플랫폼 분석','데이터: 부트캠프에서 제공한 실제 기업의 마스킹 자료. 기업 식별 정보 및 내부 수치는 비공개.')
    p=Page(d);p.header('조회 로그의 한계에서 문제를 다시 정의했다','상세 조회 주소와 공고 ID를 안정적으로 연결할 수 없었습니다.')
    p.rect(48,154,864,110,WHITE)
    p.txt(70,171,'원래 질문',13,MUTED,True);p.txt(70,204,'조회에서 지원으로 얼마나 이어지는가?',24,INK,True)
    p.txt(880,171,'연결 불충분',13,CORAL,True,'right');p.line(669,216,861,216,RULE,2,'[4 4]');p.dot(669,216,6,CORAL);p.dot(861,216,6,CORAL);p.txt(766,227,'공고 ID',12,CORAL,False,'center')
    p.arrow(480,273,480,303,GREEN,2)
    flow(p,48,311,[('공고 등록','비교 기준 시각'),('30일 관찰','공고별 동일 기간'),('첫 지원 확보','고유 지원자 1명 이상')],h=96,colors=[WHITE,WHITE,FOREST])
    p.footer(3,8,'방세민  /  채용 플랫폼 분석','조회 대비 지원 전환율을 계산하지 않고, 적격 공고를 분모로 첫 지원 확보율을 정의했습니다.')
    p=Page(d);p.header('등록 시각부터 30일을 비교한다','등록 시각은 포함하고 정확히 30일 뒤는 제외합니다.')
    p.rect(48,148,864,159,WHITE);timeline(p,72,213,816)
    p.panel(48,325,420,120,'공고 단위 분모','관찰 기간이 부족한 공고를 제외하고, 지원 기록이 없는 공고도 분모에 남겼습니다.',WHITE)
    p.panel(492,325,420,120,'고유 지원자','같은 사람이 같은 공고에 여러 번 지원해도 한 명으로 집계했습니다.',WHITE)
    p.footer(4,8,'방세민  /  채용 플랫폼 분석','실제 분석의 관측 종료는 마지막 지원 기록 시각으로 추정했습니다. 실제 노출 기간과 조기 마감은 미확인입니다.')
    p=Page(d);p.header('건수와 비율은 서로 다른 우선순위를 가리킨다','가상 직군 A, B, C를 사용한 독립 합성 예제')
    p.rect(48,149,566,294,WHITE);rank_chart(p,64,169,528,216)
    actual_decision(p,633,149,279,294)
    p.footer(5,8,'방세민  /  채용 플랫폼 분석','왼쪽 수치 및 직군 A/B/C는 실제 플랫폼과 무관한 합성 데이터입니다. 오른쪽은 실제 프로젝트의 정성적 판단입니다.')
    p=Page(d);p.header('SW 개발 안에서 경력조건별 차이를 살폈다','두 해의 같은 달 범위에서 첫 지원 확보율을 비교했습니다.')
    p.rect(48,148,525,295,WHITE);p.txt(67,166,'실제 분석에서 나타난 방향',19,INK,True)
    for i,t in enumerate(['첫 번째 해','두 번째 해']):
        yy=214+i*78;p.txt(69,yy,t,15,MUTED,True)
        p.rect(184,yy-4,150,49,MINT);p.txt(259,yy+7,'경력 전용',17,INK,True,'center')
        p.txt(356,yy+6,'<',25,GREEN,True,'center')
        p.rect(383,yy-4,167,49,LIGHT);p.txt(466.5,yy+7,'신입·경력',17,INK,True,'center')
    p.block(68,378,'표시는 관측 방향만 의미하며 차이의 크기를 나타내지 않습니다.',470,13,MUTED)
    p.key(601,151,'시장 맥락','KECO 직종 매핑이 가능한 범위에서 공공 구인·구직 통계를 검토했습니다.',310)
    p.line(601,280,912,280,RULE);p.key(601,297,'재표집 검증','지표별 조건으로 다시 계산해도 원본의 구간과 결론은 같았습니다.',310)
    p.footer(6,8,'방세민  /  채용 플랫폼 분석','공공통계는 시장 맥락을 이해하기 위한 참고 자료입니다. 경력요건의 인과 효과는 확인하지 않았습니다.')
    p=Page(d);p.header('개인 분석 코드로 관찰창과 집계를 재현했다','공개 노트북의 분석 로직을 살리고 독립적인 가상 입력으로 검증했습니다.')
    p.rect(48,151,459,263,WHITE);p.txt(65,166,'공개 노트북 코드 일부',17,INK,True)
    codebox(p,65,196,425,160,['base = registered[','    registered["time"] + pd.Timedelta(days=30) <= last_app','].copy()','per_job = within.groupby("job").agg(','    application_records_30d=("person", "size"),','    unique_applicants_30d=("person", "nunique"),','    first_application_at=("time_apply", "min")',')'],11.5)
    p.block(65,367,'관찰 기간을 제한한 뒤 고유 지원자를 집계하고, 공고 목록과 왼쪽 조인합니다.',425,14,MUTED,maxh=45)
    p.label(528,151,'합성 예제 / 공고 기준')
    metric_tiles(p,528,174,384,91,['18','10','4'],['적격 공고','첫 지원','복수 지원'],[WHITE,FOREST,WHITE])
    p.panel(528,283,384,133,'자동화 테스트 5개','경계 시각, 중복 지원, 관찰 기간, 직군 순위와 재표집 분모를 검증했습니다.',WHITE,size=14)
    p.footer(7,8,'방세민  /  채용 플랫폼 분석','코드: analysis/first_application.ipynb, cohort.py. 기업 단위 재표집은 지표별 분모에 따라 유효 반복을 구분합니다.')
    p.p.insert_link({'kind':fitz.LINK_URI,'from':fitz.Rect(48,469,306,488),'uri':'https://github.com/seminBANGBANG/Recruitment-Platform-Analytics/blob/main/analysis/first_application.ipynb'})
    p=Page(d,bg=FOREST);p.header('공고 작성 가이드의 효과를 검증한다','팀의 후속 제안이며 실제 서비스 개입은 수행하지 않았습니다.',dark=True)
    p.txt(48,153,'대상: SW 개발 경력 전용 공고',20,WHITE,True)
    p.rect(48,199,216,96,MINT);p.txt(156,218,'대상 기업',22,INK,True,'center');p.txt(156,255,'기업 단위 무작위 배정',13,MUTED,False,'center')
    p.line(264,247,302,247,SAGE,1.5)
    p.rect(326,174,249,75,WHITE);p.txt(340,190,'대조군',16,INK,True);p.txt(340,217,'현재 작성 방식 유지',14,MUTED)
    p.rect(326,267,249,75,SAGE);p.txt(340,283,'실험군',16,INK,True);p.txt(340,310,'구체적인 작성 가이드 제공',14,INK)
    p.line(302,211,302,304,SAGE,1.5);p.arrow(302,211,326,211,SAGE,1.5);p.arrow(302,304,326,304,SAGE,1.5)
    p.arrow(575,211,621,211,SAGE);p.arrow(575,304,621,304,SAGE)
    p.rect(627,174,285,168,DARK);p.txt(644,188,'핵심 지표',15,SAGE,True);p.txt(644,218,'30일 첫 지원 확보율',21,WHITE,True,w=251)
    p.block(644,258,'보조 지표: 복수 확보율, 지원 품질, 조기 마감, 작성 중 이탈',251,14,MINT,maxh=65)
    p.line(48,368,912,368,'#527765')
    p.block(48,389,'지원 기록이 없다는 사실만으로 채용 실패를 판단할 수 없습니다. 노출·조회·지원에 공통 공고 키를 남기고 실제 노출 기간을 확인해야 합니다.',864,17,WHITE,maxh=68)
    p.footer(8,8,'방세민  /  채용 플랫폼 분석',dark=True)
    save(d,'presentation.pdf')

# Team presentation: preserve the original 18-page narrative, using diagrams and comparison exhibits.
def team():
    d=docnew('채용 플랫폼 첫 지원 확보 - 팀 발표 공개용 재구성');cover(d,'팀 최종 발표 / 공개용 재구성',False)
    def start(n,title,subtitle,sect='팀 분석'):
        p=Page(d);p.header(title,subtitle,sect);return p
    def end(p,n,foot=None):p.footer(n,18,'채용 플랫폼  /  팀 최종 발표 공개용 재구성',foot)
    p=start(2,'첫 지원이 없는 공고에 주목했습니다','팀의 핵심 판단을 먼저 소개합니다.')
    p.rect(48,150,420,289,FOREST);p.label(70,171,'우선 검토',SAGE);p.block(70,210,'첫 지원이 없는\nSW 개발 공고',360,35,WHITE,True,lh=1.35,maxh=120);p.block(70,338,'미확보 공고가 가장 많은 직군부터 개선을 검토했습니다.',360,17,MINT,maxh=79)
    for i,(head,body) in enumerate([('공고 작성 가이드','경력 전용 공고의 지원 요건과 실제 업무를 명확히'),('관심 행동 계측','같은 공고의 북마크와 지원 경로를 연결'),('초기 공고 관리','실제 노출 후 지원이 없는 공고를 일찍 확인')]):
        yy=150+i*97;p.txt(494,yy+5,head,20,GREEN,True);p.block(494,yy+42,body,418,16,MUTED,maxh=48);p.line(494,yy+89,912,yy+89,RULE)
    end(p,2,'실제 기업 데이터는 비공개입니다. 슬라이드에는 정성적 결론 및 설명용 개념도만 표시합니다.')
    p=start(3,'기업과 구직자의 연결을 어디서 개선할까','세 가지 분석 축을 공통 목표에 연결했습니다.')
    for i,(head,body,question) in enumerate([('구직자 행동','상세 조회와 북마크 경험','지원 행동과 차이가 있는가?'),('공고 조건','급여 표시 가능 여부, 원격근무','지원 건수와 차이가 있는가?'),('공고 성과','30일 첫 지원 확보','어떤 공고가 지원을 확보하지 못했는가?')]):
        xx=48+i*294;p.rect(xx,158,276,216,FOREST if i==2 else WHITE);fg=WHITE if i==2 else INK;fg2=MINT if i==2 else MUTED
        p.txt(xx+18,177,head,23,fg,True);p.line(xx+18,221,xx+258,221,SAGE if i==2 else RULE)
        p.block(xx+18,241,body,240,17,fg2,maxh=58);p.block(xx+18,302,question,240,17,fg,True,maxh=66)
        p.arrow(xx+138,374,xx+138,394,GREEN)
    p.rect(48,400,864,47,MINT);p.txt(480,409,'공고별 첫 지원 확보율을 개선 목표로 선정',20,INK,True,'center')
    end(p,3)
    p=start(4,'공고별로 비교 가능한 30일을 확보했습니다','등록 시점이 다른 공고의 누적 지원 건수를 그대로 비교하지 않았습니다.')
    p.rect(48,148,864,152,WHITE);timeline(p,72,216,816)
    flow(p,48,325,[('대상 공고','30일 관찰 가능'),('유효 기록','등록 이후 30일 미만'),('고유 지원자','공고별 한 사람 한 번')],h=104,colors=[WHITE,WHITE,FOREST])
    end(p,4,'마지막 지원 기록 시각은 실제 수집 종료의 대리값입니다. 실제 노출과 조기 마감 여부는 미확인입니다.')
    p=start(5,'첫 지원 확보율을 핵심 지표로 선택했습니다','공고마다 서로 다른 지원자 수를 집계해 세 성과 상태를 구분했습니다.')
    for i,(v,head,body) in enumerate([('0명','첫 지원 미확보','개선이 필요한 공고군'),('1명','첫 지원 확보','지원자는 있으나 선택 폭이 좁은 공고군'),('2명+','복수 지원 확보','여러 지원자를 확보한 공고군')]):
        xx=48+i*294;bg=FOREST if i==0 else WHITE;fg=WHITE if i==0 else INK;f2=MINT if i==0 else MUTED;p.rect(xx,152,276,257,bg)
        p.txt(xx+20,172,v,45,fg,True);p.txt(xx+20,243,head,22,fg,True)
        p.block(xx+20,293,body,236,17,f2,maxh=91)
    p.block(48,425,'첫 지원 확보율 = 1명 이상인 적격 공고 수 / 전체 적격 공고 수',864,17,GREEN,True,maxh=35)
    end(p,5,'실제 공고별 분포의 수치와 기업 식별 정보는 공개하지 않습니다.')
    p=start(6,'조회 기록에 따른 차이는 극단값에 민감했습니다','사용자별 지원 건수의 평균 비교와 극단값 민감도 점검')
    p.rect(48,151,418,247,WHITE);p.txt(66,167,'전체 표본',20,INK,True);p.txt(66,213,'조회 기록 없음',16,MUTED,True);p.txt(66,247,'평균 지원 건수 높음',24,GREEN,True)
    p.line(66,297,448,297,RULE);p.block(66,314,'전체 표본의 웰치 검정에서는 유의한 차이를 확인하지 못했습니다.',382,16,MUTED,maxh=68)
    p.rect(494,151,418,247,WHITE);p.txt(512,167,'극단값 제외',20,INK,True);p.txt(512,213,'지원이 유난히 많은 1명 제외',16,MUTED,True)
    p.txt(512,247,'평균 차이 방향 반전',24,CORAL,True);p.line(512,297,894,297,RULE);p.block(512,314,'조회 기록이 없는 집단의 평균이 더 낮아졌고 웰치 검정에서 차이가 유의했습니다.',382,16,MUTED,maxh=68)
    p.txt(48,420,'판단: 조회 경험의 효과로 단정하지 않습니다.',19,GREEN,True)
    end(p,6,'실제 검정값은 비공개이며 극단값 제외 결과는 민감도 점검으로 해석합니다.')
    p=start(7,'북마크 경험과 지원 직군의 연관성은 작았습니다','사용자별 북마크 경험 유무와 지원 직군 분포를 비교했습니다.')
    p.rect(48,155,510,246,WHITE);p.txt(66,170,'비교한 집단',20,INK,True)
    p.rect(66,222,207,66,MINT);p.txt(169.5,243,'북마크 경험 있음',17,INK,True,'center')
    p.rect(332,222,207,66,LIGHT);p.txt(435.5,243,'북마크 경험 없음',17,INK,True,'center')
    p.txt(302.5,243,'vs',16,GREEN,True,'center')
    p.block(66,314,'직군별 지원 분포의 차이를 확인하고 크래머 V로 연관성의 크기를 살폈습니다.',470,17,MUTED,maxh=75)
    p.rect(581,155,331,246,FOREST);p.label(601,173,'해석',SAGE);p.block(601,211,'연관성은 작음',291,28,WHITE,True,maxh=46);p.block(601,267,'같은 공고를 북마크한 뒤 지원했는지 시간순으로 연결할 수 없어 개인별 전환율은 계산하지 않았습니다.',291,16,MINT,maxh=117)
    end(p,7,'팀 검정의 저장 출력 차이가 있어 정확한 통계량을 제시하지 않습니다. 반복 지원과 모집단 문제도 남습니다.')
    p=start(8,'공고 조건별 평균 지원 건수에 차이가 있었습니다','조건에 따른 집단 차이를 웰치 검정으로 확인했습니다.')
    for i,(label,body,lim) in enumerate([('급여 표시 가능','가능 공고의 평균 지원 건수가 더 높음','실제 급여가 표시됐는지는 별도 확인'),('원격근무 가능','가능 공고의 평균 지원 건수가 더 높음','직군과 기업 구성의 차이가 남음')]):
        xx=48+i*442;p.rect(xx,149,422,240,WHITE);p.txt(xx+18,166,label,21,INK,True)
        p.rect(xx+18,220,386,54,MINT);p.txt(xx+35,234,'관측: 더 많은 평균 지원',19,GREEN,True)
        p.line(xx+18,300,xx+404,300,RULE);p.block(xx+18,320,lim,386,16,CORAL,maxh=60)
    strip(p,48,404,864,'해석 범위','관측된 집단 차이를 조건 자체의 인과 효과로 해석하지 않습니다.')
    end(p,8)
    p=start(9,'미확보 공고 수로 첫 검토 직군을 정했습니다','규모는 개선 범위, 비율은 직군 내 문제의 빈도를 보여줍니다.')
    p.rect(48,155,427,272,FOREST);p.label(68,173,'규모 기준 / FIRST PRIORITY',SAGE);p.txt(68,208,'소프트웨어 개발',29,WHITE,True);p.block(68,263,'미확보 공고가 가장 많아 개선할 수 있는 공고 범위가 컸습니다.',385,18,MINT,maxh=117)
    p.rect(495,155,417,272,WHITE);p.label(515,173,'비율 기준 / SEPARATE REVIEW');p.txt(515,208,'하드웨어 개발',25,INK,True);p.block(515,250,'미확보 비율이 가장 높지만 공고 수가 적어 분모를 함께 확인했습니다.',377,16,MUTED,maxh=86);p.line(515,326,892,326,RULE);p.txt(515,343,'운영 직군',19,INK,True);p.block(515,373,'SW 개발보다 높은 미확보 비율을 별도 진단 후보로 남겼습니다.',377,14,MUTED,maxh=44)
    end(p,9,'실제 내부 건수 및 비율은 비공개입니다.')
    p=start(10,'경력 전용 공고의 첫 지원 확보율이 낮았습니다','SW 개발 직군에서 두 해의 동일한 달 범위로 비교했습니다.')
    p.rect(48,151,540,260,WHITE)
    for i,t in enumerate(['첫 번째 해','두 번째 해']):
        yy=196+i*86;p.txt(68,yy+9,t,16,MUTED,True)
        p.rect(186,yy,148,50,MINT);p.txt(260,yy+12,'경력 전용',17,INK,True,'center')
        p.txt(357,yy+6,'<',26,GREEN,True,'center')
        p.rect(383,yy,180,50,LIGHT);p.txt(473,yy+12,'신입·경력',17,INK,True,'center')
    p.block(68,366,'두 해 모두 같은 방향을 관측했습니다. 크기는 표시하지 않습니다.',494,13,MUTED,maxh=38)
    p.key(612,152,'개선 후보','경력 전용 공고의 필수 조건·우대 조건과 업무 설명을 구체화하는 가이드를 검토합니다.',296)
    p.line(612,287,912,287,RULE);p.key(612,303,'검증 과제','공고 내용과 노출 차이가 남아 경력 요건의 효과는 별도 실험이 필요합니다.',296)
    end(p,10,'지표별 유효 조건을 적용해도 원본의 구간은 같았습니다. 마스킹 자료의 실제 수치는 비공개입니다.')
    p=start(11,'공공 통계로 노동시장 맥락을 확인했습니다','KECO 직종 분류와 내부 직군이 대응되는 범위만 검토했습니다.')
    p.rect(48,151,433,262,WHITE);p.txt(68,166,'구인배수 산식',20,INK,True)
    p.txt(265,228,'연간 신규 구인인원 합계',22,INK,True,'center');p.line(88,271,441,271,GREEN,2);p.txt(265,289,'연간 신규 구직신청 건수 합계',22,INK,True,'center')
    p.block(68,353,'월별 비율을 단순 평균하지 않고 연간 분자·분모를 각각 합산했습니다.',393,15,MUTED,maxh=56)
    p.rect(506,151,406,262,MINT);p.txt(526,166,'비교 가능한 직종',20,INK,True);p.txt(526,211,'소프트웨어 개발자',22,GREEN,True);p.txt(526,248,'디자이너',22,GREEN,True)
    p.line(526,291,892,291,RULE);p.block(526,313,'두 직종 모두 비교한 두 해 사이 구인배수가 하락했습니다. 플랫폼 모집단과 달라 시장 배경으로만 참고합니다.',366,16,MUTED,maxh=95)
    end(p,11)
    p=start(12,'관심과 지원이 모두 낮은 공고가 가장 많았습니다','팀은 북마크한 사람 수와 고유 지원자 수로 공고를 네 유형으로 구분했습니다.')
    x,y=139,173;cw,ch=280,111
    for i,(head,body) in enumerate([('관심 높음 / 지원 낮음','지원 과정의 장애물 후보'),('관심 높음 / 지원 높음','관심이 실제 지원으로 연결된 공고'),('관심 낮음 / 지원 낮음','가장 큰 유형 / 개선 후보'),('관심 낮음 / 지원 높음','직접 지원 경로 살펴볼 후보')]):
        xx=x+(i%2)*(cw+10);yy=y+(i//2)*(ch+10);bg=FOREST if i==2 else WHITE;fg=WHITE if i==2 else INK;fc=MINT if i==2 else MUTED
        p.rect(xx,yy,cw,ch,bg);p.txt(xx+13,yy+13,head,16,fg,True);p.block(xx+13,yy+44,body,cw-26,15,fc,maxh=58)
    p.txt(48,204,'관심 높음',12,MUTED,True);p.txt(48,323,'관심 낮음',12,MUTED,True)
    p.txt(x+cw/2,y+2*ch+24,'지원 낮음',13,MUTED,True,'center');p.txt(x+cw*1.5+10,y+2*ch+24,'지원 높음',13,MUTED,True,'center')
    p.rect(730,173,182,232,MINT);p.txt(745,190,'주의',17,INK,True);p.block(745,225,'지원이 낮은 집단에는 지원자가 있는 공고도 포함됩니다. 첫 지원 미확보와 구분합니다.',150,15,MUTED,maxh=159)
    end(p,12,'개념도는 유형을 나타내며 사각형 면적은 실제 집단 규모를 뜻하지 않습니다.')
    p=start(13,'모집기간별 지원 패턴은 재집계가 필요합니다','게시와 마감 기준에 맞춰 지원 시각을 확인해야 합니다.')
    p.rect(48,151,864,180,WHITE)
    p.rect(292,216,366,43,MINT);p.line(100,237,860,237,RULE,2);p.txt(475,181,'공고 모집기간',19,INK,True,'center')
    for xx,c in [(159,CORAL),(360,GREEN),(445,GREEN),(574,GREEN),(753,CORAL)]:p.dot(xx,237,7,c)
    p.txt(159,269,'기간 밖',13,CORAL,True,'center');p.txt(475,269,'기간 내',13,GREEN,True,'center');p.txt(753,269,'기간 밖',13,CORAL,True,'center')
    strip(p,48,355,864,'판단: 탐색 결과로 남김','기간 밖에만 지원 기록이 있는 공고도 확인했습니다. 게시 및 마감 기준 확인 뒤 기간 내 지원을 다시 집계합니다.')
    end(p,13,'위 점은 기록 유형을 설명하기 위한 개념 예시이며 실제 건수와 시각이 아닙니다.')
    p=start(14,'세 가지 개선 가설을 제안했습니다','관측된 문제를 검증 가능한 개입으로 연결합니다.','팀 제안')
    for i,(h,b,metric) in enumerate([('공고 작성','경력 전용 공고의 요건과 실제 업무를 구체화','30일 첫 지원 확보율'),('관심 행동','같은 공고의 관심 행동과 지원 완료를 연결','지원 완료율'),('초기 공고','지원이 없는 공고의 정보와 노출을 점검','첫 지원까지 걸린 시간')]):
        xx=48+i*294;p.rect(xx,153,276,279,FOREST if i==0 else WHITE);fg=WHITE if i==0 else INK;fc=MINT if i==0 else MUTED
        p.txt(xx+20,172,h,23,fg,True);p.block(xx+20,226,b,236,17,fc,maxh=103)
        p.line(xx+20,343,xx+256,343,SAGE if i==0 else RULE);p.label(xx+20,356,'평가 지표',SAGE if i==0 else GREEN);p.block(xx+20,379,metric,236,16,fg,True,maxh=46)
    end(p,14,'개선안은 제안이며 실제 적용 및 효과 검증은 수행하지 않았습니다.')
    p=start(15,'공고 작성 가이드를 기업 단위로 실험합니다','제안 1. 소프트웨어 개발 경력 전용 공고','팀 제안')
    p.rect(48,151,386,268,WHITE);p.txt(66,167,'작성 가이드',21,INK,True)
    for i,(tag,desc) in enumerate([('필수 요건','입사에 반드시 필요한 조건'),('우대 요건','선택적으로 우대하는 조건'),('실제 업무','경력이 필요한 이유와 담당 업무')]):
        yy=213+i*61;p.txt(66,yy,tag,17,GREEN,True);p.block(164,yy,desc,252,15,MUTED,maxh=46);p.line(66,yy+50,416,yy+50,RULE)
    p.rect(458,151,454,268,MINT);p.txt(477,167,'기업 단위 무작위 배정',21,INK,True)
    p.rect(477,219,193,80,WHITE);p.txt(489,231,'대조군',17,INK,True);p.txt(489,258,'기존 작성 방식',13,MUTED);p.rect(700,219,193,80,WHITE);p.txt(712,231,'실험군',17,INK,True);p.txt(712,258,'가이드 제공',13,MUTED);p.txt(685,245,'vs',13,GREEN,True,'center')
    p.block(477,321,'평가: 30일 첫 지원 확보율을 비교하고 지원 품질 및 작성 중 이탈을 함께 확인합니다.',416,16,MUTED,maxh=80)
    end(p,15,'같은 기업의 공고가 서로 다른 실험군에 포함되지 않게 배정합니다.')
    p=start(16,'관심에서 지원까지의 경로를 계측합니다','제안 2. 직군별 지원 경로 개선','팀 제안')
    flow(p,48,164,[('북마크','관심이 기록된 시점'),('지원 진입','지원 화면을 연 시점'),('지원 완료','완료 이벤트 시점')],h=107,colors=[WHITE,WHITE,FOREST])
    p.rect(48,286,864,39,MINT);p.txt(480,294,'공통 사용자 키 + 공통 공고 키',16,INK,True,'center')
    p.panel(48,348,420,102,'실험','사용자 단위로 정보 배치나 지원 진입 화면을 다르게 보여줍니다.',WHITE,size=14)
    p.panel(492,348,420,102,'평가','지원 완료율과 지원 품질의 변화를 함께 확인합니다.',WHITE,size=14)
    end(p,16,'계측과 실험은 제안 단계입니다.')
    p=start(17,'첫 지원이 없는 초기 공고를 관리합니다','제안 3. 실제 노출을 기반으로 초기 운영 개입','팀 제안')
    flow(p,48,174,[('실제 노출 확인','일정 기간 노출됐는지 확인'),('미확보 선별','지원이 없는 공고 확인'),('무작위 배정','정보 보강 또는 점검 제안')],h=113,colors=[WHITE,WHITE,FOREST])
    p.rect(48,311,864,135,WHITE);p.txt(67,326,'평가: 첫 지원까지 걸린 시간',21,INK,True)
    p.line(85,384,580,384,RULE,2);p.dot(85,384,5,GREEN);p.dot(356,384,7,GREEN);p.dot(580,384,7,PAPER,CORAL)
    p.txt(85,396,'등록',12,MUTED,False,'center');p.txt(356,396,'첫 지원',12,GREEN,True,'center');p.txt(580,396,'관측 종료',12,CORAL,True,'center')
    p.block(633,356,'관측 종료까지 지원이 없는 공고도 분석에 남깁니다.',259,16,MUTED,maxh=84)
    end(p,17,'실제 효과와 적정 개입 시점은 후속 검증 과제입니다.')
    p=Page(d,bg=FOREST);p.header('첫 지원 확보율을 중심으로 다시 측정합니다','팀 최종 제안: 실제 적용이나 효과 측정은 수행하지 않았습니다.','팀 제안',dark=True)
    for i,(h,b) in enumerate([('기록 개선','등록·마감·실제 노출과 수집 종료를 일관되게 기록'),('첫 실험','경력 전용 공고의 작성 가이드 효과 검증'),('함께 볼 지표','복수 지원 확보, 지원 품질, 작성 중 이탈')]):
        yy=159+i*100;p.txt(48,yy,h,22,SAGE,True);p.block(250,yy,b,662,19,WHITE,maxh=60);p.line(48,yy+75,912,yy+75,'#527765')
    p.footer(18,18,'채용 플랫폼  /  팀 최종 발표 공개용 재구성',dark=True)
    save(d,'team-presentation.pdf')

# A4 technical report, 5 pages.
def report():
    d=docnew('채용 플랫폼 첫 지원 확보 - 분석보고서')
    def base(n,title,sub):
        p=Page(d,A4);p.txt(36,24,'방세민  /  DATA ANALYTICS CASE REPORT',9,GREEN,True);p.txt(559,24,f'{n:02d} / 05',9,MUTED,align='right')
        p.line(36,43,559,43,RULE)
        p.block(36,58,title,523,27,INK,True,lh=1.35,maxh=80)
        p.block(36,100,sub,523,12,MUTED,lh=1.4,maxh=38)
        p.line(36,806,559,806,RULE);p.txt(36,814,'채용 플랫폼의 첫 지원 확보 문제 진단',9,MUTED)
        return p
    def para(p,y,h,b,w=523,x=36,sz=12):
        p.txt(x,y,h,15,GREEN,True,w=w);return p.block(x,y+26,b,w,sz,INK,lh=1.55)
    p=base(1,'첫 지원 확보 문제 진단','공고별 관찰 기간을 통일하고 개선 우선순위를 선정한 팀 프로젝트')
    p.rect(36,140,523,172,FOREST);p.label(52,153,'분석 질문',SAGE)
    p.block(52,181,'어떤 공고부터 개선해야\n첫 지원 확보를 늘릴 수 있을까?',491,25,WHITE,True,lh=1.4,maxh=82)
    p.block(52,265,'직군별 규모를 우선 기준으로 정하고, SW 개발 안에서 경력조건을 비교했습니다.',491,13,MINT,maxh=42)
    para(p,334,'개인 담당','공고별 30일 코호트와 고유 지원자 기준을 설계했습니다. 직군별 미확보 규모·비율 비교, 경력조건 분석, KECO 매핑과 공공통계 검토를 수행했습니다.')
    p.line(36,432,559,432,RULE)
    para(p,444,'공동 작업','공통 전처리 및 품질 점검, 결과 통합, 발표 구성에 참여했습니다. 조회·북마크·공고 조건 검정과 공고 유형 분류는 팀원의 결과로 구분합니다.')
    p.line(36,542,559,542,RULE)
    para(p,554,'데이터 보호','부트캠프에서 제공한 실제 기업의 마스킹된 데이터로 분석했습니다. 기업 식별 정보, 내부 지표, 원본 화면 및 데이터는 공개하지 않습니다. 아래 수치 예제는 별도로 생성한 독립 합성 데이터입니다.')
    p.rect(36,686,523,85,MINT);p.txt(49,698,'핵심 판단',14,INK,True);p.block(49,724,'조회-지원 경로를 안정적으로 연결할 수 없어 공고 단위 첫 지원 확보 여부로 질문을 전환했습니다.',497,12,INK,maxh=43)
    p=base(2,'관측 단위와 지표 정의','공고 등록 시각부터 30일을 관찰하고, 지원 없는 공고도 분모에 남김')
    p.rect(36,140,523,136,WHITE);timeline(p,40,210,515,small=True)
    y=292
    for h,b in [
        ('관찰 대상','등록 시각 + 30일이 관측 종료 이하인 공고를 대상으로 설정했습니다. 실제 분석에서는 마지막 지원 기록 시각을 관측 종료의 대리값으로 사용했습니다.'),
        ('유효 지원','등록 시각 이상, 정확히 30일 뒤 미만의 지원을 포함합니다. 동일 시간대로 맞춘 뒤 공고 키가 유일한지 확인했습니다.'),
        ('공고별 집계','지원 행 수와 고유 지원자 수는 다릅니다. 공고 목록에 왼쪽 조인해 무지원 공고의 고유 지원자를 0으로 채웠습니다.')]:
        y=para(p,y,h,b)+12
    p.rect(36,y,523,40,FOREST);p.txt(49,y+11,'지표',12,WHITE,True);p.txt(267,y+11,'분모',12,WHITE,True);p.txt(543,y+11,'분자',12,WHITE,True,'right')
    for i,(a,b,c) in enumerate([('첫 지원 확보율','전체 적격 공고','1명 이상'),('조건부 복수 확보율','첫 지원 확보 공고','2명 이상'),('전체 복수 확보율','전체 적격 공고','2명 이상')]):
        yy=y+40+40*i;p.rect(36,yy,523,40,WHITE if i%2==0 else LIGHT);p.txt(49,yy+12,a,12,INK,True);p.txt(267,yy+12,b,11,MUTED);p.txt(543,yy+12,c,12,INK,True,'right')
    p.block(36,y+167,'실제 노출 시간과 조기 마감 여부는 미확인입니다. 지원 기록이 없는 공고를 실제 채용 실패로 해석하지 않습니다.',523,11,MUTED,maxh=max(32,788-(y+167)))
    p=base(3,'개선 우선순위의 근거','실제 프로젝트는 정성적 판단만 표시하고, 수치 비교는 독립 합성 예제로 재현')
    p.label(36,141,'가상 직군 비교 / 합성 데이터')
    p.rect(36,161,523,226,WHITE);rank_chart(p,48,176,499,180)
    p.rect(36,400,523,89,FOREST);p.txt(50,411,'실제 프로젝트 판단: SW 개발 우선 검토',16,WHITE,True)
    p.block(50,442,'미확보 규모가 가장 컸습니다. 미확보 비율이 높은 하드웨어 개발 등은 분모를 고려해 별도 진단 대상으로 남겼습니다.',495,12,MINT,maxh=43)
    para(p,510,'경력조건별 비교','SW 개발 직군에서 두 해의 동일한 달 범위를 비교했습니다. 경력 전용 공고의 첫 지원 확보율이 두 해 모두 낮았습니다. 공고 구성과 노출 차이는 남습니다. 원본에서는 제외된 반복이 없어 지표별 재계산 결과와 기존 구간이 일치했습니다.')
    p.line(36,626,559,626,RULE)
    para(p,640,'외부 통계로 시장 맥락 확인','KECO 직종 분류를 매핑한 뒤 연간 신규 구인인원 합계를 연간 신규 구직신청 건수 합계로 나눴습니다. 플랫폼의 공고와 공공통계는 모집단과 분모가 달라 인과 근거로 사용하지 않았습니다.')
    p=base(4,'공개 코드의 재현성과 검증','아래 공고와 지원 기록은 모두 실제 플랫폼과 무관한 합성 예제')
    metric_tiles(p,36,141,523,90,['19','18','16'],['가상 등록 공고','적격 공고','유효 지원 행'],[WHITE,FOREST,WHITE])
    p.rect(36,243,523,84,WHITE);p.txt(49,253,'공고별 고유 지원자 수',14,INK,True)
    x=49;ww=497
    for j,(n,c,v) in enumerate([(8,BLUSH,'0명 8건'),(6,MINT,'1명 6건'),(4,FOREST,'2명+ 4건')]):
        bw=ww*n/18;p.rect(x,282,bw,29,c);p.txt(x+bw/2,286,v,12,WHITE if j==2 else INK,True,'center');x+=bw
    p.txt(36,340,'개인 노트북 코드 발췌',15,GREEN,True)
    codebox(p,36,365,523,141,['base = registered[','    registered["time"] + pd.Timedelta(days=30) <= last_app','].copy()','per_job = within.groupby("job").agg(','    application_records_30d=("person", "size"),','    unique_applicants_30d=("person", "nunique"),','    first_application_at=("time_apply", "min")',')'],10)
    p.block(36,515,'유효 기록 16행은 공고-지원자 고유 조합 15개로 집계됩니다. 5개 자동화 테스트와 노트북 코드 셀 전체 실행을 검증했습니다.',523,11.5,INK,maxh=43)
    p.txt(36,561,'기업 재표집 코드 검토 / 독립 재계산',15,GREEN,True)
    p.rect(36,587,523,42,FOREST);p.txt(49,599,'첫 지원율 재표집',12,WHITE,True);p.txt(355,599,'기존',12,WHITE,True,'right');p.txt(546,599,'지표별 수정 조건',12,WHITE,True,'right')
    for i,(lab,a,b) in enumerate([('유효 반복 / 2,000회','1,389','1,985'),('제외 반복','611','15'),('95% 구간 (%p)','-80 ~ 0','-100 ~ 0')]):
        yy=629+32*i;p.rect(36,yy,523,32,WHITE if i%2==0 else LIGHT);p.txt(49,yy+8,lab,11,INK,True);p.txt(355,yy+8,a,11,MUTED,False,'right');p.txt(546,yy+8,b,11,GREEN,True,'right')
    p.block(36,735,'합성 예제에서 첫 지원율은 공고 수가 양수면 첫 지원이 없어도 유효합니다. 첫 지원 후 복수 확보율은 첫 지원이 필요합니다. 공개 노트북과 독립 재계산 결과가 일치했습니다.',523,10,MUTED,lh=1.45,maxh=60)
    p=base(5,'검증 한계와 후속 실험','팀의 제안이며 실제 서비스 개입, 매출 또는 성과 개선을 측정하지 않음')
    p.txt(36,142,'팀이 제안한 기업 단위 무작위 실험',17,GREEN,True)
    p.rect(36,173,523,166,WHITE);p.rect(49,220,132,56,MINT);p.txt(115,227,'대상 기업',15,INK,True,'center');p.txt(115,250,'무작위 배정',11,MUTED,False,'center')
    p.line(181,248,213,248,GREEN,1.5);p.line(213,209,213,285,GREEN,1.5);p.arrow(213,209,234,209);p.arrow(213,285,234,285)
    p.rect(238,185,307,49,LIGHT);p.txt(250,193,'대조군: 기존 공고 작성 방식',13,INK,True)
    p.rect(238,260,307,49,MINT);p.txt(250,268,'실험군: 구체적인 공고 작성 가이드',13,INK,True)
    p.txt(49,315,'같은 기업의 공고는 동일 실험군에 포함',11,MUTED)
    p.rect(36,354,523,85,FOREST);p.txt(49,365,'핵심 평가 지표',13,SAGE,True);p.txt(49,392,'30일 첫 지원 확보율',22,WHITE,True)
    y=458
    for h,b in [
        ('함께 확인할 지표','복수 지원 확보율, 지원 품질, 조기 마감, 공고 작성 중 이탈을 함께 측정합니다. 기업별 공고 수의 차이 및 기업 내 상관을 고려합니다.'),
        ('팀 분석의 해석 범위','조회 기록별 평균 차이는 전체 표본에서 유의하지 않았습니다. 최다 지원자 한 명을 제외하면 방향이 반전되고 유의했습니다. 모집기간 밖 지원이 포함된 비교는 탐색으로 제한합니다.'),
        ('추가 계측','공고 키를 노출·조회·지원 이벤트에 일관되게 기록하고 게시·마감 시각과 수집 종료를 명시합니다. 실제 노출이 확인된 공고만 초기 개입 후보로 검토합니다.')]:
        y=para(p,y,h,b)+16
    p.block(36,773,'출처: 공개 저장소 Recruitment-Platform-Analytics의 README, 분석 노트북과 팀 발표 재구성본 (9e719ef).',523,9,MUTED,lh=1.35,maxh=29)
    p.p.insert_link({'kind':fitz.LINK_URI,'from':fitz.Rect(36,772,559,798),'uri':'https://github.com/seminBANGBANG/Recruitment-Platform-Analytics'})
    save(d,'analysis-report.pdf')
if __name__=='__main__':
    personal();team();report()
