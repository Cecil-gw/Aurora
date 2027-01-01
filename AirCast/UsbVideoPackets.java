package local.aircast;

import java.io.ByteArrayOutputStream;
import java.util.Arrays;

/** Retains H.264 headers while a video surface is temporarily unavailable. */
final class UsbVideoPackets {
 byte[] sps,pps;
 static int start(byte[] data,int offset){
  for(int i=offset;i+3<data.length;i++){
   if(data[i]==0&&data[i+1]==0){
    if(data[i+2]==1)return i;
    if(i+4<data.length&&data[i+2]==0&&data[i+3]==1)return i;
   }
  }
  return -1;
 }
 byte[] resume(byte[] data,boolean waiting){
  boolean idr=false;
  int pos=start(data,1);
  while(pos>=0){
   int header=pos+(data[pos+2]==1?3:4);
   int next=start(data,header+1),end=next<0?data.length:next;
   int type=data[header]&31;
   if(type==7)sps=Arrays.copyOfRange(data,pos,end);
   if(type==8)pps=Arrays.copyOfRange(data,pos,end);
   idr|=type==5;
   pos=next;
  }
  if(!waiting)return data;
  if(!idr||sps==null||pps==null)return null;
  ByteArrayOutputStream output=new ByteArrayOutputStream(1+sps.length+pps.length+data.length-1);
  output.write('V');output.write(sps,0,sps.length);output.write(pps,0,pps.length);
  output.write(data,1,data.length-1);
  return output.toByteArray();
 }
}
