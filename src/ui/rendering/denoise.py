"""An optional CPU bilateral pass for the displayed render. Never alter the tracer's accumulation."""
import numpy as np


def bilateral(image):
    """Suppress low-amplitude sample noise while preserving sharp color transitions."""
    color = np.asarray(image,dtype=np.float32)
    if color.ndim!=3 or color.shape[2]!=3 or not color.size or not np.isfinite(color).all():
        raise ValueError("A finite RGB image is required")
    h,w,_ = color.shape
    padded = np.pad(color,((1,1),(1,1),(0,0)),mode="edge")
    output = np.empty_like(color)
    # Work in short bands so full-size static frames need little extra storage.
    for y in range(0,h,96):
        last = min(y+96,h)
        mid = color[y:last]
        total = mid.copy()
        weight = np.ones(mid.shape[:2],dtype=np.float32)
        for i,j in ((0,0),(0,1),(0,2),(1,0),(1,2),(2,0),(2,1),(2,2)):
            other = padded[y+i:last+i,j:j+w]
            rgb = mid-other
            delta = np.einsum("ijk,ijk->ij",rgb,rgb)
            factor = np.exp(-delta/(2*.095**2)) * (.7 if i==1 or j==1 else .5)
            weight += factor
            total += other*factor[:,:,None]
        output[y:last] = total/weight[:,:,None]
    return output
