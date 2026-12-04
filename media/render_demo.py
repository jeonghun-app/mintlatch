#!/usr/bin/env python3
"""Render a captioned terminal transcript video from observed MintLatch CLI stdout.

Usage: python3 render_demo.py CAPTURE_JSON CASES_JSON OUTPUT_DIR
Requires Pillow and ffmpeg. Does not make network requests or alter CLI output.
"""
import json, os, subprocess, sys, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W,H=1920,1080
BG='#0B1220'; PANEL='#111D2C'; EDGE='#294156'; FG='#EAF2F7'; MUTED='#9BB2C3'
MINT='#58E5BA'; GOLD='#FFCA79'; RED='#FF8F97'; BLUE='#91C6FF'
FONT='/System/Library/Fonts/Supplemental/Arial.ttf'
BOLD='/System/Library/Fonts/Supplemental/Arial Bold.ttf'
MONO='/System/Library/Fonts/Menlo.ttc'

def font(path,size):
    for p in [path,'/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf']:
        try:return ImageFont.truetype(p,size)
        except OSError:pass
    return ImageFont.load_default()
F_TITLE=font(BOLD,62);F_SUB=font(FONT,29);F_CAP=font(BOLD,34)
F_LABEL=font(BOLD,23);F_BODY=font(FONT,27);F_SMALL=font(FONT,22)
F_MONO=font(MONO,22);F_MONO_SMALL=font(MONO,20)

def rounded(draw,xy,fill,radius=22,outline=None,width=2):
    draw.rounded_rectangle(xy,radius=radius,fill=fill,outline=outline,width=width)
def wrap_pixel(draw,s,font,max_width):
    words=s.split(); lines=[]; current=''
    for word in words:
        trial=(current+' '+word).strip()
        if draw.textlength(trial,font=font)<=max_width:current=trial
        else:
            if current:lines.append(current)
            current=word
    if current:lines.append(current)
    return lines

def term_color(line):
    s=line.strip()
    if s.startswith('MATCH ·'):return MINT
    if s.startswith('MISMATCH ·'):return RED
    if s.startswith('INCONCLUSIVE ·'):return GOLD
    if '[REV]' in s:return GOLD
    if '[SOL]' in s:return BLUE
    if '[CG]' in s:return MINT
    if s.startswith(('CG ','REV ','SOL ')):return MUTED
    if s.startswith('Data provided'):return MINT
    return FG

def split_terminal(line, max_len=105):
    # Wrap only visual presentation. Concatenating indented continuation lines
    # reproduces the recorded stdout line verbatim.
    if len(line)<=max_len:return [line]
    prefix=len(line)-len(line.lstrip(' ')); lead=' '*prefix
    pieces=textwrap.wrap(line.strip(),width=max_len-prefix,break_long_words=True,break_on_hyphens=False,drop_whitespace=False)
    return [lead+pieces[0]]+[lead+'  '+p for p in pieces[1:]]

def draw_terminal(draw, command, selected_lines, tag, y=205, h=665):
    x=58; w=1370
    rounded(draw,(x,y,x+w,y+h),PANEL,20,EDGE,2)
    draw.rounded_rectangle((x,y,x+w,y+47),radius=20,fill='#1A2A3A')
    draw.rectangle((x,y+25,x+w,y+47),fill='#1A2A3A')
    for i,c in enumerate([RED,GOLD,MINT]):draw.ellipse((x+20+i*28,y+18,x+31+i*28,y+29),fill=c)
    draw.text((x+120,y+11),tag,font=F_LABEL,fill=MUTED)
    ty=y+62
    draw.text((x+26,ty),'ec2-user@mintlatch $',font=F_MONO,fill=MINT)
    promptw=draw.textlength('ec2-user@mintlatch $ ',font=F_MONO)
    cmdlines=split_terminal(command,74)
    draw.text((x+26+promptw,ty),cmdlines[0],font=F_MONO,fill=FG)
    ty+=36
    for cl in cmdlines[1:]:
        draw.text((x+26,ty),cl,font=F_MONO,fill=FG);ty+=34
    draw.line((x+24,ty+3,x+w-24,ty+3),fill=EDGE,width=2);ty+=19
    for line in selected_lines:
        for visual in split_terminal(line,105):
            draw.text((x+26,ty),visual,font=F_MONO_SMALL,fill=term_color(line))
            ty+=29
    if ty>y+h-15:raise RuntimeError('Terminal content overflow: '+tag)

def sidebar(draw,kicker,title,body,source=None):
    x=1462; y=205; w=400; h=665
    rounded(draw,(x,y,x+w,y+h),'#152336',20,EDGE,2)
    draw.text((x+27,y+30),kicker.upper(),font=F_LABEL,fill=MINT)
    yy=y+80
    for line in wrap_pixel(draw,title,F_CAP,w-54):
        draw.text((x+27,yy),line,font=F_CAP,fill=FG);yy+=43
    yy+=25
    for para in body:
        for line in wrap_pixel(draw,para,F_BODY,w-54):
            draw.text((x+27,yy),line,font=F_BODY,fill=MUTED);yy+=38
        yy+=22
    if source:
        yy=y+h-111
        draw.line((x+27,yy,x+w-27,yy),fill=EDGE,width=2);yy+=19
        for line in wrap_pixel(draw,source,F_SMALL,w-54):
            draw.text((x+27,yy),line,font=F_SMALL,fill=BLUE);yy+=26

