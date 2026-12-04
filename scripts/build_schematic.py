"""Build the evidence-limited Tourmaline schematic as PDF, SVG and terminal JSON.

Run: python scripts/build_schematic.py
Requires reportlab. The drawings deliberately contain no invented board nets.
"""
from pathlib import Path
import json
from reportlab.graphics.shapes import Drawing, Rect, Line, Circle, String, PolyLine
from reportlab.graphics import renderPDF, renderSVG
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, white
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output' / 'schematic'
OUT.mkdir(parents=True, exist_ok=True)
W, H = 1191, 842  # approximately A3 landscape, points
INK = HexColor('#182b3a')
BLUE = HexColor('#146b83')
AMBER = HexColor('#9a5700')
PALE = HexColor('#fff6e7')
GRAY = HexColor('#526574')
BORDER = HexColor('#c5d2dc')
PANEL = HexColor('#f7fafc')
parts = {}
text_boxes = []
d = None
sheet = 0


def text(x, y, value, size=11, color=INK, bold=False, anchor='start'):
    font = 'Helvetica-Bold' if bold else 'Helvetica'
    width = stringWidth(value, font, size)
    left = x if anchor == 'start' else x-width if anchor == 'end' else x-width/2
    assert left >= 0 and left+width <= W, (sheet, value, left, width)
    assert 0 < y < H, (sheet, value, y)
    text_boxes.append((sheet, left, y-size, width, size, value))
    d.add(String(x, H-y, value, fontName=font, fontSize=size,
                 fillColor=color, textAnchor=anchor))


def lines(x, y, values, size=11, leading=16, color=GRAY):
    for i, value in enumerate(values):
        text(x, y+i*leading, value, size, color)


def wrap(x, y, value, width, size=11, leading=16, color=GRAY):
    values = simpleSplit(value, 'Helvetica', size, width)
    lines(x, y, values, size, leading, color)
    return y+len(values)*leading


def rect(x, y, w, h, fill=None, stroke=BORDER, radius=0, dash=None):
    d.add(Rect(x, H-y-h, w, h, fillColor=fill, strokeColor=stroke,
               strokeWidth=1, rx=radius, ry=radius, strokeDashArray=dash))


def line(x1, y1, x2, y2, color=INK, width=1.3, dash=None):
    d.add(Line(x1, H-y1, x2, H-y2, strokeColor=color,
               strokeWidth=width, strokeDashArray=dash))


def circle(x, y, r, fill=white, stroke=INK):
    d.add(Circle(x, H-y, r, fillColor=fill, strokeColor=stroke, strokeWidth=1.2))


def unknown(x, y):
    rect(x-6, y-6, 12, 12, PALE, AMBER)
    text(x, y+3.5, '?', 10, AMBER, True, 'middle')


def register(ref, value, pins, evidence, kind, note=''):
    assert ref not in parts, ref
    parts[ref] = dict(reference=ref, sheet=sheet, value=value, kind=kind,
                      evidence=evidence, note=note,
                      terminals=[dict(id=ref+'.'+p, net=None, status='UNKNOWN') for p in pins])


def panel(x, y, w, h, title, subtitle=None):
    rect(x, y, w, h, PANEL, BORDER, 5)
    text(x+14, y+23, title, 14, BLUE, True)
    if subtitle:
        text(x+14, y+41, subtitle, 9, GRAY)


def start(number, title, subtitle):
    global d, sheet
    sheet = number
    d = Drawing(W, H)
    rect(0, 0, W, H, white, white)
    rect(0, 0, 12, H, BLUE, BLUE)
    text(28, 34, 'PIXMOB / TOURMALINE V0.5.0', 23, INK, True)
    text(28, 57, title, 16, BLUE)
    text(28, 77, subtitle, 10, GRAY)
    text(W-28, 33, f'SHEET {number} / 3', 12, BLUE, True, 'end')
    text(W-28, 53, 'REV A  |  2026-11-28', 10, GRAY, False, 'end')


