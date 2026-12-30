#!/usr/bin/env python3
"""Make an X11 window full screen by title (EWMH _NET_WM_STATE_FULLSCREEN), with ctypes + libX11 only.

    DISPLAY=:1 python3 x11_fullscreen.py sumo-projector
"""
import ctypes
import ctypes.util
import sys

x = ctypes.cdll.LoadLibrary(ctypes.util.find_library("X11"))
x.XOpenDisplay.restype = ctypes.c_void_p
x.XOpenDisplay.argtypes = [ctypes.c_char_p]
x.XDefaultRootWindow.restype = ctypes.c_ulong
x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
x.XInternAtom.restype = ctypes.c_ulong
x.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
x.XQueryTree.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong),
                         ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.POINTER(ctypes.c_ulong)),
                         ctypes.POINTER(ctypes.c_uint)]
x.XFetchName.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_char_p)]
x.XSendEvent.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_long, ctypes.c_void_p]
x.XFlush.argtypes = [ctypes.c_void_p]
x.XFree.argtypes = [ctypes.c_void_p]


class XClientMessageEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int),
                ("display", ctypes.c_void_p), ("window", ctypes.c_ulong), ("message_type", ctypes.c_ulong),
                ("format", ctypes.c_int), ("data", ctypes.c_long * 5)]


class XEvent(ctypes.Union):
    _fields_ = [("xclient", XClientMessageEvent), ("pad", ctypes.c_long * 24)]


def find(d, w, title):
    name = ctypes.c_char_p()
    if x.XFetchName(d, w, ctypes.byref(name)) and name.value:
        ok = name.value.decode(errors="replace") == title
        x.XFree(name)
        if ok:
            return w
    root, parent, kids, n = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.POINTER(ctypes.c_ulong)(), ctypes.c_uint()
    if not x.XQueryTree(d, w, ctypes.byref(root), ctypes.byref(parent), ctypes.byref(kids), ctypes.byref(n)):
        return None
    try:
        for i in range(n.value):
            r = find(d, kids[i], title)
            if r:
                return r
    finally:
        if kids:
            x.XFree(kids)
    return None


def main():
    title = sys.argv[1] if len(sys.argv) > 1 else "sumo-projector"
    d = x.XOpenDisplay(None)
    if not d:
        sys.exit("cannot open display")
    root = x.XDefaultRootWindow(d)
    w = find(d, root, title)
    if not w:
        sys.exit("window %r not found" % title)
    ev = XEvent()
    ev.xclient.type = 33  # ClientMessage
    ev.xclient.send_event = 1
    ev.xclient.display = d
    ev.xclient.window = w
    ev.xclient.message_type = x.XInternAtom(d, b"_NET_WM_STATE", 0)
    ev.xclient.format = 32
    ev.xclient.data[0] = 1  # _NET_WM_STATE_ADD
    ev.xclient.data[1] = x.XInternAtom(d, b"_NET_WM_STATE_FULLSCREEN", 0)
    ev.xclient.data[3] = 1
    mask = (1 << 20) | (1 << 19)  # SubstructureRedirect | SubstructureNotify
    x.XSendEvent(d, root, 0, mask, ctypes.byref(ev))
    x.XFlush(d)
    print("fullscreen requested for window 0x%x" % w)


if __name__ == "__main__":
    main()