def slide(n,heading,sub,command,lines,tag,kicker,side_title,side_body,caption,source=None):
    im=Image.new('RGB',(W,H),BG);d=ImageDraw.Draw(im)
    d.rectangle((0,0,W,8),fill=MINT)
    d.text((58,42),'MINTLATCH',font=F_LABEL,fill=MINT)
    d.text((58,78),heading,font=F_TITLE,fill=FG)
    d.text((60,157),sub,font=F_SUB,fill=MUTED)
    d.text((1780,48),f'{n:02d} / 06',font=F_LABEL,fill=MUTED)
    draw_terminal(d,command,lines,tag)
    sidebar(d,kicker,side_title,side_body,source)
    rounded(d,(58,901,1862,1032),'#183148',18)
    d.rectangle((58,901,68,1032),fill=MINT)
    yy=920
    for row in wrap_pixel(d,caption,F_CAP,1730):
        d.text((91,yy),row,font=F_CAP,fill=FG);yy+=42
    d.text((60,1042),'Actual EC2 CLI transcript · 4 Dec 2026 · Data provided by CoinGecko',font=F_SMALL,fill=MUTED)
    return im

def main():
    capture=json.loads(Path(sys.argv[1]).read_text()); cases=json.loads(Path(sys.argv[2]).read_text());out=Path(sys.argv[3]);out.mkdir(parents=True,exist_ok=True)
    runs={r['name']:r for r in capture['runs']}
    match=runs['match'];mis=runs['mismatch'];audit=runs['audit']
    m=match['stdout'].splitlines();x=mis['stdout'].splitlines();a=audit['stdout'].splitlines()
    for r in [match,mis,audit]:
        assert r['stdout'].startswith({'match':'MATCH','mismatch':'MISMATCH','audit':'MISMATCH'}[r['name']])
        assert 'Data provided by CoinGecko' in r['stdout']
    evidence={c['id']:c for c in cases['cases']}
    assert [s['id'] for s in evidence['swapped-mint']['sources']]==['CG','REV','SOL']
    slides=[
      slide(1,'Review a Solana token mapping','CLI running on the existing dev EC2',match['command'],m[:5],'Recorded check · match','INPUT','Exact ID + mint',['CoinGecko ID: jupiter-exchange-solana','Proposed Solana mint: JUPyiwr…DvCN'],'Start with the claimed asset ID and proposed mint; inspect the verdict and evidence.', 'Recorded 09:02 UTC'),
      slide(2,'Address and decimals agree','CoinGecko record + independent finalized Solana read',match['command'],m[:7]+m[-1:],'Recorded check · match','MATCH','A narrow result',['The listed Solana address and decimals agree with an initialized SPL mint.','A MATCH is an identity check, not an automatic listing approval.'],'The check confirms the specific address and decimals at a finalized Solana slot.','CG 09:02:25Z · SOL 09:02:26Z'),
      slide(3,'Catch a swapped mint','Intentional bad input: Raydium mint paired with Jupiter ID',mis['command'],x[:6]+x[-1:],'Recorded check · mismatch','MISMATCH','Hold the mapping',['The proposed address differs from the mint listed under the claimed CoinGecko ID.','This is a test fixture, not an allegation about either asset.'],'A real initialized token can still be the wrong identity for a claimed asset.','Exit code 1 · DIFFERENT_MINT'),
      slide(4,'Investigate only on mismatch','Reverse lookup follows the failed forward comparison',mis['command'],[x[0],x[3],x[4],x[6],x[7],x[8],x[9]],'Recorded check · reverse lookup','EVIDENCE','CG → REV → SOL',['CG: claimed asset record','REV: proposed mint lookup','SOL: finalized account read'],'The CLI shows evidence IDs, source URLs, and observation timestamps for review.','Captured CG/REV 09:02:35Z · SOL 09:02:36Z'),
      slide(5,'Audit a changed token list','Proposed manifest compared with the base manifest',audit['command'],[a[0],a[1],a[3],a[4],a[5],a[9],a[10],a[11],a[12],a[13]],'Recorded audit · selected stdout','AUDIT','Two review outcomes',['The intentional swapped row is a MISMATCH.','This run: bitcoin INCONCLUSIVE because its reference was unavailable.'],'Review changed rows; hold mismatches and investigate inconclusive references.','Earlier 09:01 evidence: NO_SOLANA_MAPPING'),
      slide(6,'Decision support, not auto-approval','Evidence is scoped to the observed records and finalized read',audit['command'],[a[0],a[3],a[9],a[10],a[11],a[13]],'Recorded audit · selected stdout','REVIEWER ACTION','Verify before merge',['Open the linked CoinGecko and Solana sources.','Check timestamps, the claimed asset ID, and any reverse result.','Apply your other listing requirements separately.'],'Hold a mismatched mapping. Retry an inconclusive check when reference data is available.','Data provided by CoinGecko'),
    ]
    names=['scene-01.png','01-match.png','02-mismatch.png','03-reverse-evidence.png','04-audit.png','scene-06.png']
    for im,name in zip(slides,names):im.save(out/name,optimize=True)
    durations=[9,14,14,14,15,10]
    concat=out/'concat.txt'
    with concat.open('w') as f:
        for name,duration in zip(names,durations):
            f.write(f"file '{out/name}'\nduration {duration}\n")
        f.write(f"file '{out/names[-1]}'\nduration 0.041667\n")
    ffmpeg=os.environ.get('MINTLATCH_FFMPEG','ffmpeg')
    subprocess.run([ffmpeg,'-y','-hide_banner','-loglevel','error','-f','concat','-safe','0','-i',str(concat),'-t',str(sum(durations)),'-vf','fps=24,format=yuv420p','-c:v','libx264','-preset','medium','-crf','22','-movflags','+faststart',str(out/'demo.mp4')],check=True)
    print(out/'demo.mp4')
if __name__=='__main__':main()
