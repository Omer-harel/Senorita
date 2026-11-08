import numpy as np
from PIL import Image, ImageFilter
A="/Users/madpesa2/code/madpesa-marketing-studio/clients/Madpesa/campaigns/winter-gear/creatives"
ICON="/Users/madpesa2/code/madpesa-marketing-studio/clients/Madpesa/assets/logo-icon.png"
CFG = {   # box fully containing the old mark, lift for the texture source
 'winter-final-1-1.png': ((414,716,474,782), 78),
 'winter-final-2-1.png': ((604,630,662,684), 64),
 'winter-final-3-1.png': ((560,761,624,834), 86),
 'winter-final-4-1.png': ((429,630,479,672), 52),
 'winter-final-5-1.png': ((544,718,600,780), 72),
}
def black_icon(w,h):
    ic=Image.open(ICON).convert('RGBA'); a=ic.split()[3]
    s=Image.new('RGBA',ic.size,(18,18,18,255)); s.putalpha(a)
    return s.resize((w,h), Image.LANCZOS)

def build(name, box, lift, suffix='-s'):
    p=f'{A}/{name}'; im=Image.open(p).convert('RGB')
    x0,y0,x1,y1 = box; w,h = x1-x0, y1-y0
    reg = np.asarray(im.crop(box)).astype(int)
    r,g,b = reg[:,:,0],reg[:,:,1],reg[:,:,2]
    darkm = ((r<125)&(g<125)&(b<125)).astype(np.uint8)*255
    m = Image.fromarray(darkm, 'L')
    m = m.filter(ImageFilter.MaxFilter(7))        # dilate to swallow the anti-aliased rim
    m = m.filter(ImageFilter.GaussianBlur(1.6))   # soften
    patch = im.crop((x0, y0-lift, x1, y1-lift))   # same columns -> ribs align
    im.paste(patch, (x0,y0), m)
    iw=int(w*0.70); ih=max(1,int(iw*273/328)); ic=black_icon(iw,ih)
    cx,cy = x0+w//2, y0+h//2
    im.paste(ic, (cx-iw//2, cy-ih//2), ic)
    out=p.replace('.png', f'{suffix}.png'); im.save(out); return out
if __name__=='__main__':
    for n,(bx,lf) in CFG.items(): print(build(n,bx,lf).split('/')[-1])
