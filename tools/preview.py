"""Render a rough screen preview of a built style-D app (XML + zip) with sample values."""
import io, sys, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from PIL import Image, ImageDraw, ImageFont
app_dir, name, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
samples = dict(x.split('=',1) for x in sys.argv[4:])
z = zipfile.ZipFile(app_dir/f'{name}_ALL_Images.zip')
root = ET.parse(app_dir/f'{name}.xml').getroot()
models = {m.get('id'): m.get('imageId') for m in root.iter('imageIdModel')}
scr = Image.new('RGBA', (1280, 480), '#050607')
d = ImageDraw.Draw(scr)
f = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 30)
OX, OY = 0, 0
state = next(s for s in root.iter('hmiState') if s.get('id') == '100')
for c in state.find('components'):
    p = {q.get('id'): q.get('value') for q in c.iter('property')}
    x, y, w, h = (int(p[k]) for k in ('20', '21', '9', '10'))
    m = c.get('model')
    if c.tag == 'image':
        iid = samples.get('img'+m, models.get(m))
        if iid and f'{iid}.png' in z.namelist():
            im = Image.open(io.BytesIO(z.read(f'{iid}.png'))).convert('RGBA').resize((w, h))
            scr.alpha_composite(im, (OX+x, OY+y))
    else:
        t = c.get('text') or samples.get(m, '')
        d.text((OX+x, OY+y+2), t, font=f, fill='#c6d1d9')
scr.convert('RGB').save(out)
