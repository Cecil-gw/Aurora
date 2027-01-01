package local.aircast;

import java.io.*;
import java.nio.charset.Charset;
import java.util.*;
import java.util.zip.*;

/** One saved theme contains a cursor for each recognized Windows role. */
final class CursorSet {
 static final String[] ROLES={"arrow","help","working","wait","cross","text","pen","unavailable","vertical","horizontal","nwse","nesw","move","up","link","pin","person"};
 static final String[] LABELS={"箭头","帮助","后台忙碌","等待","精确选择","文本","手写","不可用","垂直缩放","水平缩放","斜向缩放 ↘","斜向缩放 ↗","移动","候选","链接","位置","人员"};
 static final String[] KEYS={"arrow","help","appstarting","wait","crosshair","ibeam","nwpen","no","sizens","sizewe","sizenwse","sizenesw","sizeall","uparrow","hand","pin","person"};
 static final String[] NAMES={"normal,arrow,pointer,正常选择,普通选择","help,帮助选择","working,appstarting,后台运行","busy,wait,忙,忙碌","precision,cross,crosshair,精确选择","text,ibeam,文本选择","handwriting,pen,手写","unavailable,no,不可用","vertical,sizens,垂直调整大小","horizontal,sizewe,水平调整大小","diagonal1,sizenwse,沿对角线调整大小1","diagonal2,sizenesw,沿对角线调整大小2","move,sizeall,移动","alternate,uparrow,候选","link,hand,链接选择","pin,位置选择","person,人员选择"};
 final Map<String,byte[]> files;
 final LinkedHashMap<String,CursorTheme> decoded=new LinkedHashMap<String,CursorTheme>(4,.75f,true);
 CursorSet(Map<String,byte[]> data){
  if(!data.containsKey("arrow"))throw new IllegalArgumentException("主题缺少默认箭头，请包含 Normal.cur 或 Normal.ani");
  files=Collections.unmodifiableMap(new LinkedHashMap<>(data));
 }
 static CursorSet single(byte[] data){
  Map<String,byte[]> files=new LinkedHashMap<>();files.put("arrow",data);return new CursorSet(files);
 }
 synchronized CursorTheme get(String role){
  String key=files.containsKey(role)?role:"arrow";
  CursorTheme theme=decoded.get(key);
  if(theme==null){
   theme=CursorTheme.decode(files.get(key));decoded.put(key,theme);
   if(decoded.size()>3)decoded.remove(decoded.keySet().iterator().next());
  }
  return theme;
 }
 void validate(){
  long size=0;
  for(byte[] data:files.values()){
   size+=data.length;
   if(size>32*1024*1024)throw new IllegalArgumentException("整套主题超过 32 MB");
   CursorTheme.decode(data);
  }
 }
 byte[] pack()throws IOException{
  ByteArrayOutputStream bytes=new ByteArrayOutputStream();
  try(ZipOutputStream out=new ZipOutputStream(bytes)){
   for(Map.Entry<String,byte[]> file:files.entrySet()){
    out.putNextEntry(new ZipEntry(file.getKey()));out.write(file.getValue());out.closeEntry();
   }
  }
  return bytes.toByteArray();
 }
 static CursorSet read(byte[] bytes)throws IOException{
  if(!CursorTheme.tag(bytes,0,"PK"))return single(bytes);
  Map<String,byte[]> data=new LinkedHashMap<>();int total=0;
  try(ZipInputStream in=new ZipInputStream(new ByteArrayInputStream(bytes))){
   ZipEntry entry;
   while((entry=in.getNextEntry())!=null){
    if(!Arrays.asList(ROLES).contains(entry.getName())||data.containsKey(entry.getName()))throw new IOException("主题数据无效");
    ByteArrayOutputStream file=new ByteArrayOutputStream();byte[] buffer=new byte[8192];int count;
    while((count=in.read(buffer))!=-1){
     total+=count;if(total>32*1024*1024||file.size()+count>8*1024*1024)throw new IOException("主题文件过大");
     file.write(buffer,0,count);
    }
    data.put(entry.getName(),file.toByteArray());
   }
  }
  return new CursorSet(data);
 }
 static Map<String,String> filenames(Collection<String> names){
  Map<String,String> result=new LinkedHashMap<>();
  for(int i=0;i<ROLES.length;i++)for(String alias:NAMES[i].split(",")){
   for(String name:names){
    String lower=name.toLowerCase(Locale.ROOT);
    if(lower.equals(alias+".ani")||lower.equals(alias+".cur"))result.putIfAbsent(ROLES[i],name);
   }
  }
  return result;
 }
 static Map<String,String> inf(byte[] bytes){
  if(bytes.length>65536)throw new IllegalArgumentException("主题说明文件过大");
  String text;
  if(bytes.length>=2&&bytes[0]==(byte)255&&bytes[1]==(byte)254)text=new String(bytes,Charset.forName("UTF-16LE"));
  else{
   text=new String(bytes,Charset.forName("UTF-8"));
   if(text.indexOf('\ufffd')>=0)text=new String(bytes,Charset.forName("GB18030"));
  }
  Map<String,String> strings=new LinkedHashMap<>(),result=new LinkedHashMap<>();
  String section="";
  for(String raw:text.replace("\ufeff","").split("\r?\n")){
   String line=raw.trim();
   if(line.startsWith("[")&&line.endsWith("]")){section=line.substring(1,line.length()-1).toLowerCase(Locale.ROOT);continue;}
   int equals=line.indexOf('=');
   if(section.equals("strings")&&equals>0&&!line.startsWith(";")){
    String value=line.substring(equals+1).trim();
    List<String> parsed=csv(value);
    strings.put(line.substring(0,equals).trim().toLowerCase(Locale.ROOT),parsed.get(0));
   }
  }
  for(String raw:text.split("\r?\n")){
   List<String> fields=csv(raw.trim());
   if(fields.size()<5||!fields.get(0).equalsIgnoreCase("HKCU"))continue;
   if(fields.get(1).equalsIgnoreCase("Control Panel\\Cursors\\Schemes")){
    String[] paths=expand(fields.get(4),strings).split(",",-1);
    for(int i=0;i<Math.min(paths.length,ROLES.length);i++)put(result,ROLES[i],paths[i]);
   }
   if(fields.get(1).equalsIgnoreCase("Control Panel\\Cursors")){
    for(int i=0;i<KEYS.length;i++)if(fields.get(2).equalsIgnoreCase(KEYS[i]))put(result,ROLES[i],expand(fields.get(4),strings));
   }
  }
  return result;
 }
 static void put(Map<String,String> map,String role,String path){
  path=path.replace('\\','/');path=path.substring(path.lastIndexOf('/')+1).trim();
  if(path.toLowerCase(Locale.ROOT).matches("[^/%]+\\.(cur|ani)"))map.put(role,path);
 }
 static String expand(String value,Map<String,String> strings){
  for(int i=0;i<8;i++){
   String before=value;
   for(Map.Entry<String,String> entry:strings.entrySet())
    value=value.replaceAll("(?i)%"+java.util.regex.Pattern.quote(entry.getKey())+"%",java.util.regex.Matcher.quoteReplacement(entry.getValue()));
   if(before.equals(value))break;
  }
  return value;
 }
 static List<String> csv(String text){
  List<String> result=new ArrayList<>();StringBuilder value=new StringBuilder();boolean quoted=false;
  for(char c:text.toCharArray()){
   if(c=='"')quoted=!quoted;
   else if(c==';'&&!quoted)break;
   else if(c==','&&!quoted){result.add(value.toString().trim());value.setLength(0);}
   else value.append(c);
  }
  result.add(value.toString().trim());return result;
 }
}