def finish():
    line(28, 754, W-28, 754, BORDER, 1)
    unknown(37, 775)
    text(51, 779, 'Unresolved terminal; not NC and not a shared net name.', 10, AMBER)
    line(439, 775, 475, 775, BLUE, 1.5, [5, 4])
    text(484, 779, 'Dashed arrows = functional hypothesis, not electrical wiring.', 10, BLUE)
    text(28, 801, 'Partial reverse-engineered reconstruction - unresolved connections marked', 12, INK, True)
    text(28, 820, 'Sources: SCHEMATIC_PREPARATION.md + photos P11-P39 + owner observations. Values decoded from markings, not measured.', 9, GRAY)
    text(W-28, 820, 'W-4-RGB-009A-AA-1-1', 9, GRAY, False, 'end')
    return d


def passive(ref, x, y, kind, value, marking, evidence, pins=('LEFT', 'RIGHT'), note='', span=58):
    register(ref, value, pins, evidence, kind, note)
    text(x, y-35, ref, 13, INK, True, 'middle')
    text(x, y-19, value, 11, AMBER if '?' in value or 'UNKNOWN' in value else INK, False, 'middle')
    line(x-span+7, y, x-24, y)
    line(x+24, y, x+span-7, y)
    if kind == 'resistor':
        rect(x-24, y-7, 48, 14, white, INK)
    elif kind == 'capacitor':
        line(x-24, y, x-4, y)
        line(x+4, y, x+24, y)
        line(x-4, y-13, x-4, y+13)
        line(x+4, y-13, x+4, y+13)
    elif kind == 'inductor':
        # Series semicircles approximate an inductor symbol without implying topology.
        import math
        pts = []
        for k in range(4):
            for step in range(13):
                a = math.pi-step*math.pi/12
                pts.extend([x-18+k*12+6*math.cos(a), H-(y-8*math.sin(a))])
        d.add(PolyLine(pts, strokeColor=INK, fillColor=None, strokeWidth=1.3))
    elif kind == 'not_fitted':
        rect(x-24, y-7, 48, 14, None, GRAY, dash=[3, 3])
        line(x-24, y-12, x+24, y+12, AMBER)
    unknown(x-span, y)
    unknown(x+span, y)
    text(x-span, y+20, pins[0], 7.5, GRAY, False, 'middle')
    text(x+span, y+20, pins[1], 7.5, GRAY, False, 'middle')
    text(x, y+36, marking, 9, GRAY, False, 'middle')


def block_lr(ref, x, y, w, h, left, right, inner, value, evidence, kind, stub=23):
    register(ref, value, left+right, evidence, kind)
    rect(x, y, w, h, white, INK)
    for pinlist, isleft in ((left, True), (right, False)):
        for i, label in enumerate(pinlist):
            py = y+h/2 if len(pinlist)==1 else y+25+i*(h-50)/(len(pinlist)-1)
            px = x if isleft else x+w
            ex = px-stub if isleft else px+stub
            line(px, py, ex, py)
            unknown(ex, py)
            text(px+8 if isleft else px-8, py+3, label, 8.5,
                 GRAY, False, 'start' if isleft else 'end')
    for i, value in enumerate(inner):
        text(x+w/2, y+h/2-7+15*i, value, 11, INK, i==0, 'middle')


def flowbox(x, y, w, label, second):
    rect(x, y, w, 53, white, BLUE, 4)
    text(x+w/2, y+21, label, 12, BLUE, True, 'middle')
    text(x+w/2, y+39, second, 9, GRAY, False, 'middle')


def arrow(x1, y, x2):
    line(x1, y, x2, y, BLUE, 1.5, [5,4])
    line(x2-6, y-4, x2, y, BLUE)
    line(x2-6, y+4, x2, y, BLUE)


