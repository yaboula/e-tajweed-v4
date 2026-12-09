"""Minimal binding of the existing HarfBuzz C library for renderer/fatiha.py.
Used only when the pinned uharfbuzz module cannot be installed; no shaping logic.
"""
import ctypes as C
from ctypes.util import find_library
from types import SimpleNamespace
from enum import IntEnum
_lib=C.CDLL(find_library('harfbuzz'))
P=C.c_void_p; U=C.c_uint32; I=C.c_int32
class GI(C.Structure):
    _fields_=[('codepoint',U),('mask',U),('cluster',U),('var1',U),('var2',U)]
class GP(C.Structure):
    _fields_=[('x_advance',I),('y_advance',I),('x_offset',I),('y_offset',I),('var',U)]
class Feature(C.Structure):
    _fields_=[('tag',U),('value',U),('start',U),('end',U)]
def bind(n,r,*a):
    f=getattr(_lib,n); f.restype=r; f.argtypes=a; return f
blob_create=bind('hb_blob_create',P,C.c_char_p,U,I,P,P)
blob_destroy=bind('hb_blob_destroy',None,P)
face_create=bind('hb_face_create',P,P,U)
face_upem=bind('hb_face_get_upem',U,P)
face_destroy=bind('hb_face_destroy',None,P)
font_create=bind('hb_font_create',P,P)
font_destroy=bind('hb_font_destroy',None,P)
font_scale=bind('hb_font_set_scale',None,P,I,I)
font_ot=bind('hb_ot_font_set_funcs',None,P)
buf_create=bind('hb_buffer_create',P)
buf_destroy=bind('hb_buffer_destroy',None,P)
buf_add=bind('hb_buffer_add_codepoints',None,P,C.POINTER(U),I,U,I)
buf_cluster=bind('hb_buffer_set_cluster_level',None,P,I)
buf_dir=bind('hb_buffer_set_direction',None,P,I)
buf_script=bind('hb_buffer_set_script',None,P,U)
dir_from=bind('hb_direction_from_string',I,C.c_char_p,I)
script_from=bind('hb_script_from_string',U,C.c_char_p,I)
shape_c=bind('hb_shape',None,P,P,C.POINTER(Feature),U)
infos=bind('hb_buffer_get_glyph_infos',C.POINTER(GI),P,C.POINTER(U))
positions=bind('hb_buffer_get_glyph_positions',C.POINTER(GP),P,C.POINTER(U))
feature_from=bind('hb_feature_from_string',I,C.c_char_p,I,C.POINTER(Feature))
version=bind('hb_version_string',C.c_char_p)().decode()
class Face:
    def __init__(self,data):
        blob=blob_create(data,len(data),0,None,None)
        self.ptr=face_create(blob,0); blob_destroy(blob)
        self.upem=face_upem(self.ptr)
    def __del__(self): face_destroy(self.ptr)
class Font:
    def __init__(self,face): self.ptr=font_create(face.ptr)
    def __del__(self): font_destroy(self.ptr)
    @property
    def scale(self): return self._scale
    @scale.setter
    def scale(self,scale): self._scale=scale; font_scale(self.ptr,*scale)
def ot_font_set_funcs(font): font_ot(font.ptr)
class BufferClusterLevel(IntEnum): CHARACTERS=2
class Buffer:
    def __init__(self): self.ptr=buf_create()
    def __del__(self): buf_destroy(self.ptr)
    def add_codepoints(self,arr): buf_add(self.ptr,(U*len(arr))(*arr),len(arr),0,len(arr))
    cluster_level=property(fset=lambda self,v:buf_cluster(self.ptr,v))
    direction=property(fset=lambda self,v:buf_dir(self.ptr,dir_from(v.encode(),-1)))
    script=property(fset=lambda self,v:buf_script(self.ptr,script_from(v.encode(),-1)))
def shape(font,buffer,features):
    feats=(Feature*len(features))()
    for i,(k,v) in enumerate(features.items()):
        if not feature_from(f'{k}={v}'.encode(),-1,C.byref(feats[i])): raise ValueError(k)
    shape_c(font.ptr,buffer.ptr,feats,len(features))
    n=U(); gi=infos(buffer.ptr,C.byref(n)); gp=positions(buffer.ptr,C.byref(n))
    buffer.glyph_infos=[SimpleNamespace(codepoint=gi[i].codepoint,cluster=gi[i].cluster) for i in range(n.value)]
    buffer.glyph_positions=[SimpleNamespace(**{key:getattr(gp[i],key) for key in ('x_advance','y_advance','x_offset','y_offset')}) for i in range(n.value)]
