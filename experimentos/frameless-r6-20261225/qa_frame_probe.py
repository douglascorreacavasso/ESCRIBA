import ctypes
from ctypes import wintypes
def _qa_save(hwnd,rec):
    import os,json,struct
    from pathlib import Path
    import time
    root=Path(os.environ['CAPTION_QA_DIR'])
    u=ctypes.WinDLL('user32');g=ctypes.WinDLL('gdi32')
    u.GetWindowRect.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.RECT)]
    u.GetWindowDC.argtypes=[wintypes.HWND];u.GetWindowDC.restype=wintypes.HDC
    u.ReleaseDC.argtypes=[wintypes.HWND,wintypes.HDC]
    g.CreateCompatibleDC.argtypes=[wintypes.HDC];g.CreateCompatibleDC.restype=wintypes.HDC
    g.CreateCompatibleBitmap.argtypes=[wintypes.HDC,ctypes.c_int,ctypes.c_int];g.CreateCompatibleBitmap.restype=wintypes.HANDLE
    g.SelectObject.argtypes=[wintypes.HDC,wintypes.HANDLE];g.SelectObject.restype=wintypes.HANDLE
    g.DeleteObject.argtypes=[wintypes.HANDLE];g.DeleteDC.argtypes=[wintypes.HDC]
    u.PrintWindow.argtypes=[wintypes.HWND,wintypes.HDC,wintypes.UINT]
    g.GetDIBits.argtypes=[wintypes.HDC,wintypes.HANDLE,wintypes.UINT,wintypes.UINT,ctypes.c_void_p,ctypes.c_void_p,wintypes.UINT]
    name=ctypes.create_unicode_buffer(200);u.GetWindowTextW(hwnd,name,200)
    rect=wintypes.RECT();u.GetWindowRect(hwnd,ctypes.byref(rect));w,h=rect.right-rect.left,rect.bottom-rect.top
    rec.update({'title':name.value,'width':w,'height':h})
    if w>100 and h>100 and w<4000 and h<3000:
        dc=u.GetWindowDC(hwnd);mem=g.CreateCompatibleDC(dc);bmp=g.CreateCompatibleBitmap(dc,w,h);old=g.SelectObject(mem,bmp)
        ok=u.PrintWindow(hwnd,mem,2);g.SelectObject(mem,old)
        header=ctypes.create_string_buffer(struct.pack('<IiiHHIIiiII',40,w,-h,1,32,0,w*h*4,0,0,0,0))
        buf=ctypes.create_string_buffer(w*h*4)
        lines=g.GetDIBits(mem,bmp,0,h,buf,header,0)
        g.DeleteObject(bmp);g.DeleteDC(mem);u.ReleaseDC(hwnd,dc)
        rec.update({'print_window':bool(ok),'scanlines':lines})
        if ok and lines==h:
            rows=min(150,h);raw=buf.raw[:w*rows*4]
            file=root/(str(hwnd)+'-header.bmp')
            file.write_bytes(struct.pack('<2sIHHI',b'BM',54+len(raw),0,0,54)+struct.pack('<IiiHHIIiiII',40,w,-rows,1,32,0,len(raw),0,0,0,0)+raw)
            rec['capture']=file.name
    with (root/'native-captions.jsonl').open('a',encoding='utf8') as f:f.write(json.dumps(rec,ensure_ascii=False)+'\n')
