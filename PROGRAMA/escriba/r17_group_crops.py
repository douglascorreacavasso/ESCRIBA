"""Page group crops, derived exclusively from the verified source photograph."""
from PIL import Image, ImageDraw
from math import floor,ceil
from .projeto_revisao import validbox

def group_crop(raw,region):
    box=region.get('box')
    if not validbox(box):raise ValueError('Limites do grupo invalidos')
    w,h=raw.size
    x0,y0,x1,y1=floor(box[0]*w),floor(box[1]*h),ceil(box[2]*w),ceil(box[3]*h)
    crop=raw.crop((x0,y0,x1,y1)).convert('RGBA')
    polygon=region.get('polygon')
    if polygon:
        if len(polygon)<3 or any(not (0<=x<=1 and 0<=y<=1 and box[0]-1e-6<=x<=box[2]+1e-6 and box[1]-1e-6<=y<=box[3]+1e-6) for x,y in polygon):raise ValueError('Contorno de grupo invalido')
        mask=Image.new('L',crop.size,0);ImageDraw.Draw(mask).polygon([(round(x*w-x0),round(y*h-y0)) for x,y in polygon],fill=255)
        if not mask.getbbox():raise ValueError('Contorno vazio')
        crop.putalpha(mask)
    return crop,(x0,y0,x1,y1)
