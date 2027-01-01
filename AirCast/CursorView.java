package local.aircast;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.*;
import android.view.View;
import android.widget.*;

/** The drawing hotspot is positioned at the same coordinate sent to Windows. */
final class CursorView extends View implements SharedPreferences.OnSharedPreferenceChangeListener {
 final SharedPreferences prefs;
 final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
 float anchorX,anchorY,scale,hotX,hotY;
 int style,color;
 String role="arrow";
 CursorTheme theme;
 Bitmap[] frames;
 float themeEdge=32;
 float extentLeft=3,extentTop=3,extentRight=29,extentBottom=29;
 long started;

 CursorView(Context context,FrameLayout parent){
  super(context);
  prefs=context.getSharedPreferences("VirtualMouse",0);
  setVisibility(INVISIBLE);
  parent.addView(this,new FrameLayout.LayoutParams(1,1));
  refresh();
 }
 void position(float x,float y){
  anchorX=x;anchorY=y;
  setX(x-extentLeft*scale);setY(y-extentTop*scale);
 }
 void role(String value){
  if(value==null||value.equals(role))return;
  role=value;
  if(prefs.getInt("cursor-style",0)==3)refresh();
 }
 void refresh(){
  style=prefs.getInt("cursor-style",0);
  if(style==3){
   CursorTheme loaded=CursorImport.load(getContext(),role);
   if(loaded==null)style=0;
   else if(loaded!=theme){
    theme=loaded;frames=new Bitmap[theme.frames.length];themeEdge=1;
    for(int i=0;i<frames.length;i++){
     CursorTheme.Frame f=theme.frames[i];
     frames[i]=Bitmap.createBitmap(f.pixels,f.width,f.height,Bitmap.Config.ARGB_8888);
     themeEdge=Math.max(themeEdge,Math.max(f.width,f.height));
    }
    started=android.os.SystemClock.uptimeMillis();
   }
  }
  color=prefs.getInt("cursor-color",Color.WHITE);
  scale=getResources().getDisplayMetrics().density*prefs.getInt("cursor-size",28)/(style==3?themeEdge:32f);
  extentLeft=extentTop=style==2?16:3;
  extentRight=extentBottom=32-extentLeft;
  if(style==3){
   extentLeft=extentTop=extentRight=extentBottom=0;
   for(CursorTheme.Frame frame:theme.frames){
    extentLeft=Math.max(extentLeft,frame.hotX);extentTop=Math.max(extentTop,frame.hotY);
    extentRight=Math.max(extentRight,frame.width-frame.hotX);extentBottom=Math.max(extentBottom,frame.height-frame.hotY);
   }
  }
  android.view.ViewGroup.LayoutParams lp=getLayoutParams();
  int width=(int)Math.ceil((extentLeft+extentRight)*scale),height=(int)Math.ceil((extentTop+extentBottom)*scale);
  if(lp.width!=width||lp.height!=height){lp.width=width;lp.height=height;setLayoutParams(lp);}
  position(anchorX,anchorY);invalidate();
 }
 protected void onAttachedToWindow(){super.onAttachedToWindow();prefs.registerOnSharedPreferenceChangeListener(this);refresh();}
 protected void onDetachedFromWindow(){prefs.unregisterOnSharedPreferenceChangeListener(this);super.onDetachedFromWindow();}
 public void onSharedPreferenceChanged(SharedPreferences p,String key){if(key!=null&&key.startsWith("cursor-"))refresh();}
 protected void onDraw(Canvas canvas){
  if(style==3&&theme!=null){
   long total=0;for(int duration:theme.durations)total+=duration;
   long phase=(android.os.SystemClock.uptimeMillis()-started)%total;
   int step=0;
   while(step<theme.durations.length-1&&phase>=theme.durations[step])phase-=theme.durations[step++];
   int index=theme.sequence[step];CursorTheme.Frame frame=theme.frames[index];

   paint.setShader(null);paint.setAlpha(255);paint.setFilterBitmap(true);
   float left=(extentLeft-frame.hotX)*scale,top=(extentTop-frame.hotY)*scale;
   canvas.drawBitmap(frames[index],null,new RectF(left,top,left+frame.width*scale,top+frame.height*scale),paint);
   if(theme.sequence.length>1&&isShown())postInvalidateDelayed(Math.max(16,theme.durations[step]-phase));
   return;
  }
  canvas.save();canvas.scale(scale,scale);
  Path path=new Path();
  if(style==2){
   path.moveTo(16,4);path.lineTo(16,28);
   path.moveTo(4,16);path.lineTo(28,16);
  }else{
   path.moveTo(3,3);
   if(style==1){path.lineTo(11,28);path.lineTo(16,17);path.lineTo(28,12);}
   else{path.lineTo(3,25);path.lineTo(9,19);path.lineTo(14,29);path.lineTo(19,26);path.lineTo(14,17);path.lineTo(25,17);}
   path.close();
  }
  paint.setStrokeJoin(Paint.Join.ROUND);paint.setStrokeCap(Paint.Cap.ROUND);
  paint.setStyle(style==2?Paint.Style.STROKE:Paint.Style.FILL_AND_STROKE);
  paint.setStrokeWidth(3);
  paint.setColor(Color.luminance(color)>.5?0xff111111:Color.WHITE);canvas.drawPath(path,paint);
  paint.setStyle(style==2?Paint.Style.STROKE:Paint.Style.FILL);
  paint.setStrokeWidth(1);paint.setColor(color);canvas.drawPath(path,paint);
  canvas.restore();
 }
 static void settings(android.app.Activity activity,LinearLayout panel){
  SharedPreferences prefs=activity.getSharedPreferences("VirtualMouse",0);
  TextView title=new TextView(activity);title.setText("光标外观");title.setTextColor(0xff507964);
  panel.addView(title);
  Spinner styles=new Spinner(activity);
  java.util.ArrayList<String> names=new java.util.ArrayList<>(java.util.Arrays.asList("经典箭头","三角箭头","十字准星"));
  if(CursorImport.load(activity)!=null)names.add("自定义 · "+prefs.getString("cursor-name","已导入"));
  styles.setAdapter(new ArrayAdapter<String>(activity,android.R.layout.simple_spinner_dropdown_item,names));
  styles.setSelection(Math.min(names.size()-1,prefs.getInt("cursor-style",0)));
  Button chooseColor=CastPanels.button(activity,"调色盘",false);
  Button pickColor=CastPanels.button(activity,"吸色笔 · 从投屏取色",false);

  styles.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){
   public void onItemSelected(AdapterView<?> parent,View view,int pos,long id){
    prefs.edit().putInt("cursor-style",pos).apply();chooseColor.setEnabled(pos!=3);pickColor.setEnabled(pos!=3);
   }
   public void onNothingSelected(AdapterView<?> parent){}
  });
  panel.addView(styles);
  TextView sizeLabel=new TextView(activity);panel.addView(sizeLabel);
  SeekBar size=new SeekBar(activity);size.setMax(44);size.setProgress(prefs.getInt("cursor-size",28)-20);
  sizeLabel.setText("光标大小 · "+(size.getProgress()+20));
  size.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){
   public void onProgressChanged(SeekBar bar,int value,boolean user){
    sizeLabel.setText("光标大小 · "+(value+20));
    if(user)prefs.edit().putInt("cursor-size",value+20).apply();
   }
   public void onStartTrackingTouch(SeekBar bar){}
   public void onStopTrackingTouch(SeekBar bar){}
  });
  panel.addView(size);
  panel.addView(chooseColor);panel.addView(pickColor);
  chooseColor.setOnClickListener(v->CursorColor.show(activity));
  pickColor.setOnClickListener(v->CursorColor.pick(activity));
  Button file=CastPanels.button(activity,"选择自定义光标",false);panel.addView(file);
  file.setOnClickListener(v->CursorImport.choose(activity));
  TextView importHint=new TextView(activity);
  importHint.setText("整套主题选择文件夹，确认后自动匹配鼠标状态。");
  importHint.setTextColor(0xff507964);panel.addView(importHint);
  TextView hint=new TextView(activity);hint.setText("箭头尖端或准星中心就是点击位置。外观设置立即生效。");hint.setTextColor(0xff507964);panel.addView(hint);
 }
}