def page_one():
    start(1, 'Power, controller and factory interfaces',
          'Physical terminal labels follow photo P11 unless another photo is named. Functional relationships are shown separately.')
    panel(28, 94, 1135, 133, 'Functional overview', 'Hypothesis only: no pin-to-pin connections are asserted by these arrows.')
    xs = [47, 225, 403, 581, 759, 937]
    labels = [('Antenna', 'folded flex conductors'), ('RF passives', 'L2/L3 + C4-C8 area'),
              ('U3', 'OOK receiver candidate'), ('U2', 'unmarked controller'),
              ('Q1 / Q2 / Q3', 'probable RGB switching'), ('LED1-LED4', 'four RGB-style packages')]
    for i,(label,second) in enumerate(labels):
        flowbox(xs[i], 153, 157 if i<5 else 207, label, second)
        if i<5: arrow(xs[i]+160, 179, xs[i+1]-5)

    panel(28, 243, 390, 493, '01  Battery and probable conversion', 'U1/L1/C1-C3 endpoints and rail destinations are untraced.')
    text(48, 310, 'Battery assembly: two AAA cells in series', 12, INK, True)
    # Battery equivalent; physical pack-to-board contact mapping remains unresolved.
    line(72, 341, 126, 341)
    for center in (132, 212):
        line(center-5, 327, center-5, 355)
        line(center+5, 333, center+5, 349)
    line(137, 341, 207, 341)
    line(217, 341, 275, 341)
    circle(72,341,3); circle(275,341,3)
    text(63, 324, '+', 12); text(274, 324, '-', 12)
    text(302, 339, '3 V nominal', 11)
    text(302, 354, 'pack only', 9, GRAY)
    register('BATTERY_ASSEMBLY', '2 x 1.5 V LR03 series', ['PACK_PLUS','PACK_MINUS'],
             ['README battery assembly','P01','P07','P10'], 'assembly',
             'Drawing alias; physical board-contact mapping unknown. Cell series relation documented.')
    lines(48, 381, ['Board contacts: UPPER ? / LOWER ? in P11.',
                    'VBAT+ is printed; confirm contact polarity and GND.'], 10, 15)
    for alias in ['BAT_CONTACT_UPPER','BAT_CONTACT_LOWER']:
        register(alias,'battery board contact',['CONTACT'],['P11'],'contact_alias',
                 'Physical contact shown textually as UPPER or LOWER; polarity and net unknown.')

    register('U1','W8XU + logo; probable power IC', ['TOP_LEFT','TOP_RIGHT','BOTTOM'],
             ['owner 2026-11-28','P23','P30'], 'unidentified_ic')
    rect(135, 440, 175, 75, white, INK)
    for px, label in ((163,'TOP_LEFT'),(281,'TOP_RIGHT')):
        line(px,440,px,420); unknown(px,414)
        text(px,458,label,8,GRAY,False,'middle')
    text(222,481,'U1  /  W8XU',14,INK,True,'middle')
    text(222,499,'logo / identity unknown',10,GRAY,False,'middle')
    line(222,515,222,536); unknown(222,542)
    text(234,536,'BOTTOM',8,GRAY)
    passive('L1',222,598,'inductor','15 uH ?','mark: 150  |  P11/P30',['P11','P30'],note='Candidate value only; terminal positions require tracing.')
    for ref,x in [('C1',105),('C2',223),('C3',341)]:
        passive(ref,x,691,'capacitor','UNKNOWN','P23/P29/P30',['P23','P29','P30'],
                ('LEFT','RIGHT') if ref=='C1' else ('TOP','BOTTOM'),span=42)

    panel(434,243,331,493,'02  Controller','All eight terminal functions and destinations unresolved.')
    text(599,330,'U2',18,INK,True,'middle')
    block_lr('U2',493,351,212,186,['LEFT1','LEFT2','LEFT3','LEFT4'],
             ['RIGHT1','RIGHT2','RIGHT3','RIGHT4'],['UNMARKED','probable MCU'],
             'unmarked; probable MCU',['P11','P24','P25','P39','owner 2026-11-28'],'unidentified_ic')
    lines(454,570,['No assumed VCC, GND, GPIO or programming pins.',
                    'U2 has no marking (owner inspection).'],10,16)
    passive('R9',599,650,'resistor','4.7 kohm','mark: 472  |  P39',['P39'])
    text(454,718,'Adjacent placement does not establish an electrical net.',9,GRAY)

    panel(781,243,382,493,'03  Test pads and switch footprint','No fitted connector or verified programming pinout.')
    for i,label in enumerate(['PAD_A','PAD_B','PAD_C','PAD_D']):
        px=824+i*94
        rect(px-18,314,36,25,HexColor('#e8c28a'),INK)
        text(px,305,label,9,INK,True,'middle')
        line(px,339,px,354); unknown(px,360)
        register(label,'factory copper pad',['CONTACT'],['P11','P39'],'test_pad_alias')
    lines(801,395,['Nearby printed labels: 3V6 / SDA / SCL / GND.',
                   'Label-to-pad mapping and all destinations unknown.',
                   '3V6 is a label, not a recorded voltage.'],11,17)
    text(801,474,'SW1  /  contacts only',13,INK,True)
    circle(863,507,13); circle(983,507,8)
    line(863,520,863,535); unknown(863,541)
    line(983,515,983,535); unknown(983,541)
    text(863,567,'LARGE',9,GRAY,False,'middle')
    text(983,567,'SMALL',9,GRAY,False,'middle')
    text(801,592,'No dome or switch mechanism visible. P19/P20.',10,GRAY)
    register('SW1','footprint; mechanism absent',['LARGE','SMALL'],['P19','P20'],'contact_pair')
    passive('R10',972,659,'not_fitted','NOT FITTED','intended value UNKNOWN  |  P19/P20',
            ['P19','P20'],('P20_LEFT','P20_RIGHT'))
    text(801,718,'Unresolved references: E02-E04, E08, E11-E12.',9,GRAY)
    return finish()


