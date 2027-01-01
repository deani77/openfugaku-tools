"""Independent register-level model for PR 2046. Not a Rust emulator or hardware colour test."""
import argparse
import json
import re
from pathlib import Path
from itertools import product
TURN = 360 * 64
SHAPES = (
    (17,160,250,0,-229,0,0,128,143,0,0),
    (160,224,250,0,-512,0,0,128,448,0,0),
)

def signed(x, bits):
    n = x & ((1 << bits)-1)
    return n - (1 << bits) if n & (1 << (bits-1)) else n

def round_q8(scale, val):
    p = scale*val
    return (p+128)//256 if p>=0 else -((-p+128)//256)

def family_scale(row):
    if not any(row[3:]): return (0,0)
    matches = []
    for i, shape in enumerate(SHAPES):
        if row[:3] != shape[:3]: continue
        scale, rem = divmod(row[7]*256, shape[7])
        if not rem and 0 <= scale <= 1024 and tuple(round_q8(scale,x) for x in shape[3:]) == row[3:]:
            matches.append((i,scale))
    return matches[0] if len(matches)==1 else None

def decode(words, fixed):
    if len(words)!=42 or words[0]&1==0 or words[1]!=1: return None
    h=[signed(words[2+i//2]>>(16*(i%2)),13) for i in range(12)]
    planes=[(-h[2*i+1],-h[2*i]) for i in range(6)]
    if any(abs(x)>=2048 for p in planes for x in p): return None
    rows=[]
    for n in range(6):
        codes=tuple((words[8+n]>>(8*i))&255 for i in range(3))
        primary=tuple(signed(words[14+(4*n+i)//2]>>(16*(i%2)),11) for i in range(4))
        secondary=tuple((words[26+(4*n+i)//2]>>(16*(i%2)))&4095 for i in range(4))
        rows.append(codes+primary+secondary)
    raw=[((words[38+i//2]>>(16*(i%2)))&65535)*64 for i in range(6)]
    bounds=sorted(raw)
    if len(set(bounds))!=6 or bounds[-1]>=TURN: return None
    if not fixed: rows=[r for _,r in sorted(zip(raw,rows))]
    fs=[family_scale(row) for row in rows]
    if any(x is None for x in fs): return None
    return (bounds,planes,fs)

def hue(u,v,atan):
    ax,ay=abs(u),abs(v)
    lo,hi=min(ax,ay),max(ax,ay)
    if hi==0: return 0
    t=(lo<<12)//hi
    i,f=t>>6,t&63
    a=atan[i]
    if i<64: a+=(atan[i+1]-a)*f>>6
    if ax<ay: a=90*64-a
    if u>=0 and v<0: a=TURN-a
    elif u<0 and v>=0: a=180*64-a
    elif u<0 and v<0: a=180*64+a
    return a%TURN

def output(config,y,cb,cr,atan):
    if config is None: return y
    bounds,planes,fs=config
    u,v=2*(cb&~1)+1-256,2*(cr&~1)+1-256
    if (u,v)==(1,1): return y
    a=max(0,max(p*u+q*v for p,q in planes))
    if not a: return y
    h=hue(v,u,atan)
    span=lambda x,z:(z-x)%TURN
    n=next(i for i in range(6) if span(bounds[i],h)<span(bounds[i],bounds[(i+1)%6]))
    nxt=(n+1)%6
    w=(span(bounds[n],h)<<12)//span(bounds[n],bounds[nxt])
    mixed=[0,0]
    for i,q in [(n,4096-w),(nxt,w)]:
        f,sc=fs[i]; mixed[f]+=sc*q
    drops=[min(255>>e<<e,((a*mixed[f]+(1<<(31+e-1)))>>(31+e))<<e) for f,e in enumerate((0,1))]
    share=min(255,(a+1024)>>11)
    x=max(0,y-share)
    gates=[]
    for s in SHAPES:
        seg=sum(x>=c for c in s[:3])
        gates.append(max(0,min(255,s[7+seg]+((s[3+seg]*x)>>8))))
    return max(0,y-((sum(d*g for d,g in zip(drops,gates))+128)>>8))

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('source',type=Path,help='imaging_colour.rs at pinned PR head')
    args=ap.parse_args()
    s=args.source.read_text()
    block=re.search(r'const SELECTIVE_FILM1: \[u32; 42\] = \[(.*?)\];',s,re.S).group(1)
    words=[int(x.replace('_',''),16) for x in re.findall(r'0x[\da-f_]+',block)]
    atan=[int(x) for x in re.findall(r'\d+',re.search(r'const SELECTIVE_ATAN: \[u32; 65\] = \[(.*?)\];',s,re.S).group(1))]
    assert len(words)==42 and len(atan)==65
    base_old=decode(words,False); base_new=decode(words,True)
    assert base_old == base_new
    assert base_new[0]==[a*64 for a in (47,83,156,194,286,347)]
    assert base_new[2]==[(0,256),(1,512),(1,512),(0,256),(0,256),(0,256)]
    # The author test deliberately changes rank-four Chrome to quarter strength.
    modified=words.copy()
    modified[22]=(-57&0x7ff)<<16
    modified[23]=0
    modified[34]=36<<16|32
    modified[35]=0
    old,new=decode(modified,False),decode(modified,True)
    assert [a[1] for a in old[2]]==[256,512,512,256,256,64]
    assert [a[1] for a in new[2]]==[256,512,512,256,64,256]
    vector_block=re.search(r'const VECTORS: \[\(i32, i32, i32, i32, i32, i32\); 20\] = \[(.*?)\];',s,re.S).group(1)
    vectors=[tuple(map(int,re.findall(r'-?\d+',v))) for v in re.findall(r'\([^()]+\)',vector_block)]
    assert len(vectors)==20
    for y0,y1,cb,cr,e0,e1 in vectors:
        assert (output(base_new,y0,cb,cr,atan),output(base_new,y1,cb,cr,atan))==(e0,e1)
    checks=changed=0
    for y,cb,cr in product((0,32,96,160,255),range(0,256,2),range(0,256,2)):
        assert output(base_new,y,cb,cr,atan)==output(base_old,y,cb,cr,atan)
        before,after=output(old,y,cb,cr,atan),output(new,y,cb,cr,atan)
        assert 0<=after<=y and 0<=before<=y
        if cb==128 and cr==128: assert before==after==y
        changed+=before!=after
        checks+=1
    assert changed>0
    for index,value in [(0,0),(1,0),(1,2),(14,0x071b0005),(39,0x00c2002f),(2,0x1f500800),(40,360|347<<16)]:
        invalid=words.copy();invalid[index]=value
        assert decode(invalid,False) is None and decode(invalid,True) is None,(index,value)
    print(json.dumps({'reference_fixture_vectors':len(vectors),'grid_samples':checks,'baseline_unchanged':checks,'distinct_row_changes':changed,'invalid_register_cases':7,'fixed_scale':[a[1] for a in new[2]],'old_scale':[a[1] for a in old[2]],'physical_camera_test':False},indent=2))
if __name__=='__main__': main()
