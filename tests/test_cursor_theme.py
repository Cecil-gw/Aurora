"""Validate imported cursor data without installing a Windows cursor scheme."""
import shutil
import struct
import subprocess
from pathlib import Path

import pytest


def test_cursor_theme_animation_and_hotspot(tmp_path):
    root = Path(__file__).resolve().parents[1]
    android = root / "AirCast/android-35/android.jar"
    if not android.exists() or not shutil.which("javac"):
        pytest.skip("Android SDK and Java compiler are required")
    header = struct.pack("<IiiHHIIiiII", 40, 2, 4, 1, 32, 0, 16, 0, 0, 0, 0)
    dib = header + struct.pack("<IIII", 0, 0xFF00FF00, 0xFFFFFFFF, 0) + bytes(8)
    cursor = struct.pack("<HHH", 0, 2, 1) + struct.pack("<BBBBHHII", 2, 2, 0, 0, 1, 0, len(dib), 22) + dib

    def chunk(name, data):
        return name + struct.pack("<I", len(data)) + data + bytes(len(data) % 2)

    ani_header = struct.pack("<9I", 36, 2, 2, 0, 0, 0, 0, 6, 1)
    chunks = chunk(b"anih", ani_header) + chunk(b"LIST", b"fram" + chunk(b"icon", cursor) * 2)
    animation = b"RIFF" + struct.pack("<I", len(chunks) + 4) + b"ACON" + chunks
    (tmp_path / "Normal.ani").write_bytes(animation)
    harness = tmp_path / "CursorThemeTest.java"
    harness.write_text("""
package local.aircast;
import java.nio.file.*;
import java.util.*;
public class CursorThemeTest {
 public static void main(String[] args)throws Exception {
  UsbVideoPackets packets=new UsbVideoPackets();
  byte[] headers={86,0,0,0,1,103,1,0,0,1,104,2};
  byte[] delta={86,0,0,1,65,3};
  byte[] key={86,0,0,1,101,4};
  if(packets.resume(headers,true)!=null)throw new AssertionError("headers are not a keyframe");
  if(packets.resume(delta,true)!=null)throw new AssertionError("resume requires keyframe");
  byte[] resumed=packets.resume(key,true);
  if(resumed==null||resumed.length!=headers.length+key.length-1)throw new AssertionError("cached decoder headers");
  if(packets.resume(delta,false)!=delta)throw new AssertionError("normal playback");
  Path dir=Paths.get(args[0]);
  byte[] data=Files.readAllBytes(dir.resolve("Normal.ani"));
  Map<String,byte[]> files=new LinkedHashMap<>();
  files.put("arrow",data);files.put("text",data);
  CursorSet set=new CursorSet(files);
  set.validate();
  CursorSet restored=CursorSet.read(set.pack());
  if(restored.files.size()!=2||restored.get("text").frames.length!=2)throw new AssertionError("theme persistence");
  if(restored.get("missing")!=restored.get("arrow"))throw new AssertionError("missing role fallback");
  if(CursorSet.read(data).files.size()!=1)throw new AssertionError("legacy single cursor");
  Map<String,String> mapped=CursorSet.filenames(Arrays.asList("Normal.ani","Text.cur","Link.ani","Busy.cur"));
  if(!"Text.cur".equals(mapped.get("text"))||!"Link.ani".equals(mapped.get("link")))throw new AssertionError("role filenames");
  String inf="[Strings]\\nnormal=custom.ani\\ntext=edit.cur\\n[Scheme]\\nHKCU,\\\"Control Panel\\\\Cursors\\\\Schemes\\\",Theme,,\\\"%10%\\\\%normal%,,,,,%10%\\\\%text%\\\"";
  mapped=CursorSet.inf(inf.getBytes("UTF-8"));
  if(!"custom.ani".equals(mapped.get("arrow"))||!"edit.cur".equals(mapped.get("text")))throw new AssertionError("INF roles");
  CursorTheme theme=CursorTheme.decode(data);
  if(theme.frames.length!=2||theme.sequence.length!=2)throw new AssertionError("animation");
  if(Arrays.stream(theme.durations).sum()!=200)throw new AssertionError("timing");
  for(CursorTheme.Frame f:theme.frames){
   if(f.width!=2||f.height!=2||f.hotX!=1||f.hotY!=0)throw new AssertionError("hotspot");
   if(f.pixels[0]!=0xFFFFFFFF||f.pixels[3]!=0xFF00FF00)throw new AssertionError("orientation");
   if(f.pixels[1]!=0||f.pixels[2]!=0)throw new AssertionError("transparency");
  }
  for(int n:new int[]{0,1,6,16,40,data.length-1}){
   try{CursorTheme.decode(Arrays.copyOf(data,n));throw new AssertionError("truncated input");}
   catch(IllegalArgumentException expected){}
  }
 }
}
""", encoding="utf-8")
    subprocess.run(["javac", "-encoding", "UTF-8", "--release", "8", "-cp", str(android),
                    "-d", str(tmp_path), str(root / "AirCast/CursorTheme.java"), str(root / "AirCast/CursorSet.java"), str(root / "AirCast/UsbVideoPackets.java"), str(harness)], check=True, capture_output=True)
    import os
    subprocess.run(["java", "-cp", os.pathsep.join((str(tmp_path), str(android))),
                    "local.aircast.CursorThemeTest", str(tmp_path)], check=True, capture_output=True)