def led(ref, x, y, photo, folded):
    panel(x,y,272,276,ref+'  /  RGB-style package',
          ('Folded end tab; orientation '+photo) if folded else 'Flat main-board package; orientation P11')
    px=x+59; py=y+95; bw=154; bh=87
    rect(px,py,bw,bh,white,INK)
    pins=[]
    for side in ('TOP','BOTTOM'):
        for i in range(3):
            label=f'{side}{i+1}'
            pin=(photo+'_' if folded else '')+label
            pins.append(pin)
            tx=px+23+i*54
            base=py if side=='TOP' else py+bh
            end=base-23 if side=='TOP' else base+23
            line(tx,base,tx,end);unknown(tx,end)
            text(tx,py-35 if side=='TOP' else py+bh+44,label,8,GRAY,False,'middle')
    text(x+136,py+34,ref,17,INK,True,'middle')
    text(x+136,py+54,'6 physical terminals',10,GRAY,False,'middle')
    lines(x+14,y+249,['RGB die / polarity / internal pad map ?','External routing and channel sharing ?'],10,15,AMBER)
    register(ref,'RGB-style; internal die mapping unknown',pins,[photo,'P11'],'led_package')


def transistor(ref,x,y,mirror=False):
    left=['LEFT'] if mirror else ['LEFT_TOP','LEFT_BOTTOM']
    right=['RIGHT_TOP','RIGHT_BOTTOM'] if mirror else ['RIGHT']
    text(x+55,y-20,ref,14,INK,True,'middle')
    block_lr(ref,x,y,110,90,left,right,[], 'marked 7002; 2N7002-family candidate',
             ['P24' if ref=='Q3' else 'P25/P39'],'unidentified_transistor',stub=16)
    text(x+55,y+120,'mark: 7002',11,INK,False,'middle')


