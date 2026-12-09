"""Page 005 adapter for the existing Fatiha word renderer, not an extraction engine.
Only layout, extra exact GSUB mappings and logging of projection limits are added.
Run from this directory; existing renderer is imported from repo/ or PYTHONPATH.
"""
import argparse, collections, hashlib, json, sys, time
from html import escape
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import cairosvg
try:
    import uharfbuzz as hb
    hb_version=hb.version_string()
except ImportError:
    import hb_compat as hb
    sys.modules['uharfbuzz']=hb
    hb_version=hb.version
for root in (Path(__file__).parent/'repo', Path(__file__).resolve().parents[2]):
    if (root/'renderer/fatiha.py').is_file():
        sys.path.insert(0,str(root))
        break
from renderer.fatiha import Shaper, word_paths, marker_svg
import substitutions005

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('candidate',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--font',type=Path,default=Path('local-candidate.ttf'))
    p.add_argument('--originals',type=Path,default=Path('originals'))
    p.add_argument('--layout',type=Path,default=Path('layout005.json'))
    p.add_argument('--editorial',action='store_true',help='Project simple unencoded frames and monochrome marker fills from candidate annotations')
    args=p.parse_args(); t=time.monotonic()
    d=json.loads(args.candidate.read_text()); layout=json.loads(args.layout.read_text()); palette=d['palette']
    font_hash=hashlib.sha256(args.font.read_bytes()).hexdigest()
    assert font_hash=='18b3516609807a12a1e74c790678c9ad2b976e90d5626aaaacb28b447d0ed490'
    s=Shaper(args.font,{'cv62':1}); out=args.output;out.mkdir(parents=True,exist_ok=True)
    groups=collections.defaultdict(list)
    for w in d['words']:groups[w['block'],w['line']].append(w)
    report={'candidate_sha256':hashlib.sha256(args.candidate.read_bytes()).hexdigest(),'renderer_blob':'00a334d26d52b2ff3a66bfff06fde2c999721d04','font_sha256':font_hash,'hb_version':hb_version,'hb_binding':hb.__name__,'font_px':48,'editorial_adapter':args.editorial,'words':{},'projection_limits':[]}
    for source in d['source_hashes']:
        block=source['block'];width,height=source['size_px']; orig=args.originals/f'QRD-test-005-{block}.png'
        assert hashlib.sha256(orig.read_bytes()).hexdigest()==source['png_sha256']
        pieces=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',f'<rect width="{width}" height="{height}" fill="white"/>']
        for n,line in enumerate(layout[block],1):
            pieces.append(f'<g data-line="{n}">')
            for w,x in zip(groups[block,n],line['spans'],strict=True):
                start,end=w['start'],w['end_exclusive']; inks={i:('black',[]) for i in range(start,end)}
                components=collections.defaultdict(list)
                for ci,c in enumerate(w['colored_components']):
                    for i in c['indices']:
                        components[i].append(c)
                        color,refs=inks[i]
                        assert color in ('black',c['color']), (w['word_id'],i,color,c['color'])
                        inks[i]=(c['color'],refs+[f'{w["word_id"]}:{ci}'])
                paths,bounds,projected,suppressed=word_paths(s,w['text'],start,inks,x,line['baseline'],report['font_px'],palette)
                report['words'][w['word_id']]={'block':block,'line':n,'text':w['text'],'bounds':bounds,'projected':projected,'suppressed':suppressed}
                pieces.append(f'<g data-word="{w["word_id"]}" data-text="{escape(w["text"],quote=True)}">{paths}</g>')
                for e in w['editorial']:
                    if e['type']!='unencoded_frame':continue
                    # Reuse the original shaper's bounds and the same affine transform
                    # used by word_paths. No source pixels or outlines are copied.
                    if args.editorial:
                        glyphs=s.shape(w['text'],start)
                        glyph_boxes=[]
                        for g in glyphs:
                            _,(a,b,c,dd)=s.outline(g.name)
                            glyph_boxes.append((g,(a+g.x,b+g.y,c+g.x,dd+g.y)))
                        wanted=set(e['associated_indices'])
                        matches=[(g,box) for g,box in glyph_boxes if set(g.indices)&wanted]
                        # A frame around points of a base letter cannot be represented
                        # without a component-level outline; keep it unresolved.
                        if len(matches)==1 and set(matches[0][0].indices)==wanted and all(__import__('unicodedata').category(w['text'][i-start]).startswith('M') for i in wanted):
                            xmin=min(box[0] for _,box in glyph_boxes);xmax=max(box[2] for _,box in glyph_boxes)
                            sx=(x[1]-x[0])/(xmax-xmin);sy=report['font_px']/s.upem
                            _,(a,b,c,dd)=matches[0];left=x[0]+(a-xmin)*sx-2;top=line['baseline']-dd*sy-2
                            ww=(c-a)*sx+4;hh=(dd-b)*sy+4
                            pieces.append(f'<rect class="editorial-frame" data-word="{w["word_id"]}" data-source-indices="{",".join(map(str,sorted(wanted)))}" x="{left:.4f}" y="{top:.4f}" width="{ww:.4f}" height="{hh:.4f}" fill="none" stroke="black" stroke-width="1"/>')
                            report['words'][w['word_id']].setdefault('frames_projected',[]).append({'indices':sorted(wanted),'box':[left,top,left+ww,top+hh],'status':'approximate glyph-bounds frame'})
                            continue
                    report['projection_limits'].append({'type':'unencoded_frame_not_drawn','word':w['word_id'],'editorial':e})
                for i,cs in components.items():
                    if any('visible body only' in c.get('mapping','') for c in cs):report['projection_limits'].append({'type':'body_only_cannot_separate_points','word':w['word_id'],'index':i})
                if bounds[1]<0 or bounds[3]>height:report['projection_limits'].append({'type':'bounds_overflow','word':w['word_id'],'bounds':bounds})
            for num,region in line.get('markers',[]):
                marker=marker_svg(num,region,f'{block}-marker-{num}')
                if args.editorial:
                    marker=marker.replace('#f3e7c2','#000000' if num==24 else '#FFFFFF').replace('#8c713e','#000000').replace('#e9f4f3','#FFFFFF').replace('#477278','#000000').replace('#222b2c','#000000')
                pieces.append(marker)
            pieces.append('</g>')
        pieces.append('</svg>'); svg='\n'.join(pieces);(out/f'{block}.svg').write_text(svg)
        cairosvg.svg2png(bytestring=svg.encode(),write_to=str(out/f'{block}.png'))
        im=Image.open(orig).convert('RGB'); rec=Image.open(out/f'{block}.png').convert('RGB')
        # Composition for visual inspection only. Original is never an input to SVG paths.
        comp=Image.new('RGB',(width,height*2+54),'white'); draw=ImageDraw.Draw(comp)
        draw.text((10,5),f'{block} ORIGINAL',fill='black');comp.paste(im,(0,24));draw.text((10,height+31),f'{block} RECONSTRUCTION (0.005 / HarfBuzz {hb_version})',fill='black');comp.paste(rec,(0,height+54));comp.save(out/f'{block}-comparison.png')
    report['elapsed_seconds']=round(time.monotonic()-t,3)
    (out/'projection.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print('Rendered',len(report['words']),'words in',report['elapsed_seconds'],'s; limits',len(report['projection_limits']))
if __name__=='__main__':main()
