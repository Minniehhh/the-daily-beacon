"""Generate real, same-origin install assets from public Beacon branding. No editor key."""
import base64, hashlib, io, json, re, shutil, sys, urllib.parse, urllib.request
from pathlib import Path
from PIL import Image, ImageOps

ROOT=Path(__file__).resolve().parents[1]
DEFAULT=dict(name='The Daily Beacon',shortName='Beacon',icon='',theme='#101820',background='#f7f1e5',revision='default')

def api(action, **params):
    html=(ROOT/'index.html').read_text(encoding='utf-8')
    match=re.search(r"const RESPONSE_URL = '(https://script\.google\.com/macros/s/[^/]+/exec)'",html)
    if not match: raise RuntimeError('Apps Script URL missing in index.html')
    url=match[1]+'?'+urllib.parse.urlencode(dict(action=action,**params))
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Beacon-PWA-Publisher/1.0'}),timeout=45) as response:
        raw=response.read(2_000_001)
    if len(raw)>2_000_000: raise RuntimeError('Unexpected API response size')
    data=json.loads(raw)
    if data.get('ok') is not True: raise RuntimeError('Beacon API unavailable: '+str(data.get('error','unknown'))[:200])
    return data

def render(source, size, background, maskable=False):
    # Preserve entire logo; maskable icon has a safe-zone inset for Android launcher masks.
    out=Image.new('RGBA',(size,size),background)
    side=round(size*(.55 if maskable else 1))
    im=ImageOps.contain(source.convert('RGBA'),(side,side),Image.Resampling.LANCZOS)
    out.alpha_composite(im,((size-im.width)//2,(size-im.height)//2))
    return out.convert('RGB')

def build(out, branding, source):
    out.mkdir(parents=True,exist_ok=True)
    # Copy the site as supplied, including any conventional assets directory in the repo.
    for name in ['index.html','sw.js']:
        shutil.copy2(ROOT/name,out/name)
    for name in ['assets','images','fonts']:
        if (ROOT/name).is_dir(): shutil.copytree(ROOT/name,out/name,dirs_exist_ok=True)
    (out/'icons').mkdir(exist_ok=True)
    for name in ['default-192.png','default-512.png']:
        shutil.copy2(ROOT/'icons'/name,out/'icons'/name)
    bg=branding['background']; theme=branding['theme']
    if not all(re.fullmatch(r'#[0-9a-fA-F]{6}',v) for v in [bg,theme]): raise ValueError('Invalid branding color')
    specs=[('icon-192.png',192,False),('icon-512.png',512,False),('maskable-512.png',512,True),('apple-touch-icon.png',180,False)]
    for name,size,mask in specs: render(source,size,bg,mask).save(out/'icons'/name,optimize=True)
    # Version only changes when icon bytes change, while the app ID/start URL stay fixed.
    version=hashlib.sha256((out/'icons/icon-512.png').read_bytes()+(out/'icons/maskable-512.png').read_bytes()).hexdigest()[:16]
    manifest={'id':'./','name':branding['name'],'short_name':branding['shortName'],'description':'The Daily Beacon newspaper','start_url':'./','scope':'./','display':'standalone','theme_color':theme,'background_color':bg,'icons':[{'src':f'icons/{name}?v={version}','sizes':f'{size}x{size}','type':'image/png','purpose':'maskable' if mask else 'any'} for name,size,mask in specs[:3]]}
    (out/'manifest.webmanifest').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (out/'branding-state.json').write_text(json.dumps({'revision':branding['revision'],'iconVersion':version})+'\n')
    (out/'.nojekyll').touch()

def main():
    out=Path(sys.argv[1] if len(sys.argv)>1 else '_site').resolve()
    if '--defaults' in sys.argv:
        branding=DEFAULT.copy(); source=Image.open(ROOT/'icons/default-512.png')
    else:
        # Fail the deployment rather than overwrite the last good logo if the API is down.
        branding={**DEFAULT,**api('branding')['branding']}
        if branding['icon']:
            if not re.fullmatch(r'media:[a-f0-9-]{36}',branding['icon'],re.I): raise ValueError('Invalid icon reference')
            media=api('media',id=branding['icon'][6:]); source=Image.open(io.BytesIO(base64.b64decode(media['data'],validate=True)))
            if source.width*source.height>10_000_000: raise ValueError('Icon dimensions too large')
            source=ImageOps.exif_transpose(source);source.load()
        else: source=Image.open(ROOT/'icons/default-512.png')
    build(out,branding,source)
    print('Built Beacon PWA assets, revision',branding['revision'])
if __name__=='__main__': main()
