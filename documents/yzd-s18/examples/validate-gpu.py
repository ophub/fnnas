import ctypes as c
import json

egl = c.CDLL('libEGL.so.1')
gl = c.CDLL('libGLESv2.so.2')
egl.eglGetProcAddress.argtypes = [c.c_char_p]
egl.eglGetProcAddress.restype = c.c_void_p
get_display = c.CFUNCTYPE(c.c_void_p, c.c_uint, c.c_void_p, c.POINTER(c.c_int))(
    egl.eglGetProcAddress(b'eglGetPlatformDisplayEXT'))
display = get_display(0x31DD, None, None)
egl.eglInitialize.argtypes = [c.c_void_p, c.POINTER(c.c_int), c.POINTER(c.c_int)]
major, minor = c.c_int(), c.c_int()
assert egl.eglInitialize(display, c.byref(major), c.byref(minor)), 'eglInitialize failed'
egl.eglBindAPI(0x30A0)
attrs = (c.c_int * 13)(0x3033, 1, 0x3040, 4, 0x3024, 8, 0x3023, 8, 0x3022, 8, 0x3021, 8, 0x3038)
config, count = c.c_void_p(), c.c_int()
egl.eglChooseConfig.argtypes = [c.c_void_p, c.POINTER(c.c_int), c.POINTER(c.c_void_p), c.c_int, c.POINTER(c.c_int)]
assert egl.eglChooseConfig(display, attrs, c.byref(config), 1, c.byref(count)) and count.value
egl.eglCreatePbufferSurface.argtypes = [c.c_void_p, c.c_void_p, c.POINTER(c.c_int)]
egl.eglCreatePbufferSurface.restype = c.c_void_p
surface = egl.eglCreatePbufferSurface(display, config, (c.c_int * 5)(0x3057, 16, 0x3056, 16, 0x3038))
egl.eglCreateContext.argtypes = [c.c_void_p, c.c_void_p, c.c_void_p, c.POINTER(c.c_int)]
egl.eglCreateContext.restype = c.c_void_p
context = egl.eglCreateContext(display, config, None, (c.c_int * 3)(0x3098, 2, 0x3038))
egl.eglMakeCurrent.argtypes = [c.c_void_p] * 4
assert context and surface and egl.eglMakeCurrent(display, surface, surface, context)
gl.glGetString.restype = c.c_char_p
renderer = gl.glGetString(0x1F01).decode()
assert 'llvmpipe' not in renderer.lower() and 'softpipe' not in renderer.lower(), renderer
gl.glClearColor.argtypes = [c.c_float] * 4
gl.glClearColor(0.25, 0.5, 0.75, 1.0)
gl.glClear(0x4000)
pixel = (c.c_ubyte * 4)()
gl.glReadPixels(0, 0, 1, 1, 0x1908, 0x1401, pixel)
assert gl.glGetError() == 0
assert all(abs(a - b) <= 2 for a, b in zip(pixel, [64, 128, 191, 255])), list(pixel)
print(json.dumps({'renderer': renderer, 'version': gl.glGetString(0x1F02).decode(), 'pixel': list(pixel), 'passed': True}))
