"""Exclude GTK's transparent shadow from the native Windows hit area."""

import ctypes as ct
from ctypes import wintypes as wt


def install_resize_border(window):
    # GTK's input region alone still leaves the shadow in the HWND rectangle
    # used by Windows when the window underneath belongs to another process.
    get_pointer = ct.pythonapi.PyCapsule_GetPointer
    get_pointer.argtypes = [ct.py_object, ct.c_char_p]
    get_pointer.restype = ct.c_void_p
    get_hwnd = ct.CDLL("gtk-4-1.dll").gdk_win32_surface_get_handle
    get_hwnd.argtypes = [ct.c_void_p]
    get_hwnd.restype = wt.HWND
    create = ct.windll.gdi32.CreateRectRgn
    create.argtypes = [ct.c_int] * 4
    create.restype = wt.HANDLE
    apply = ct.windll.user32.SetWindowRgn
    apply.argtypes = [wt.HWND, wt.HANDLE, wt.BOOL]
    delete = ct.windll.gdi32.DeleteObject
    delete.argtypes = [wt.HANDLE]

    def on_realize(widget):
        surface = widget.get_surface()
        hwnd = get_hwnd(get_pointer(surface.__gpointer__, None))
        last = None

        def update_region(surface, _width, _height):
            nonlocal last
            width, height = widget.get_width(), widget.get_height()
            if not hwnd or width <= 0 or height <= 0:
                return
            x, y = widget.get_surface_transform()
            scale = surface.get_scale_factor()
            # Retain one physical pixel for resizing, even on HiDPI screens.
            border = int(widget.get_resizable())
            bounds = (
                max(0, round(x * scale) - border),
                max(0, round(y * scale) - border),
                min(surface.get_width() * scale, round((x + width) * scale) + border),
                min(surface.get_height() * scale, round((y + height) * scale) + border),
            )
            if bounds == last:
                return
            region = create(*bounds)
            if region:
                last = bounds
                # Windows owns the region only after a successful call.
                if not apply(hwnd, region, True):
                    delete(region)
                    last = None

        surface.connect_after("layout", update_region)

    window.connect_after("realize", on_realize)
