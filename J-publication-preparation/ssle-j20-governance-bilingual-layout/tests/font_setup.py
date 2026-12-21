from pathlib import Path
import struct, subprocess
root=Path('/opt/sc-fonts');root.mkdir(exist_ok=True)
def sum32(b):
 b+=b'\0'*((-len(b))%4)
 return sum(struct.unpack('>'+str(len(b)//4)+'I',b))&0xffffffff
for style in ('Regular','Bold'):
 file,index=subprocess.check_output(['fc-match','-f','%{file}\n%{index}', 'Noto Serif CJK SC:style='+style],text=True).splitlines()
 b=Path(file).read_bytes();index=int(index)&65535;start=struct.unpack_from('>I',b,12+index*4)[0] if b[:4]==b'ttcf' else 0
 n=struct.unpack_from('>H',b,start+4)[0];ptr=12+16*n;directory=[];body=bytearray();head=0
 for i in range(n):
  name,_,offset,length=struct.unpack_from('>4sIII',b,start+12+16*i);table=bytearray(b[offset:offset+length])
  if name==b'head':table[8:12]=b'\0'*4;head=ptr
  directory.append(struct.pack('>4sIII',name,sum32(bytes(table)),ptr,length));body+=table+b'\0'*((-length)%4);ptr+=length+(-length)%4
 result=bytearray(b[start:start+12]+b''.join(directory)+body);struct.pack_into('>I',result,head+8,(0xB1B0AFBA-sum32(bytes(result)))&0xffffffff)
 (root/('NotoSerifCJKsc-'+style+'.otf')).write_bytes(result)
(root/'fonts.conf').write_text('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><include>/etc/fonts/fonts.conf</include><dir>/opt/sc-fonts</dir><selectfont><rejectfont><glob>/usr/share/fonts/opentype/noto/NotoSerifCJK*.ttc</glob></rejectfont></selectfont></fontconfig>')