def page_two():
    start(2,'LED packages, switching candidates and nearby resistors',
          'No common-anode/cathode assumption; no transistor-to-color assignment. This sheet records components, not inferred branch wiring.')
    for ref,x,photo,folded in [('LED1',28,'P36',True),('LED2',316,'P11',False),
                             ('LED3',604,'P11',False),('LED4',892,'P35',True)]:
        led(ref,x,94,photo,folded)
    panel(28,389,548,347,'04  Probable channel switches','Generic terminal blocks retain the observed physical pad arrangement.')
    transistor('Q1',78,474)
    transistor('Q2',247,474)
    transistor('Q3',416,474,True)
    lines(48,638,['7002 markings suggest 2N7002-family MOSFETs.',
                  'G / S / D pin mapping is not established on this unit.',
                  'Supply polarity, PWM polarity and driven colors remain unknown.',
                  'Three packages do not prove that all four LEDs share channels.',
                  'Evidence: P24/P25/P39. Unresolved references: E06-E08.'],11,19)
    panel(592,389,572,347,'05  Resistors around the LEDs/controller','Placement grouping only; each endpoint is an independent unknown.')
    items=[('R1','56 ohm','560',False),('R2','56 ohm','560',False),('R3','56 ohm','560',True),
           ('R4','56 ohm','560',True),('R5','9.10 ohm','9R10',False),('R6','12 ohm','120',False),
           ('R7','100 kohm','104',True),('R11','100 kohm','104',True),('R12','100 kohm','104',True)]
    for i,(ref,value,code,vertical) in enumerate(items):
        x=687+(i%3)*186; y=480+(i//3)*102
        passive(ref,x,y,'resistor',value,'mark: '+code,['P23-P29','P39'],
                ('TOP','BOTTOM') if vertical else ('LEFT','RIGHT'))
    return finish()


def page_three():
    start(3,'Receiver, crystal and RF-area passives',
          '915 MHz band inferred from crystal and candidate receiver. 915.327 MHz remains an unmeasured test-frequency candidate.')
    panel(28,94,520,330,'06  U3 receiver candidate','Eight physical terminals; physical positions are not manufacturer pin numbers.')
    register('U3','004 / 2344dQ1095; CMT2210LH candidate',
             ['TOP1','TOP2','TOP3','TOP4','BOTTOM1','BOTTOM2','BOTTOM3','BOTTOM4'],
             ['P11','P31','P38'],'unidentified_ic')
    bx=137; by=212; bw=302; bh=102
    rect(bx,by,bw,bh,white,INK)
    for side in ('TOP','BOTTOM'):
        for i in range(4):
            x=bx+32+i*79; base=by if side=='TOP' else by+bh
            end=base-25 if side=='TOP' else base+25
            line(x,base,x,end);unknown(x,end)
            text(x,by-39 if side=='TOP' else by+bh+46,side+str(i+1),9,GRAY,False,'middle')
    text(288,238,'U3',16,INK,True,'middle')
    text(288,260,'004 / 2344dQ1095',13,INK,False,'middle')
    text(288,283,'CMT2210LH candidate only',11,AMBER,False,'middle')
    lines(48,391,['DATA-to-U2 connection, supply switching and ground are untraced.',
                  'Evidence: P11/P31/P38. No receiver probe pin is yet assigned.'],10,16)

    panel(565,94,260,330,'07  Crystal','Package terminal/case mapping unresolved.')
    rect(592,191,206,120,white,INK)
    text(695,220,'Y1',17,INK,True,'middle')
    text(695,245,'mark: 26.1522',13,INK,False,'middle')
    text(695,268,'26.1522 MHz',12,INK,False,'middle')
    text(695,291,'package contacts ?',11,AMBER,False,'middle')
    wrap(585,349,'No assumed oscillator or case-ground connections. Confirm the complete contact map before wiring.',220,11,17)
    text(585,407,'Evidence: P28/P31. E10.',10,GRAY)
    register('Y1','26.1522 MHz marking interpretation',[],['P28','P31'],'crystal',
             'Package-contact enumeration and oscillator/case mapping unresolved; no fabricated pin count.')

    panel(842,94,322,330,'08  Printed antenna structure','Documented folded conductors; electrical model unknown.')
    rect(867,190,272,120,white,INK)
    text(1003,222,'FLEX ANTENNA',16,INK,True,'middle')
    text(1003,247,'feed node ?',12,AMBER,False,'middle')
    text(1003,269,'ground / return relationship ?',11,AMBER,False,'middle')
    text(1003,291,'no PCB reference assigned',9,GRAY,False,'middle')
    wrap(862,349,'The covered meander is not traced into a loop, monopole or other specific antenna circuit.',282,11,17)
    text(862,407,'Evidence: P21/P22. E10.',10,GRAY)
    register('ANTENNA_STRUCTURE','covered folded conductors',[],['P21','P22'],'drawing_alias',
             'Feed and return/contact count unknown. Not an observed PCB reference.')

    panel(28,443,710,293,'09  Receiver-area passives','No series/shunt, decoupling or matching topology is assigned from proximity alone.')
    rows=[('L2','inductor','UNKNOWN','no readable value',('TOP','BOTTOM')),
          ('C4','capacitor','UNKNOWN','no readable value',('TOP','BOTTOM')),
          ('L3','inductor','UNKNOWN','no readable value',('TOP','BOTTOM')),
          ('R8','resistor','15 kohm','mark: 153',('TOP','BOTTOM')),
          ('C5','capacitor','UNKNOWN','P27/P28',('LEFT','RIGHT')),
          ('C6','capacitor','UNKNOWN','physical C6/C7 order ?',('LEFT','RIGHT')),
          ('C7','capacitor','UNKNOWN','physical C6/C7 order ?',('LEFT','RIGHT')),
          ('C8','capacitor','UNKNOWN','P27/P28',('LEFT','RIGHT'))]
    for i,(ref,kind,value,code,pins) in enumerate(rows):
        passive(ref,119+(i%4)*176,545+(i//4)*124,kind,value,code,['P27','P28','P37'],pins,
                'C6/C7 footprint association unresolved' if ref in ('C6','C7') else '')

    panel(754,443,410,293,'10  Candidate pinout: reference only','Do not connect this list to the physical U3 terminals above.')
    lines(774,511,['If U3 is CMT2210LH, the candidate datasheet gives:',
                   '1 = GND     2 = RFIN     5 = DATA     8 = XOSC',
                   'Pins 3/4: VDDL / VDD5V order conflicts in source.',
                   'Pins 6/7: NC in early diagrams; SCL/CSB on page 10.'],11,22)
    wrap(774,610,'Exact U3 identity, orientation and the datasheet conflicts must be resolved before using numbered pins.',370,11,17,AMBER)
    lines(774,674,['Reference: HopeRF CMT2210LH datasheet v0.7, p.10.',
                   'Full URL and evidence in SCHEMATIC_PREPARATION.md.',
                   'Unresolved references: E01, E05, E09-E10.'],10,18)
    return finish()


def main():
    drawings=[page_one(),page_two(),page_three()]
    stems=['01-power-controller-interfaces','02-leds-and-drivers','03-receiver-and-rf']
    pdf=OUT/'tourmaline-v0.5.0-partial-schematic.pdf'
    c=canvas.Canvas(str(pdf),pagesize=(W,H))
    c.setTitle('PixMob Tourmaline V0.5.0 - partial reverse-engineered schematic')
    c.setAuthor('PixMob project')
    for drawing,stem in zip(drawings,stems):
        renderPDF.draw(drawing,c,0,0)
        c.showPage()
        renderSVG.drawToFile(drawing,str(OUT/(stem+'.svg')))
    c.save()
    expected={f'{p}{i}' for p,n in [('U',3),('Q',3),('LED',4),('R',12),('C',8),('L',3)] for i in range(1,n+1)}|{'Y1','SW1'}
    assert expected <= set(parts), sorted(expected-set(parts))
    ids=[t['id'] for p in parts.values() for t in p['terminals']]
    assert len(ids)==len(set(ids))
    manifest=dict(revision='A',date='2026-11-28',status='PARTIAL_RECONSTRUCTION',
                  known_board_nets=[],
                  note='Every ? is an independent unresolved endpoint, not a net name. Battery series relation is documented separately.',
                  components=list(parts.values()))
    (OUT/'component-terminals.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    (OUT/'text-layout.json').write_text(json.dumps(text_boxes,indent=2)+'\n',encoding='utf-8')
    print(f'Created {pdf}; 3 SVG sheets; {len(expected)} PCB references; {len(ids)} explicitly unresolved terminal IDs.')


if __name__=='__main__':
    main()
