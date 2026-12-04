"""Connected circuit hypothesis. All colored wiring is explicitly speculative."""
from pathlib import Path
import json, math
from reportlab.graphics.shapes import Drawing,Rect,Line,Circle,String,PolyLine
from reportlab.graphics import renderPDF,renderSVG
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor,white
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.lib.utils import simpleSplit

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output'/'connected-hypothesis'
OUT.mkdir(parents=True,exist_ok=True)
W,H=1191,842
INK=HexColor('#172c3b'); GRAY=HexColor('#526574'); EDGE=HexColor('#ccd7df')
GUESS=HexColor('#ad6100'); LOW=HexColor('#8b4599'); PALE=HexColor('#f8fafc')
d=None; sheet=0; boxes=[]; refs=set()

def txt(x,y,s,size=11,color=INK,bold=False,anchor='start'):
    font='Helvetica-Bold' if bold else 'Helvetica'
    width=stringWidth(s,font,size)
    left=x if anchor=='start' else x-width if anchor=='end' else x-width/2
    assert left>=0 and left+width<=W,(s,left,width)
    boxes.append((sheet,left,y-size,width,size,s))
    d.add(String(x,H-y,s,fontName=font,fontSize=size,fillColor=color,textAnchor=anchor))
def rect(x,y,w,h,fill=None,stroke=INK,dash=None):
    d.add(Rect(x,H-y-h,w,h,fillColor=fill,strokeColor=stroke,strokeWidth=1,strokeDashArray=dash))
def ln(x1,y1,x2,y2,color=INK,dash=None,width=1.2):
    d.add(Line(x1,H-y1,x2,H-y2,strokeColor=color,strokeWidth=width,strokeDashArray=dash))
def wire(*points,low=False):
    for a,b in zip(points,points[1:]):ln(*a,*b,LOW if low else GUESS,[2,3] if low else [6,3],1.6)
def dot(x,y,low=False):d.add(Circle(x,H-y,2.7,fillColor=LOW if low else GUESS,strokeColor=None))
def openpin(x,y):d.add(Circle(x,H-y,3,fillColor=white,strokeColor=LOW))
def ground(x,y,low=False,left=False):
    c=LOW if low else GUESS
    wire((x,y-10),(x,y),low=low)
    for dy,r in [(0,10),(4,6),(8,2)]:ln(x-r,y+dy,x+r,y+dy,c)
    txt(x-15 if left else x+15,y+5,'GND?',8,c,False,'end' if left else 'start')
def net(x,y,label,anchor='start',low=False):txt(x,y,label+'?',9,LOW if low else GUESS,True,anchor)
def textlines(x,y,ss,size=10,step=16,color=GRAY):
    for i,s in enumerate(ss):txt(x,y+i*step,s,size,color)
def wrap(x,y,s,w,size=10,step=15,color=GRAY):
    ss=simpleSplit(s,'Helvetica',size,w);textlines(x,y,ss,size,step,color)
def panel(x,y,w,h,title,sub):
    rect(x,y,w,h,PALE,EDGE)
    txt(x+12,y+22,title,14,INK,True)
    txt(x+12,y+40,sub,9,GRAY)
def resistor(x,y,ref,value,vertical=False,dnp=False,low=False):
    refs.add(ref);c=LOW if low else INK
    if vertical:
        ln(x,y-24,x,y-14,c);ln(x,y+14,x,y+24,c)
        rect(x-6,y-14,12,28,white,c,[3,2] if dnp else None)
        txt(x+12,y-2,ref,10,c,True);txt(x+12,y+12,value,9,c)
    else:
        ln(x-30,y,x-20,y,c);ln(x+20,y,x+30,y,c)
        rect(x-20,y-6,40,12,white,c,[3,2] if dnp else None)
        txt(x,y-13,ref+'  '+value,9,c,True,'middle')
    if dnp:ln(x-16,y-14,x+16,y+14,LOW)
