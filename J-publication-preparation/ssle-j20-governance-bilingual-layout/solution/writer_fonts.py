"""Select genuine SC SFNT faces from installed font collections, offline."""
from pathlib import Path
import struct, subprocess, os

def checksum(data):
 data+=b'\0'*((-len(data))%4)
 return sum(struct.unpack('>'+str(len(data)//4)+'I',data))&0xffffffff

def extract(data,index):
 face=struct.unpack_from('>I',data,12+4*index)[0] if data[:4]==b'ttcf' else 0
 count=struct.unpack_from('>H',data,face+4)[0];header=data[face:face+12];entries=[];payload=bytearray();offset=12+count*16;head_at=None
 for i in range(count):
  tag,check,old,length=struct.unpack_from('>4sIII',data,face+12+16*i);part=bytearray(data[old:old+length])
  if tag==b'head':part[8:12]=b'\0'*4;head_at=offset
  entries.append(struct.pack('>4sIII',tag,checksum(bytes(part)),offset,length));payload.extend(part);payload.extend(b'\0'*((-length)%4));offset+=length+(-length)%4
 out=bytearray(header+b''.join(entries)+payload)
 if head_at is not None:struct.pack_into('>I',out,head_at+8,(0xB1B0AFBA-checksum(bytes(out)))&0xffffffff)
 return bytes(out)

def prepare():
 root=Path(os.environ.get('HOME','/tmp'))/'.local/share/a10-writer-fonts';root.mkdir(parents=True,exist_ok=True)
 for style in ['Regular','Bold']:
  result=subprocess.run(['fc-match','-f','%{file}\n%{index}\n','Noto Serif CJK SC:style='+style],capture_output=True,text=True,check=True).stdout.splitlines()
  source=Path(result[0]);index=int(result[1])&0xffff
  (root/('NotoSerifCJKsc-'+style+'.otf')).write_bytes(extract(source.read_bytes(),index))
 config=root/'fonts.conf'
 config.write_text('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><include>/etc/fonts/fonts.conf</include><dir>'+str(root)+'</dir><selectfont><rejectfont><glob>/usr/share/fonts/opentype/noto/NotoSerifCJK*.ttc</glob></rejectfont></selectfont></fontconfig>')
 os.environ['FONTCONFIG_FILE']=str(config)
 subprocess.run(['fc-cache','-f',str(root)],check=True,capture_output=True)
 return str(config)
