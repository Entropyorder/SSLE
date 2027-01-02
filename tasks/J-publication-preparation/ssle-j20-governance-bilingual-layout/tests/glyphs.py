"""FreeType glyph bitmap identity for the actual embedded PDF font program.
Noto regional TTC faces share a CFF PostScript name; names alone cannot identify
which regional glyph was selected. Compare PDF glyph IDs to the SC Unicode cmap.
"""
import ctypes as C
from pathlib import Path
import fitz

L=C.c_long;U=C.c_uint;P=C.c_void_p
class Vector(C.Structure):_fields_=[('x',L),('y',L)]
class Generic(C.Structure):_fields_=[('data',P),('finalizer',P)]
class Box(C.Structure):_fields_=[('xmin',L),('ymin',L),('xmax',L),('ymax',L)]
class Metrics(C.Structure):_fields_=[(n,L) for n in ['width','height','horiBearingX','horiBearingY','horiAdvance','vertBearingX','vertBearingY','vertAdvance']]
class Bitmap(C.Structure):_fields_=[('rows',U),('width',U),('pitch',C.c_int),('buffer',C.POINTER(C.c_ubyte)),('num_grays',C.c_ushort),('pixel_mode',C.c_ubyte),('palette_mode',C.c_ubyte),('palette',P)]
class Slot(C.Structure):_fields_=[('library',P),('face',P),('next',P),('glyph_index',U),('generic',Generic),('metrics',Metrics),('linearHoriAdvance',L),('linearVertAdvance',L),('advance',Vector),('format',U),('bitmap',Bitmap),('bitmap_left',C.c_int),('bitmap_top',C.c_int)]
class Face(C.Structure):_fields_=[('num_faces',L),('face_index',L),('face_flags',L),('style_flags',L),('num_glyphs',L),('family_name',C.c_char_p),('style_name',C.c_char_p),('num_fixed_sizes',C.c_int),('available_sizes',P),('num_charmaps',C.c_int),('charmaps',P),('generic',Generic),('bbox',Box),('units_per_EM',C.c_ushort),('ascender',C.c_short),('descender',C.c_short),('height',C.c_short),('max_advance_width',C.c_short),('max_advance_height',C.c_short),('underline_position',C.c_short),('underline_thickness',C.c_short),('glyph',C.POINTER(Slot)),('size',P),('charmap',P)]

class Engine:
 def __init__(self):
  self.ft=C.CDLL('libfreetype.so.6');self.lib=P();self.buffers=[];self.faces=[]
  self.ft.FT_Init_FreeType.argtypes=[C.POINTER(P)];self.ft.FT_New_Memory_Face.argtypes=[P,P,L,L,C.POINTER(C.POINTER(Face))]
  self.ft.FT_Get_Char_Index.argtypes=[C.POINTER(Face),C.c_ulong];self.ft.FT_Get_Char_Index.restype=U
  self.ft.FT_Set_Pixel_Sizes.argtypes=[C.POINTER(Face),U,U];self.ft.FT_Load_Glyph.argtypes=[C.POINTER(Face),U,C.c_int32];self.ft.FT_Render_Glyph.argtypes=[C.POINTER(Slot),C.c_int]
  self.ft.FT_Done_Face.argtypes=[C.POINTER(Face)];self.ft.FT_Done_FreeType.argtypes=[P]
  self.check(self.ft.FT_Init_FreeType(C.byref(self.lib)))
 def check(self,status):
  if status:raise RuntimeError('FreeType status '+str(status))
 def face(self,data):
  buf=C.create_string_buffer(data);self.buffers.append(buf);f=C.POINTER(Face)();self.check(self.ft.FT_New_Memory_Face(self.lib,buf,len(data),0,C.byref(f)));self.faces.append(f);self.check(self.ft.FT_Set_Pixel_Sizes(f,0,48));return f
 def bitmap(self,f,gid):
  self.check(self.ft.FT_Load_Glyph(f,gid,2|8));self.check(self.ft.FT_Render_Glyph(f.contents.glyph,0));s=f.contents.glyph.contents;b=s.bitmap
  if abs(b.pitch)>5000 or b.rows>5000:raise RuntimeError('Unexpected FreeType bitmap geometry')
  pixels=bytes(b.buffer[:abs(b.pitch)*b.rows]) if b.buffer else b''
  return (b.width,b.rows,b.pitch,s.bitmap_left,s.bitmap_top,pixels)
 def close(self):
  for f in self.faces:self.ft.FT_Done_Face(f)
  self.ft.FT_Done_FreeType(self.lib)

def validate_sc(pdfpath):
 e=Engine();evidence=[];good=True
 try:
  sources={style:e.face(Path('/opt/sc-fonts/NotoSerifCJKsc-'+style+'.otf').read_bytes()) for style in ['Regular','Bold']}
  with fitz.open(pdfpath) as pdf:
   embedded={};cache={};total=0;bad=[]
   for pi,page in enumerate(pdf):
    fonts=page.get_fonts(full=True)
    for span in page.get_texttrace():
     chars=[c for c in span['chars'] if 0x3400<=c[0]<=0x9fff]
     if not chars:continue
     fontname=span['font'];style='Bold' if 'Bold' in fontname else 'Regular'
     # PDF BaseFont may be NotoSerifCJKsc while the shared CFF internal
     # PostScript name exposed by get_texttrace is NotoSerifCJKjp...-V.
     # Resolve the resource by family/style, then validate the glyph itself.
     candidates=[f for f in fonts if 'NotoSerifCJK' in f[3].replace('-','') and ('Bold' in f[3])==('Bold' in fontname)]
     if not candidates:
      good=False;bad.append({'page':pi+1,'font':fontname,'reason':'font resource not found'});continue
     if len({f[0] for f in candidates})!=1:
      good=False;bad.append({'page':pi+1,'font':fontname,'reason':'ambiguous CJK font resources','resources':[list(f) for f in candidates]});continue
     xref=candidates[0][0]
     if xref not in embedded:
      _,ext,_,program=pdf.extract_font(xref)
      if not program:good=False;bad.append({'font':fontname,'reason':'not embedded'});continue
      embedded[xref]=e.face(program)
     for code,gid,origin,bbox in chars:
      total+=1;key=(xref,code,gid,style)
      if key not in cache:
       refgid=e.ft.FT_Get_Char_Index(sources[style],code)
       a=e.bitmap(embedded[xref],gid);b=e.bitmap(sources[style],refgid)
       # Same outline, same unhinted rasterization; allow one grayscale step.
       equal=a[:5]==b[:5] and len(a[5])==len(b[5]) and all(abs(u-v)<=1 for u,v in zip(a[5],b[5]))
       cache[key]=equal
      if not cache[key]:good=False;bad.append({'page':pi+1,'char':chr(code),'codepoint':code,'pdf_gid':gid,'font':fontname})
   evidence={'Chinese_glyph_instances':total,'distinct_glyph_mappings':len(cache),'SC_bitmap_matches':sum(cache.values()),'mismatches':bad[:20],'method':'embedded PDF glyph ID vs installed Noto Serif CJK SC Unicode glyph; FreeType 48px unhinted geometry and grayscale <=1','font_names_are_not_authority':True}
   return good and total>0,evidence
 finally:e.close()