def cap(x,y,ref,low=False,left=False):
    refs.add(ref);c=LOW if low else INK
    ln(x,y-22,x,y-4,c);ln(x,y+4,x,y+22,c)
    ln(x-11,y-4,x+11,y-4,c);ln(x-11,y+4,x+11,y+4,c)
    tx=x-16 if left else x+16; anchor='end' if left else 'start'
    txt(tx,y-2,ref,10,INK,True,anchor);txt(tx,y+12,'value ?',8,GRAY,False,anchor)
def coil(x,y,ref,vertical=False):
    refs.add(ref);pts=[]
    for k in range(4):
        for j in range(13):
            a=math.pi-j*math.pi/12
            dx=-18+k*12+6*math.cos(a);dy=-7*math.sin(a)
            px,py=(x-dy,y+dx) if vertical else (x+dx,y+dy)
            pts.extend([px,H-py])
    d.add(PolyLine(pts,strokeColor=INK,fillColor=None,strokeWidth=1.3))
    if vertical:
        txt(x+15,y,ref,10,INK,True);txt(x+15,y+14,'value ?',8,GRAY)
    else:
        txt(x,y+20 if ref=='L1' else y-20,ref,11,INK,True,'middle')
def base(n,title,sub):
    global d,sheet
    sheet=n;d=Drawing(W,H);rect(0,0,W,H,white,white)
    txt(28,34,'PIXMOB / CONNECTED CIRCUIT HYPOTHESIS',22,INK,True)
    txt(28,58,title,15,GUESS)
    txt(28,79,sub,10,GRAY)
    txt(1163,32,f'{n} / 2   REV H1',11,GUESS,True,'end')
def finish():
    ln(28,754,1163,754,EDGE)
    ln(28,777,73,777,GUESS,[6,3],1.6);txt(81,781,'AMBER DASHED: proposed wiring / not measured',10,GUESS)
    ln(460,777,505,777,LOW,[2,3],1.6);txt(513,781,'PURPLE DOTTED: weak or illustrative assignment',10,LOW)
    txt(28,804,'Matching net labels connect across sheets IN THIS HYPOTHESIS ONLY. Dots join; crossings without dots do not.',11,INK,True)
    txt(28,823,'Tourmaline V0.5.0 | 2026-11-28 | Logical pin roles shown; no claim of physical pin numbers. See HYPOTHESIS_NOTES.md.',9,GRAY)
    return d

