"""Small shaded, transparent navigation icons drawn with Tk's built-in PhotoImage."""
import math
import tkinter as tk

def nav_icon(master, kind, color):
    size = 32
    image = tk.PhotoImage(master=master, width=size, height=size)
    rgb = tuple(int(color[i:i+2], 16) for i in (1, 3, 5))
    def shade(f):
        return "#" + "".join(f"{max(0, min(255, round(c*f))):02x}" for c in rgb)
    def polygon(points, fill, gradient=False):
        for y in range(size):
            scan = y + .5
            hits = []
            for a, b in zip(points, points[1:] + points[:1]):
                if min(a[1], b[1]) <= scan < max(a[1], b[1]):
                    hits.append(a[0] + (scan-a[1])*(b[0]-a[0])/(b[1]-a[1]))
            hits.sort()
            for left, right in zip(hits[::2], hits[1::2]):
                x1, x2 = max(0, math.ceil(left)), min(size, math.ceil(right))
                if x2 > x1:
                    image.put(shade(1.22 - y*.012) if gradient else fill, to=(x1, y, x2, y+1))
    def raised(points):
        polygon([(x+1, y+3) for x,y in points], shade(.52))
        polygon(points, color, True)
    def oval(cx, cy, rx, ry):
        return [(cx+rx*math.cos(i*math.pi/12), cy+ry*math.sin(i*math.pi/12)) for i in range(24)]
    if kind == "recap":
        raised([(4,6),(26,4),(28,23),(6,25)])
        polygon([(11,10),(11,20),(21,14)], shade(.42))
        for x in (6, 23):
            for y in (8, 13, 18):
                polygon([(x,y),(x+2,y),(x+2,y+2),(x,y+2)], shade(.55))
    elif kind == "splitter":
        raised([(9,7),(25,23),(22,25),(7,10)])
        raised([(23,6),(9,25),(6,23),(20,6)])
        raised(oval(8,24,5,4))
        raised(oval(23,24,5,4))
        polygon(oval(8,24,2.5,1.8), shade(.4))
        polygon(oval(23,24,2.5,1.8), shade(.4))
    else:
        raised([(12,7),(26,4),(26,20),(23,21),(23,10),(15,12),(15,24),(12,24)])
        raised(oval(9,24,6,4))
        raised(oval(20,20,6,4))
    return image


def dark_titlebar(window):
    """Request a dark Windows title bar when the OS supports DWM attributes."""
    import sys
    if sys.platform != "win32":
        return
    try:
        import ctypes
        user32 = ctypes.windll.user32
        user32.GetParent.argtypes = [ctypes.c_void_p]
        user32.GetParent.restype = ctypes.c_void_p
        hwnd = user32.GetParent(window.winfo_id()) or window.winfo_id()
        value = ctypes.c_int(1)
        for attribute in (20, 19):
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), attribute,
                    ctypes.byref(value), ctypes.sizeof(value)) == 0:
                break
    except (AttributeError, OSError, tk.TclError):
        pass
