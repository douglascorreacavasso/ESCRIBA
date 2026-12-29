"""Compatibility boundary for the actual Hough line operation.
OpenCV 4.x and 5.x may return None, (N,1,4), or (N,4) including (0,4).
No fallback pretends to recover image content. Pillow remains used by the viewer.
"""
import numpy as np
def hough_segments(lines):
    if lines is None:return np.empty((0,4),dtype=float)
    a=np.asarray(lines)
    if not a.size:return np.empty((0,4),dtype=float)
    if a.ndim==3 and a.shape[1:]==(1,4):a=a[:,0,:]
    if a.ndim!=2 or a.shape[1]!=4:raise ValueError('Formato de segmentos Hough não reconhecido')
    if not np.isfinite(a).all():raise ValueError('Segmentos Hough não finitos')
    return a.astype(float,copy=False)