def page1():
    base(1,'Power + receiver + controller + factory pads',
         'This is a connected electrical proposal, not a verified netlist. Every colored wire is a guess; all component values remain as observed.')
    panel(28,96,430,332,'Power conversion [H01-H02]','U1 terminal roles and internal rectification are guesses.')
    # Battery: conventional equivalent, documented two-cell series relationship.
    txt(61,150,'2 x AAA',11,INK,True)
    ln(74,160,74,180)
    for yy in (187,242):
        ln(59,yy,89,yy);ln(65,yy+10,83,yy+10)
    ln(74,197,74,242);ln(74,252,74,292)
    txt(53,174,'+',12);txt(54,279,'-',12)
    wire((74,292),(74,318));ground(74,328)
    wire((74,160),(180,160));dot(125,160)
    net(120,150,'VBAT')
    coil(204,160,'L1');wire((228,160),(244,160),(244,230),(265,230))
    txt(204,195,'150 / 15 uH candidate',8,GRAY,False,'middle')
    wire((125,160),(125,213));cap(125,235,'C1');wire((125,257),(125,318));ground(125,328)
    rect(265,203,140,85,white,INK);refs.add('U1')
    txt(335,224,'U1  W8XU',12,INK,True,'middle')
    txt(273,243,'LX?',9,GUESS);txt(397,243,'OUT?',9,GUESS,False,'end')
    txt(335,263,'power IC?',10,GRAY,False,'middle');txt(335,280,'GND?',9,GUESS,False,'middle')
    wire((335,288),(335,318));ground(335,328)
    wire((405,230),(430,230),(430,278));dot(430,230)
    net(442,193,'VBOOST',anchor='end');wire((430,198),(430,230))
    cap(430,300,'C2',left=True);wire((430,322),(430,340));ground(430,350,left=True)
    # Keep labels within panel: capacitor C2 uses compact relocated name.
    textlines(48,371,['H01: VBAT -> L1 -> U1.LX; U1.OUT -> boosted rail.',
                       'H02: shown VBOOST feeds logic + LEDs. Raw-battery',
                       'logic supply or another switched rail is also possible.'],10,17)

    panel(475,96,310,332,'Controller [H02-H04]','Eight logical roles; assignment to U2 pads unknown.')
    refs.add('U2');rect(551,174,171,181,white,INK)
    txt(636,157,'U2 / UNMARKED',13,INK,True,'middle')
    left=[('VDD?',205),('RX?',245),('PROG_DATA?',285),('GND?',325)]
    right=[('PWM_R?',205),('PWM_G?',245),('PWM_B?',285),('SCL / RX_EN?',325)]
    for label,y in left:txt(560,y+4,label,9,GUESS)
    for label,y in right:txt(714,y+4,label,9,GUESS,False,'end')
    for y,label in [(205,'VBOOST'),(245,'RX_DATA'),(285,'PROG_DATA')]:
        wire((515,y),(551,y));net(515,y-9,label)
    wire((551,325),(510,325),(510,345));ground(510,355)
    for y,label in [(205,'PWM_R'),(245,'PWM_G'),(285,'PWM_B'),(325,'RX_PWR_SCL')]:
        wire((722,y),(764,y));net(764,y-9,label,anchor='end')
    textlines(490,381,['H03: SCL and receiver-power control share one GPIO.',
                       'A different enable/power path remains possible.'],9,16)

    panel(803,96,360,332,'Factory / optional switch [H10]','Printed pad names used; physical pad-to-label mapping unverified.')
    for i,(label,dest) in enumerate([('3V6','VBOOST'),('SDA','PROG_DATA'),('SCL','RX_PWR_SCL'),('GND','GND')]):
        y=157+i*33
        openpin(835,y);txt(847,y-7,label,10,INK,True)
        wire((838,y),(1129,y),low=True);net(1129,y-6,dest,anchor='end',low=True)
    # Optional branch remains open because R10 is absent.
    net(824,287,'PROG_DATA',low=True);wire((835,294),(835,317),(902,317),low=True)
    resistor(932,317,'R10','NOT FITTED',dnp=True,low=True)
    wire((962,317),(1058,317),low=True);openpin(1058,317)
    openpin(1058,344);wire((1058,347),(1058,365),low=True);ground(1058,375,True)
    txt(1073,334,'SW1',11,INK,True);refs.add('SW1')
    textlines(819,399,['Two contacts only; no switch mechanism fitted in photos.'],9,16)

    panel(28,446,775,300,'Receiver and RF matching [H03, H06-H09]','Example matching network; all L/C values and routing unverified.')
    # Antenna and matching: shunt L2/C4, series L3, shunt C5, receiver input.
    ln(58,518,82,518,GUESS);ln(58,518,70,532,GUESS);ln(82,518,70,532,GUESS)
    txt(44,506,'ANT?',10,GUESS,True)
    wire((70,532),(70,550),(276,550));coil(300,550,'L3');wire((324,550),(450,550))
    for x in (124,211,370):dot(x,550)
    wire((124,550),(124,566));coil(124,590,'L2',True);wire((124,614),(124,631));ground(124,641)
    for x,ref in [(211,'C4'),(370,'C5')]:
        wire((x,550),(x,568));cap(x,590,ref);wire((x,612),(x,631));ground(x,641)
    refs.add('U3');rect(450,513,181,197,white,INK)
    txt(540,536,'U3 / receiver?',12,INK,True,'middle')
    txt(459,554,'RFIN?',9,GUESS);txt(459,614,'GND?',9,GUESS)
    txt(540,579,'004',10,INK,False,'middle');txt(540,595,'2344dQ1095',10,INK,False,'middle')
    txt(540,691,'CMT2210LH candidate',9,GRAY,False,'middle')
    wire((450,610),(420,610),(420,631));ground(420,641)
    for x,label in [(482,'VDD5V?'),(586,'VDDL?')]:
        wire((x,513),(x,490));txt(x,507,label,8,GUESS,False,'middle')
    wire((482,490),(586,490));net(586,480,'RX_PWR_SCL',anchor='end');dot(482,490);dot(586,490)
    for label,y in [('DATA?',550),('CSB?',590),('SCL?',630),('XOSC?',670)]:txt(623,y+4,label,9,GUESS,False,'end')
    wire((631,550),(675,550),low=True);resistor(705,550,'R9','4.7k',low=True)
    wire((735,550),(782,550),low=True);net(782,539,'RX_DATA',anchor='end',low=True)
    wire((631,590),(675,590),low=True);resistor(705,590,'R8','15k',low=True)
    wire((735,590),(782,590),low=True);net(782,611,'RX_PWR_SCL',anchor='end',low=True)
    wire((631,630),(660,630),low=True);openpin(660,630);txt(673,634,'role / connection ?',9,LOW)
    refs.add('Y1');wire((631,670),(686,670));ln(686,657,686,683,GUESS)
    rect(693,659,15,22,white,GUESS);ln(715,657,715,683,GUESS)
    wire((715,670),(758,670),(758,693));ground(758,703)
    txt(700,653,'Y1  26.1522 MHz',9,INK,True,'middle')
    # Three candidate supply decouplers; net label bridges back to U3 supply.
    net(49,666,'RX_PWR_SCL');wire((70,673),(320,673))
    for x,ref in [(70,'C6'),(195,'C7'),(320,'C8')]:
        dot(x,673);wire((x,673),(x,678));cap(x,700,ref);ground(x,732)

    panel(820,446,343,291,'How to read this proposal','H01-H10 refer to the accompanying hypothesis ledger.')
    textlines(835,507,['Amber: plausible circuit structure, still unverified.',
                       'Purple: component-role assignment has weak support.',
                       'U3 supply pins are named, not numbered: the source',
                       'datasheet conflicts on VDDL / VDD5V numbering.',
                       'R9 in DATA and R8 on CSB are illustrative placements.',
                       'RF matching L/C order may be substantially different.',
                       'C3 logic decoupling is shown on sheet 2.',
                       'Solid black component symbols establish part type',
                       'or existence only, not their proposed terminal roles.',
                       'Do not use guessed pins as hookup instructions.'],10,20)
    return finish()

