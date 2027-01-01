package local.aircast;

import java.util.*;

/** Reads CUR and ANI pixels, animation timing and click hotspots. */
final class CursorTheme {
 static final class Frame {
  final int width,height,hotX,hotY;
  final int[] pixels;
  Frame(int w,int h,int x,int y,int[] p){width=w;height=h;hotX=x;hotY=y;pixels=p;}
 }
 final Frame[] frames;
 final int[] sequence,durations;
 CursorTheme(Frame[] f,int[] s,int[] d){frames=f;sequence=s;durations=d;}
 static int u16(byte[] b,int p){bounds(b,p,2);return (b[p]&255)|((b[p+1]&255)<<8);}
 static int u32(byte[] b,int p){bounds(b,p,4);return u16(b,p)|(u16(b,p+2)<<16);}
 static void bounds(byte[] b,int p,int n){if(p<0||n<0||p>b.length-n)throw new IllegalArgumentException("光标文件损坏");}
 static boolean tag(byte[] b,int p,String s){
  if(p<0||p>b.length-s.length())return false;
  for(int i=0;i<s.length();i++)if((b[p+i]&255)!=s.charAt(i))return false;
  return true;
 }
 static CursorTheme decode(byte[] b){
  if(b.length>8*1024*1024)throw new IllegalArgumentException("光标文件超过 8 MB");
  if(!tag(b,0,"RIFF")){
   Frame f=cursor(b);
   return new CursorTheme(new Frame[]{f},new int[]{0},new int[]{1000});
  }
  if(!tag(b,8,"ACON"))throw new IllegalArgumentException("请选择 CUR 或 ANI 光标文件");
  int length=u32(b,4);bounds(b,8,length);
  List<Frame> frames=new ArrayList<>();
  int steps=0,defaultRate=6;int[] rates=null,sequence=null;
  for(int p=12;p<8+length;){
   bounds(b,p,8);int size=u32(b,p+4),start=p+8;bounds(b,start,size);
   if(start+(long)size>8L+length)throw new IllegalArgumentException("动画数据块超出文件");
   if(tag(b,p,"anih")){
    if(size<36)throw new IllegalArgumentException("动画头损坏");
    steps=u32(b,start+8);defaultRate=u32(b,start+28);
   }else if(tag(b,p,"rate")||tag(b,p,"seq ")){
    if(size%4!=0||size>4096)throw new IllegalArgumentException("动画序列过长");
    int[] list=new int[size/4];for(int i=0;i<list.length;i++)list[i]=u32(b,start+i*4);
    if(tag(b,p,"rate"))rates=list;else sequence=list;
   }else if(tag(b,p,"LIST")&&tag(b,start,"fram")){
    int end=start+size;
    for(int q=start+4;q<end;){
     bounds(b,q,8);int n=u32(b,q+4);bounds(b,q+8,n);
     if(q+8L+n>end)throw new IllegalArgumentException("动画帧损坏");
     if(tag(b,q,"icon")){
      if(frames.size()>=128)throw new IllegalArgumentException("动画超过 128 帧");
      frames.add(cursor(Arrays.copyOfRange(b,q+8,q+8+n)));
     }
     q+=8+n+(n&1);
    }
   }
   p=start+size+(size&1);
  }
  if(frames.isEmpty())throw new IllegalArgumentException("动画没有光标帧");
  if(steps==0)steps=frames.size();
  if(steps<1||steps>1024||defaultRate<1||defaultRate>6000)throw new IllegalArgumentException("动画时序无效");
  if(sequence==null){sequence=new int[steps];for(int i=0;i<steps;i++)sequence[i]=i%frames.size();}
  if(sequence.length!=steps||(rates!=null&&rates.length!=steps))throw new IllegalArgumentException("动画序列不完整");
  int[] duration=new int[steps];
  for(int i=0;i<steps;i++){
   if(sequence[i]<0||sequence[i]>=frames.size())throw new IllegalArgumentException("动画帧索引无效");
   int rate=rates==null?defaultRate:rates[i];
   if(rate<1||rate>6000)throw new IllegalArgumentException("动画帧时间无效");
   duration[i]=Math.max(16,Math.round(rate*1000f/60));
  }
  return new CursorTheme(frames.toArray(new Frame[0]),sequence,duration);
 }
 static Frame cursor(byte[] b){
  if(u16(b,0)!=0||u16(b,2)!=2)throw new IllegalArgumentException("文件内需要 CUR 光标图像");
  int count=u16(b,4);if(count<1||count>128)throw new IllegalArgumentException("光标图像数量无效");
  bounds(b,6,count*16);
  int chosen=-1,best=0;
  for(int i=0;i<count;i++){
   int p=6+i*16,w=b[p]&255,h=b[p+1]&255;if(w==0)w=256;if(h==0)h=256;
   if(w*h>best){chosen=p;best=w*h;}
  }
  int p=chosen,w=b[p]&255,h=b[p+1]&255;if(w==0)w=256;if(h==0)h=256;
  int hx=u16(b,p+4),hy=u16(b,p+6),size=u32(b,p+8),offset=u32(b,p+12);
  bounds(b,offset,size);
  if(hx>=w||hy>=h)throw new IllegalArgumentException("光标热点超出图像");
  byte[] dib=Arrays.copyOfRange(b,offset,offset+size);
  if(tag(dib,1,"PNG"))return png(dib,w,h,hx,hy);
  int header=u32(dib,0);
  if(header<40||header>124||u32(dib,4)!=w||u32(dib,8)!=h*2||u16(dib,12)!=1||u32(dib,16)!=0)
   throw new IllegalArgumentException("暂不支持此光标位图编码");
  int bits=u16(dib,14);
  if(bits!=1&&bits!=4&&bits!=8&&bits!=24&&bits!=32)throw new IllegalArgumentException("暂不支持此光标色深");
  int colors=bits<=8?u32(dib,32):0;
  if(bits<=8&&colors==0)colors=1<<bits;
  if(colors<0||colors>256)throw new IllegalArgumentException("调色表无效");
  int start=header+colors*4,stride=((w*bits+31)/32)*4,maskStride=((w+31)/32)*4;
  bounds(dib,header,colors*4);bounds(dib,start,stride*h);
  int[] pixels=new int[w*h];boolean alpha=false;
  for(int y=0;y<h;y++)for(int x=0;x<w;x++){
   int row=start+(h-1-y)*stride,index=row+x*(bits/8),rgb,a=255;
   if(bits<=8){
    int shift=8-bits-(x*bits%8),ci=((dib[row+x*bits/8]&255)>>shift)&((1<<bits)-1);
    if(ci>=colors)throw new IllegalArgumentException("调色表索引无效");
    index=header+ci*4;
   }
   rgb=(dib[index]&255)|((dib[index+1]&255)<<8)|((dib[index+2]&255)<<16);
   if(bits==32){a=dib[index+3]&255;alpha|=a!=0;}
   pixels[y*w+x]=(a<<24)|rgb;
  }
  int mask=start+stride*h;
  if(bits!=32||!alpha){
   bounds(dib,mask,maskStride*h);
   for(int y=0;y<h;y++)for(int x=0;x<w;x++){
    boolean transparent=((dib[mask+(h-1-y)*maskStride+x/8]>>(7-x%8))&1)!=0;
    pixels[y*w+x]=(pixels[y*w+x]&0xffffff)|(transparent?0:0xff000000);
   }
  }
  return new Frame(w,h,hx,hy,pixels);
 }
 static Frame png(byte[] bytes,int w,int h,int x,int y){
  android.graphics.BitmapFactory.Options opts=new android.graphics.BitmapFactory.Options();
  opts.inJustDecodeBounds=true;android.graphics.BitmapFactory.decodeByteArray(bytes,0,bytes.length,opts);
  if(opts.outWidth!=w||opts.outHeight!=h)throw new IllegalArgumentException("PNG 光标尺寸不匹配");
  android.graphics.Bitmap bitmap=android.graphics.BitmapFactory.decodeByteArray(bytes,0,bytes.length);
  if(bitmap==null)throw new IllegalArgumentException("PNG 光标无法读取");
  int[] pixels=new int[w*h];bitmap.getPixels(pixels,0,w,0,0,w,h);bitmap.recycle();
  return new Frame(w,h,x,y,pixels);
 }
}
