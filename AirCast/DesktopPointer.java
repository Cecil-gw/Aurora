package local.aircast;

import android.view.*;
import android.widget.*;
import java.nio.charset.StandardCharsets;
import org.json.JSONObject;
import org.webrtc.DataChannel;

/** Normalized coordinates are relative to the aspect-fit video surface. */
final class DesktopPointer implements View.OnTouchListener, View.OnGenericMotionListener {
 final Remote r;
 final Button mode;
 final ImageView arrow;
 final int slop,step;
 boolean ready,pad,active,held,moved,multi,scrolled;
 float x=.5f,y=.5f,startX,startY,lastX,lastY,scrollY;
 long began,lastMove;
 final Runnable press=()->{
  if(active&&!multi&&(!pad||!moved))held=event("press");
 };

 DesktopPointer(Remote remote,FrameLayout box){
  r=remote;
  slop=ViewConfiguration.get(r.ui).getScaledTouchSlop();
  step=r.ui.dp(16);
  arrow=new ImageView(r.ui);
  android.graphics.Path path=new android.graphics.Path();
  path.moveTo(2,2);path.lineTo(2,23);path.lineTo(8,17);
  path.lineTo(13,27);path.lineTo(18,24);path.lineTo(13,15);path.lineTo(22,15);path.close();
  android.graphics.drawable.ShapeDrawable shape=new android.graphics.drawable.ShapeDrawable(
   new android.graphics.drawable.shapes.PathShape(path,28,28));
  shape.getPaint().setColor(0xffffffff);
  android.graphics.drawable.ShapeDrawable border=(android.graphics.drawable.ShapeDrawable)shape.getConstantState().newDrawable().mutate();
  border.getPaint().setColor(0xff111111);
  border.getPaint().setStyle(android.graphics.Paint.Style.FILL_AND_STROKE);
  border.getPaint().setStrokeWidth(3);
  arrow.setBackground(new android.graphics.drawable.LayerDrawable(new android.graphics.drawable.Drawable[]{border,shape}));
  arrow.setVisibility(View.INVISIBLE);
  box.addView(arrow,new FrameLayout.LayoutParams(r.ui.dp(28),r.ui.dp(28)));
  r.renderer.addOnLayoutChangeListener((v,a,b,c,d,e,f,g,h)->{if(arrow.isShown())draw();});
  mode=new Button(r.ui);
  mode.setVisibility(View.GONE);
  pad=r.ui.getPreferences(0).getBoolean("trackpad",false);
  label();
  mode.setOnClickListener(v->{
   cancel();pad=!pad;label();draw();
   r.ui.getPreferences(0).edit().putBoolean("trackpad",pad).apply();
   Toast.makeText(r.ui,(pad?"滑动移动光标，轻点左键，长按拖动":"单指点击或按住拖动")+"，双指轻点右键、滑动滚轮",Toast.LENGTH_LONG).show();
  });
 }
 void label(){mode.setText(pad?"触控板":"直触");}
 boolean send(String msg){
  if(r.closed||r.control==null||r.control.state()!=DataChannel.State.OPEN)return false;
  return r.control.send(new DataChannel.Buffer(StandardCharsets.UTF_8.encode(msg),false));
 }
 boolean receive(String msg){
  if(msg.equals("pointer-v2")){
   ready=true;mode.setVisibility(View.VISIBLE);return true;
  }
  if(!msg.startsWith("cursor:"))return false;
  if(active||(r.mouse!=null&&r.mouse.zones.containsValue(6))||android.os.SystemClock.uptimeMillis()-lastMove<100)return true;
  if(msg.equals("cursor:off")){arrow.setVisibility(View.INVISIBLE);return true;}
  String[] parts=msg.split(":");
  if(parts.length==3)try{
   float a=Float.parseFloat(parts[1]),b=Float.parseFloat(parts[2]);
   if(a>=0&&a<=1&&b>=0&&b<=1){x=a;y=b;draw();}
  }catch(NumberFormatException ignored){}
  return true;
 }
 void draw(){
  if(!ready)return;
  arrow.setX(r.renderer.getLeft()+x*r.renderer.getWidth()-r.ui.dp(2));
  arrow.setY(r.renderer.getTop()+y*r.renderer.getHeight()-r.ui.dp(2));
  arrow.setVisibility(View.VISIBLE);
  if(r.mouse!=null)r.mouse.follow(r.renderer.getLeft()+x*r.renderer.getWidth(),r.renderer.getTop()+y*r.renderer.getHeight());
 }
 boolean event(String action){
  try{return send(new JSONObject().put("action",action).put("x",x).put("y",y).toString());}
  catch(Exception ignored){return false;}
 }
 void cancel(){
  r.main.removeCallbacks(press);
  if(held)send("release");
  held=active=false;
 }
 static float clamp(float n){return Math.max(0,Math.min(1,n));}
 void absolute(View v,float a,float b){
  x=clamp(a/v.getWidth());y=clamp(b/v.getHeight());draw();
 }
 void move(){
  long now=android.os.SystemClock.uptimeMillis();
  if(now-lastMove>=12&&r.control.bufferedAmount()<2048){event("move");lastMove=now;}
 }
 public boolean onGenericMotion(View v,MotionEvent e){
  if(!ready||r.closed||r.incoming==null)return false;
  if(e.getActionMasked()==MotionEvent.ACTION_HOVER_MOVE){
   absolute(v,e.getX(),e.getY());move();return true;
  }
  if(e.getActionMasked()==MotionEvent.ACTION_SCROLL){
   absolute(v,e.getX(),e.getY());event(e.getAxisValue(MotionEvent.AXIS_VSCROLL)>0?"up":"down");return true;
  }
  return false;
 }
 public boolean onTouch(View v,MotionEvent e){
  if(r.mouse!=null&&r.mouse.getVisibility()==View.VISIBLE)return true;
  int action=e.getActionMasked();
  if(action==MotionEvent.ACTION_CANCEL||r.closed||r.incoming==null){cancel();return true;}
  float a=e.getX(),b=e.getY();
  if(action==MotionEvent.ACTION_DOWN){
   cancel();active=true;multi=moved=scrolled=false;
   startX=lastX=a;startY=lastY=b;began=e.getEventTime();
   if(!pad||!ready)absolute(v,a,b);
   if(ready)r.main.postDelayed(press,pad?ViewConfiguration.getLongPressTimeout():100);
   return true;
  }
  if(!active)return true;
  if(!ready){
   if(action==MotionEvent.ACTION_UP){
    float dy=b-startY;
    if(Math.abs(dy)>24)event(dy>0?"up":"down");
    else if(Math.abs(a-startX)<=32)event(e.getEventTime()-began>500?"right":"click");
    cancel();
   }
   return true;
  }
  if(action==MotionEvent.ACTION_POINTER_DOWN){
   r.main.removeCallbacks(press);
   scrolled=held||moved||multi;
   if(held){send("release");held=false;}
   multi=true;scrollY=(b+e.getY(1))/2;return true;
  }
  if(multi){
   if(action==MotionEvent.ACTION_MOVE&&e.getPointerCount()==2){
    float center=(b+e.getY(1))/2;
    if(Math.abs(center-scrollY)>=step){
     event(center>scrollY?"up":"down");scrollY=center;scrolled=true;
    }
   }
   if(action==MotionEvent.ACTION_UP){
    if(!scrolled&&e.getEventTime()-began<400)event("right");
    cancel();
   }
   return true;
  }
  if(action!=MotionEvent.ACTION_MOVE&&action!=MotionEvent.ACTION_UP)return true;
  if(!moved&&Math.hypot(a-startX,b-startY)>slop){
   moved=true;r.main.removeCallbacks(press);
   if(!pad&&!held)held=event("press");
  }
  if(moved){
   if(pad){
    x=clamp(x+(a-lastX)/v.getWidth());y=clamp(y+(b-lastY)/v.getHeight());draw();
   }else absolute(v,a,b);
   lastX=a;lastY=b;
   if(action==MotionEvent.ACTION_MOVE)move();
  }
  if(action==MotionEvent.ACTION_UP){
   if(held){if(event("lift"))held=false;}
   else event(moved?"move":"click");
   cancel();
  }
  return true;
 }
}
