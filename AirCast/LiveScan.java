package local.aircast;

import android.hardware.Camera;
import android.view.*;
import android.widget.*;
import com.google.zxing.*;
import com.google.zxing.common.HybridBinarizer;
import com.google.zxing.qrcode.QRCodeReader;
import java.util.concurrent.*;

final class LiveScan extends FrameLayout implements SurfaceHolder.Callback {
 final Main ui;
 final ExecutorService worker=Executors.newSingleThreadExecutor();
 Camera camera;
 boolean closed;
 LiveScan(Main activity){
  super(activity);ui=activity;
  SurfaceView surface=new SurfaceView(ui);
  addView(surface,new LayoutParams(-1,-1,Gravity.CENTER));
  surface.getHolder().addCallback(this);
  TextView hint=ui.label("将 Aurora 配对码放在画面中央",16,0xffffffff,true);
  hint.setGravity(Gravity.CENTER);hint.setBackgroundColor(0xaa203e30);
  addView(hint,new LayoutParams(-1,ui.dp(60),Gravity.TOP));
  Button cancel=new Button(ui);cancel.setText("取消");ui.style(cancel,true);
  cancel.setOnClickListener(v->ui.scanner.dismiss());
  LayoutParams lp=new LayoutParams(ui.dp(150),ui.dp(48),Gravity.BOTTOM|Gravity.CENTER_HORIZONTAL);
  lp.bottomMargin=ui.dp(24);addView(cancel,lp);
 }
 public void surfaceCreated(SurfaceHolder holder){
  try{
   int id=0;
   Camera.CameraInfo info=new Camera.CameraInfo();
   for(int i=0;i<Camera.getNumberOfCameras();i++){
    Camera.getCameraInfo(i,info);
    if(info.facing==Camera.CameraInfo.CAMERA_FACING_BACK){id=i;break;}
   }
   Camera.getCameraInfo(id,info);
   camera=Camera.open(id);
   int rotation=ui.getWindowManager().getDefaultDisplay().getRotation()*90;
   int angle=info.facing==0?(info.orientation+360-rotation)%360:(720-info.orientation-rotation)%360;
   camera.setDisplayOrientation(angle);
   Camera.Parameters p=camera.getParameters();
   Camera.Size best=p.getSupportedPreviewSizes().get(0);
   for(Camera.Size sz:p.getSupportedPreviewSizes())
    if(Math.abs(sz.width-1280)<Math.abs(best.width-1280))best=sz;
   p.setPreviewSize(best.width,best.height);
   p.setPreviewFormat(android.graphics.ImageFormat.NV21);
   if(p.getSupportedFocusModes().contains("continuous-picture"))p.setFocusMode("continuous-picture");
   camera.setParameters(p);
   int w=best.width,h=best.height;
   double aspect=angle%180==0?(double)w/h:(double)h/w;
   int width=Math.min(getWidth(),(int)(getHeight()*aspect));
   if(width>0)getChildAt(0).setLayoutParams(new LayoutParams(width,(int)(width/aspect),Gravity.CENTER));
   camera.setPreviewDisplay(holder);camera.startPreview();next(w,h);
  }catch(Exception e){
   ui.state.setText("无法打开相机，请检查权限或长按扫码按钮选图");
   if(ui.scanner!=null)ui.scanner.dismiss();
  }
 }
 void next(int w,int h){
  if(closed)return;
  camera.setOneShotPreviewCallback((data,c)->{
   if(closed)return;
   worker.execute(()->{
    try{
     LuminanceSource src=new PlanarYUVLuminanceSource(data,w,h,0,0,w,h,false);
     String text=new QRCodeReader().decode(new BinaryBitmap(new HybridBinarizer(src))).getText();
     if(text.startsWith("SC1|")){
      ui.runOnUiThread(()->{
       if(closed||ui.scanner==null)return;
       ui.scanner.dismiss();
       try{ui.pairText(text);}catch(Exception e){ui.state.setText("请扫描有效的 Aurora 配对码");}
      });
      return;
     }
    }catch(Exception ignored){}
    postDelayed(()->next(w,h),85);
   });
  });
 }
 public void surfaceChanged(SurfaceHolder h,int format,int width,int height){}
 public void surfaceDestroyed(SurfaceHolder h){close();}
 void close(){
  if(closed)return;
  closed=true;
  if(camera!=null){camera.release();camera=null;}
  worker.shutdownNow();
 }
}