def led_diode(x,y,label):
    # Diode triangle points from upper anode toward lower cathode bar.
    ln(x,y-27,x,y-10,GUESS)
    d.add(PolyLine([x-9,H-(y-10),x+9,H-(y-10),x,H-(y+7),x-9,H-(y-10)],
                   strokeColor=GUESS,fillColor=None,strokeWidth=1.2))
    ln(x-10,y+8,x+10,y+8,GUESS);ln(x,y+8,x,y+27,GUESS)
    for dx in (14,22):
        ln(x+dx,y-4,x+dx+7,y-13,GUESS)
        ln(x+dx+3,y-12,x+dx+7,y-13,GUESS);ln(x+dx+7,y-9,x+dx+7,y-13,GUESS)
    txt(x-15,y+4,label,9,GUESS,True,'end')

def mos(x,y,ref):
    refs.add(ref)
    # Candidate N-channel MOSFET: gate separated from channel; body tied to source.
    ln(x-33,y-16,x-33,y+16,GUESS)
    ln(x-23,y-21,x-23,y+21,GUESS)
    ln(x,y-35,x,y-21,GUESS);ln(x,y-21,x-23,y-21,GUESS)
    ln(x-23,y+21,x,y+21,GUESS);ln(x,y+21,x,y+35,GUESS)
    ln(x-7,y,x-23,y,GUESS);ln(x-7,y,x-7,y+21,GUESS)
    ln(x-17,y-4,x-23,y,GUESS);ln(x-17,y+4,x-23,y,GUESS)
    txt(x+15,y-8,ref,13,INK,True);txt(x+15,y+9,'7002 / N-MOS?',10,GUESS)
    txt(x+6,y-28,'D?',8,GUESS);txt(x+6,y+35,'S?',8,GUESS);txt(x-48,y-7,'G?',8,GUESS)

