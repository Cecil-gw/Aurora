package local.aircast;

import android.content.Context;
import android.graphics.*;
import android.view.*;
import android.widget.FrameLayout;
import java.util.HashMap;

/** A floating mouse with independent pointer IDs for left-hold + movement. */
final class VirtualMouse extends View {
 interface Sink { void action(String value); void move(float dx,float dy); }
 final Sink sink;
 final Paint p=new Paint(3);
 final float density;
 final HashMap<Integer,Integer> zones=new HashMap<>();
 final HashMap<Integer,PointF> points=new HashMap<>();
 final java.util.HashSet<Integer> moved=new java.util.HashSet<>();
 boolean small;
 long lastTap;
 float sensitivity;
 void settings(){
  android.app.Activity activity=(android.app.Activity)getContext();
  if(CastPanels.toggleExisting(activity,"mouse"))return;
  android.widget.LinearLayout panel=CastPanels.panel(activity,"鼠标设置");
  android.widget.Switch visible=new android.widget.Switch(activity);visible.setText("显示虚拟鼠标");visible.setTextColor(0xff365b4b);visible.setChecked(getVisibility()==VISIBLE);panel.addView(visible);
  visible.setOnCheckedChangeListener((button,on)->setVisibility(on?VISIBLE:GONE));
  android.widget.TextView title=new android.widget.TextView(activity);title.setText("移动灵敏度");title.setTextColor(0xff507964);title.setPadding(0,dp(12),0,dp(6));panel.addView(title);
  android.widget.LinearLayout row=new android.widget.LinearLayout(activity);panel.addView(row);
  float[] values={.4f,.65f,1f};String[] labels={"慢速","舒适","跟手"};
  android.widget.Button[] choices=new android.widget.Button[3];
  for(int i=0;i<3;i++){
   final int index=i;
   choices[i]=CastPanels.button(activity,labels[i],Math.abs(sensitivity-values[i])<.01);
   CastPanels.rowButton(row,choices[i],1,40);
   choices[i].setOnClickListener(v->{
    sensitivity=values[index];activity.getSharedPreferences("VirtualMouse",0).edit().putFloat("sensitivity",sensitivity).apply();
    for(int j=0;j<3;j++){choices[j].setBackground(CastPanels.bg(activity,j==index?0xff507964:0xffe2eee7,10));choices[j].setTextColor(j==index?-1:0xff365b4b);}
   });
  }
  CursorView.settings(activity,panel);
  android.widget.Switch game=new android.widget.Switch(activity);game.setText("游戏输入 · 相对鼠标 / 按住键盘");
  game.setChecked(activity.getSharedPreferences("VirtualMouse",0).getBoolean("game",false));panel.addView(game);
  game.setOnCheckedChangeListener((v,on)->{sink.action("release");activity.getSharedPreferences("VirtualMouse",0).edit().putBoolean("game",on).apply();});
  android.widget.Button done=CastPanels.button(activity,"完成",true);panel.addView(done,new android.widget.LinearLayout.LayoutParams(-1,dp(40)));
  android.app.Dialog dialog=CastPanels.show(activity,panel,400);CastPanels.remember(activity,dialog,"mouse");done.setOnClickListener(v->dialog.dismiss());
 }
 float wheel;
 float cursorX,cursorY;
 void follow(float x,float y){
  cursorX=x;cursorY=y;
  View parent=(View)getParent();if(parent==null)return;
  float left=x+dp(12),top=y+dp(12);
  setX(Math.max(0,Math.min(parent.getWidth()-getWidth(),left)));
  setY(Math.max(dp(40),Math.min(parent.getHeight()-getHeight(),top)));
 }
 float localY(float y){return small?y:y-142;}
 float dragX,dragY;
 VirtualMouse(Context context,Sink callback){
  super(context);sink=callback;sensitivity=context.getSharedPreferences("VirtualMouse",0).getFloat("sensitivity",.65f);density=getResources().getDisplayMetrics().density;
  setContentDescription("虚拟鼠标，中央圆心移动、独立左右键和中键、下方小圆钮滚动");
 }
 static VirtualMouse attach(FrameLayout box,Sink sink){
  VirtualMouse mouse=new VirtualMouse(box.getContext(),sink);
  FrameLayout.LayoutParams lp=new FrameLayout.LayoutParams(mouse.dp(216),mouse.dp(128),Gravity.LEFT|Gravity.TOP);
  lp.setMargins(0,0,mouse.dp(12),mouse.dp(12));box.addView(mouse,lp);
  box.post(()->mouse.follow(box.getWidth()*.5f,box.getHeight()*.5f));
  return mouse;
 }
 int dp(int n){return Math.round(n*density);}
 void color(int value){p.setColor(value);p.setStyle(Paint.Style.FILL);}
 void text(Canvas c,String value,float x,float y,int size){
  color(0xfff1f7f4);p.setTextSize(size);p.setTextAlign(Paint.Align.CENTER);c.drawText(value,x,y,p);
 }
 Path leftShape(){
  Path shape=new Path();
  shape.moveTo(69,174);
  shape.cubicTo(49,162,28,193,28,211);
  shape.cubicTo(28,231,47,259,68,249);
  shape.cubicTo(79,242,64,231,63,212);
  shape.cubicTo(62,194,81,183,69,174);
  shape.close();return shape;
 }
 void button(Canvas c,Path shape,boolean pressed){
  color(pressed?0xff9cd9bf:0xdde9eceb);
  p.setShadowLayer(2,0,1,0xaa000000);c.drawPath(shape,p);p.clearShadowLayer();
  p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(1.5f);p.setColor(0xff777f7b);c.drawPath(shape,p);
  p.setStyle(Paint.Style.FILL);
 }
 void circle(Canvas c,float x,float y,float radius,boolean pressed){
  color(pressed?0xff9cd9bf:0xdde9eceb);
  p.setShadowLayer(2,0,1,0xaa000000);c.drawCircle(x,y,radius,p);p.clearShadowLayer();
  p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(1.5f);p.setColor(0xff777f7b);c.drawCircle(x,y,radius,p);
  p.setStyle(Paint.Style.FILL);
 }
 protected void onDraw(Canvas canvas){
  canvas.save();canvas.scale(density,density);
  if(small){
   circle(canvas,108,22,18,false);
   color(0xff666e69);canvas.drawCircle(103,22,2,p);canvas.drawCircle(108,22,2,p);canvas.drawCircle(113,22,2,p);
  }else{
   canvas.translate(0,-142);
   // No enclosing panel: only the wheel and the mouse buttons are visible.
   Path left=leftShape();button(canvas,left,zones.containsValue(4));
   Matrix mirror=new Matrix();mirror.setScale(-1,1,108,210);
   Path right=new Path();left.transform(mirror,right);button(canvas,right,zones.containsValue(5));
   circle(canvas,108,210,28,zones.containsValue(6));
   circle(canvas,108,162,13,zones.containsValue(3));
   circle(canvas,108,258,12,zones.containsValue(1));
   color(0xff737c76);canvas.drawCircle(103,258,1.5f,p);canvas.drawCircle(108,258,1.5f,p);canvas.drawCircle(113,258,1.5f,p);
  }
  canvas.restore();
 }
 boolean inside(Path shape,float x,float y){
  Region region=new Region();region.setPath(shape,new Region(0,0,216,286));
  return region.contains((int)x,(int)y);
 }
 int zone(float x,float y){
  if(small)return Math.hypot(x-108,y-22)<=22?1:0;
  y+=142;
  if(Math.hypot(x-108,y-162)<17)return 3;
  Path left=leftShape();
  if(inside(left,x,y))return 4;
  Matrix mirror=new Matrix();mirror.setScale(-1,1,108,210);
  Path right=new Path();left.transform(mirror,right);
  if(inside(right,x,y))return 5;
  if(Math.hypot(x-108,y-210)<31)return 6;
  if(Math.hypot(x-108,y-258)<17)return 1;
  return 0;
 }
 void minimize(){
  sink.action("release");zones.clear();points.clear();moved.clear();small=!small;
  FrameLayout.LayoutParams lp=(FrameLayout.LayoutParams)getLayoutParams();
  lp.height=dp(small?44:128);setLayoutParams(lp);post(()->follow(cursorX,cursorY));invalidate();
 }
 void release(){
  if(zones.containsValue(4))sink.action("lift");
  sink.action("release");zones.clear();points.clear();moved.clear();
 }
 protected void onDetachedFromWindow(){release();super.onDetachedFromWindow();}
 protected void onVisibilityChanged(View view,int visibility){
  super.onVisibilityChanged(view,visibility);
  if(visibility!=VISIBLE&&sink!=null)release();
 }
 public boolean onTouchEvent(MotionEvent e){
  int a=e.getActionMasked(),idx=e.getActionIndex(),id=e.getPointerId(idx);
  if(a==MotionEvent.ACTION_CANCEL){release();return true;}
  if(a==MotionEvent.ACTION_DOWN||a==MotionEvent.ACTION_POINTER_DOWN){
   float x=e.getX(idx)/density,y=e.getY(idx)/density;
   int z=zone(x,y);if(a==MotionEvent.ACTION_DOWN&&z==0)return false;zones.put(id,z);points.put(id,new PointF(e.getRawX()-e.getX()+e.getX(idx),e.getRawY()-e.getY()+e.getY(idx)));
   if(z==4)sink.action("press");

   if(z==1){dragX=getTranslationX();dragY=getTranslationY();}
   invalidate();return true;
  }
  if(a==MotionEvent.ACTION_MOVE){
   for(int i=0;i<e.getPointerCount();i++){
    int key=e.getPointerId(i),z=zones.containsKey(key)?zones.get(key):0;
    PointF before=points.get(key);if(before==null)continue;
    float x=e.getRawX()-e.getX()+e.getX(i),y=e.getRawY()-e.getY()+e.getY(i),dx=x-before.x,dy=y-before.y;
    if(z==6){
     if(Math.hypot(dx,dy)>density)moved.add(key);
     points.put(key,new PointF(x,y));
     sink.move(dx*sensitivity,dy*sensitivity);
    }
    // The lower dot is a compact vertical wheel. It never moves the cursor.
    if(z==1&&!small&&Math.abs(dy)>12*density){
     sink.action(dy>0?"up":"down");moved.add(key);points.put(key,new PointF(x,y));
    }
   }
   return true;
  }
  if(a==MotionEvent.ACTION_UP||a==MotionEvent.ACTION_POINTER_UP){
   int z=zones.containsKey(id)?zones.get(id):0;PointF before=points.get(id);
   if(z==4)sink.action("lift");
   if(z==5)sink.action("right");
   if(z==3)sink.action("middle");
   if(z==1&&small&&!moved.contains(id)){minimize();return true;}
   if(z==6&&before!=null&&!moved.contains(id)){
    if(e.getEventTime()-lastTap<300){minimize();lastTap=0;return true;}
    lastTap=e.getEventTime();
   }
   zones.remove(id);points.remove(id);moved.remove(id);
   if(zones.isEmpty())sink.action("release");
   invalidate();
   return true;
  }
  return true;
 }
}
