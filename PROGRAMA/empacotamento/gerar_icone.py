from pathlib import Path
from PIL import Image, ImageDraw
p=Path(__file__).parent/'escriba.ico'
im=Image.new('RGBA',(256,256),(0,0,0,0));d=ImageDraw.Draw(im)
d.rounded_rectangle((8,8,248,248),radius=54,fill='#102c35',outline='#2bc6b3',width=8)
d.polygon([(52,59),(175,59),(202,86),(202,205),(52,205)],fill='#e9f1ed')
d.polygon([(175,59),(175,86),(202,86)],fill='#91b5ad')
for y in (102,127,152,177):d.rounded_rectangle((72,y,151 if y!=177 else 122,y+7),radius=3,fill='#54837e')
d.polygon([(104,181),(125,142),(194,72),(213,91),(145,162)],fill='#d6a63e',outline='#102c35',width=3)
d.polygon([(104,181),(112,160),(125,173)],fill='#183c3e')
im.save(p,sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