def page2():
    base(2,'Four RGB packages + proposed shared low-side drivers',
         'H04-H05: all color, resistor-branch and G/S/D assignments are hypotheses. Logical LED.R/G/B labels are not physical pad numbers.')
    panel(28,96,1135,304,'Proposed LED topology [H04-H05]','Four parallel color branches; individual 56 ohm resistors on red; common resistors on green and blue. This is one possible allocation.')
    net(50,155,'VBOOST');wire((62,165),(1137,165))
    for i in range(4):
        ox=53+i*281;ref='LED'+str(i+1);refs.add(ref)
        rect(ox,280,250,73,None,EDGE,[3,3]);txt(ox+142,273,ref,12,INK,True)
        for j,(color,bus) in enumerate([('R','R_BUS'),('G','G_BANK_K'),('B','B_BANK_K')]):
            x=ox+40+j*80;dot(x,165)
            if j==0:
                wire((x,165),(x,231));resistor(x,255,'R'+str(i+1),'56 ohm',True,low=True)
                wire((x,279),(x,283),low=True)
            else:wire((x,165),(x,283))
            led_diode(x,310,color)
            wire((x,337),(x,355));net(x,383,bus,anchor='middle')
        # Distinguish package drawing boundary from resistor ownership.
    txt(40,416,'Resistors R1-R4 are external components drawn alongside their hypothetical LED branches, not inside the LED packages.',10,GRAY)

    for i,(ref,drain,pwm,pull) in enumerate([('Q1','R_BUS','PWM_R','R7'),('Q2','G_BANK_K','PWM_G','R11'),('Q3','B_BANK_K','PWM_B','R12')]):
        ox=28+i*381;x=ox+220;y=601
        panel(ox,437,363,300,ref+' / proposed '+['red','green','blue'][i]+' sink','Color assignment is illustrative; 7002 suggests an N-MOSFET.')
        net(x,507,drain,anchor='middle')
        if i:
            wire((x,513),(x,515),low=True)
            resistor(x,539,'R'+str(4+i),['','9.10 ohm','12 ohm'][i],True,low=True)
            wire((x,563),(x,y-35),low=True)
        else:wire((x,513),(x,y-35))
        mos(x,y,ref)
        wire((x,y+35),(x,696));ground(x,706)
        net(ox+20,582,pwm)
        wire((ox+24,y),(x-33,y));dot(ox+100,y)
        wire((ox+100,y),(ox+100,626),low=True)
        resistor(ox+100,650,pull,'100 kohm',True,low=True)
        wire((ox+100,674),(ox+100,696),low=True);ground(ox+100,706,True)
    # C3 belongs to logic supply rather than an LED branch; small detached net-labeled inset.
    rect(850,112,292,49,white,EDGE)
    refs.add('C3');txt(865,129,'C3  value ?  [H02]',10,INK,True)
    net(865,150,'VBOOST');wire((932,145),(973,145))
    ln(973,135,973,155);ln(981,135,981,155)
    wire((981,145),(1046,145));net(1054,150,'GND')
    return finish()

def main():
    pages=[page1(),page2()]
    c=canvas.Canvas(str(OUT/'tourmaline-connected-hypothesis.pdf'),pagesize=(W,H))
    c.setTitle('PixMob Tourmaline - connected circuit hypothesis H1')
    for i,p in enumerate(pages,1):
        renderPDF.draw(p,c,0,0);c.showPage()
        renderSVG.drawToFile(p,str(OUT/f'connected-{i}.svg'))
    c.save()
    expected={f'{p}{i}' for p,n in [('U',3),('Q',3),('LED',4),('R',12),('C',8),('L',3)] for i in range(1,n+1)}|{'Y1','SW1'}
    assert refs==expected,(refs-expected,expected-refs)
    (OUT/'text-layout.json').write_text(json.dumps(boxes,indent=2)+'\n',encoding='utf-8')
    print('Built 2 connected hypothesis sheets; all 35 PCB references present.')

if __name__=='__main__':main()
