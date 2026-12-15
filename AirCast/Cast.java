package local.aircast;
import android.app.*;
import android.hardware.usb.*;
import android.content.*;
import android.media.*;
import android.media.projection.*;
import android.hardware.display.*;
import android.os.*;
import android.view.*;
import android.util.*;
import android.widget.Toast;
import java.io.*;
import java.net.*;
import java.security.*;
import java.security.cert.*;
import javax.net.ssl.*;
public class Cast extends Service {
 static volatile boolean active;
 volatile boolean done;
 volatile Socket socket;
 volatile ParcelFileDescriptor usb;
 MediaProjection projection;
 Remote remote;
 public IBinder onBind(Intent i){return null;}
 public int onStartCommand(Intent i,int flags,int id){
  if(i!=null&&"stop".equals(i.getAction())){stopSelf();return START_NOT_STICKY;}
  if(active)return START_NOT_STICKY;
  active=true;
  getSystemService(NotificationManager.class).createNotificationChannel(new NotificationChannel("cast","屏幕共享",2));
  startForeground(1,new Notification.Builder(this,"cast").setSmallIcon(android.R.drawable.ic_menu_view).setContentTitle(i.getBooleanExtra("remote",false)?"Sìglow · 电脑正在控制手机":"Sìglow · 正在共享屏幕").addAction(android.R.drawable.ic_delete,"停止共享",PendingIntent.getService(this,1,new Intent(this,Cast.class).setAction("stop"),PendingIntent.FLAG_IMMUTABLE)).setContentText("点此返回并停止共享").setContentIntent(PendingIntent.getActivity(this,0,new Intent(this,Main.class),PendingIntent.FLAG_IMMUTABLE)).build());
  try{
   if(i.getBooleanExtra("remote",false)){
    remote=Remote.current;
    if(remote==null)stopSelf();
    else remote.start(this,(Intent)i.getParcelableExtra("data"));
    return START_NOT_STICKY;
   }
   projection=getSystemService(MediaProjectionManager.class).getMediaProjection(-1,(Intent)i.getParcelableExtra("data"));
   projection.registerCallback(new MediaProjection.Callback(){public void onStop(){stopSelf();}},new Handler(getMainLooper()));
   new Thread(()->stream(i)).start();
  }catch(Exception e){stopSelf();}
  return START_NOT_STICKY;
 }
 public void onDestroy(){
  active=false;done=true;
  if(remote!=null)remote.finish("已停止共享");
  new Thread(()->{try{if(socket!=null)socket.close();if(usb!=null)usb.close();}catch(Exception ignored){}}).start();
  if(projection!=null)projection.stop();super.onDestroy();
 }
 void stream(Intent i){
  MediaCodec codec=null; Surface surface=null;VirtualDisplay display=null;
  try{
   UsbAccessory accessory=i.getParcelableExtra("usb");
   DataOutputStream out;
   if(accessory!=null){
    usb=getSystemService(UsbManager.class).openAccessory(accessory);
    if(usb==null)throw new IOException("USB");
    out=new DataOutputStream(new ParcelFileDescriptor.AutoCloseOutputStream(usb));
   }else{
   SSLContext tls=SSLContext.getInstance("TLS");
   tls.init(null,new TrustManager[]{new X509TrustManager(){
    public X509Certificate[] getAcceptedIssuers(){return new X509Certificate[0];}
    public void checkClientTrusted(X509Certificate[] c,String a)throws CertificateException{throw new CertificateException();}
    public void checkServerTrusted(X509Certificate[] c,String a)throws CertificateException{
     try{
      StringBuilder b=new StringBuilder();
      for(byte v:MessageDigest.getInstance("SHA-256").digest(c[0].getEncoded()))b.append(String.format("%02x",v&255));
      if(!b.toString().equals(i.getStringExtra("pin")))throw new CertificateException();
     }catch(Exception e){throw new CertificateException(e);}
    }
   }},null);
   SSLSocket s=(SSLSocket)tls.getSocketFactory().createSocket();socket=s;
   s.connect(new InetSocketAddress(i.getStringExtra("host"),38675),5000);s.setTcpNoDelay(true);s.setSoTimeout(5000);s.startHandshake();
   out=new DataOutputStream(s.getOutputStream());
   }
   DisplayMetrics m=new DisplayMetrics();getSystemService(WindowManager.class).getDefaultDisplay().getRealMetrics(m);
   double scale=Math.min(1,1920.0/Math.max(m.widthPixels,m.heightPixels));
   int w=(int)(m.widthPixels*scale)/2*2,h=(int)(m.heightPixels*scale)/2*2;
   MediaFormat f=MediaFormat.createVideoFormat("video/avc",w,h);
   f.setInteger("color-format",MediaCodecInfo.CodecCapabilities.COLOR_FormatSurface);
   f.setInteger("bitrate",accessory==null?12000000:24000000);f.setInteger("frame-rate",30);f.setInteger("i-frame-interval",1);
   f.setLong("repeat-previous-frame-after",200000L);
   codec=MediaCodec.createEncoderByType("video/avc");
   if(codec.getCodecInfo().getCapabilitiesForType("video/avc").getEncoderCapabilities().isBitrateModeSupported(2))f.setInteger("bitrate-mode",2);
   codec.configure(f,null,null,1);surface=codec.createInputSurface();codec.start();
   display=projection.createVirtualDisplay("AirCast",w,h,m.densityDpi,16,surface,null,null);
   MediaCodec.BufferInfo info=new MediaCodec.BufferInfo();
   while(!done){
    int index=codec.dequeueOutputBuffer(info,100000);
    if(index<0)continue;
    if(info.size>0){
     byte[] bytes=new byte[info.size];codec.getOutputBuffer(index).get(bytes);
     out.writeInt(bytes.length);
     if(accessory==null)out.write(bytes);
     else for(int pos=0;pos<bytes.length;pos+=16384)
      out.write(bytes,pos,Math.min(16384,bytes.length-pos));
    }
    codec.releaseOutputBuffer(index,false);
   }
  }catch(Exception e){
   if(!done)new Handler(getMainLooper()).post(()->Toast.makeText(this,"投屏中断："+e.getClass().getSimpleName(),1).show());
  }finally{
   if(display!=null)display.release();if(surface!=null)surface.release();if(codec!=null)codec.release();stopSelf();
  }
 }
}
