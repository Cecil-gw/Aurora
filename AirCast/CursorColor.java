package local.aircast;

import android.app.*;
import android.content.*;
import android.graphics.*;
import android.os.*;
import android.view.*;
import android.widget.*;

final class CursorColor {
 interface Changed {void set(int color);}
 static final class Palette extends View {
  final Paint paint=new Paint(3);
  final float[] hsv=new float[3];
  final Changed changed;
  Palette(Context context,int color,Changed listener){super(context);Color.colorToHSV(color,hsv);changed=listener;setContentDescription("拖动选择颜色饱和度与亮度");}
  void hue(int value){hsv[0]=value;invalidate();changed.set(Color.HSVToColor(hsv));}
  protected void onDraw(Canvas c){
   paint.setShader(new LinearGradient(0,0,getWidth(),0,Color.WHITE,Color.HSVToColor(new float[]{hsv[0],1,1}),Shader.TileMode.CLAMP));c.drawRect(0,0,getWidth(),getHeight(),paint);
   paint.setShader(new LinearGradient(0,0,0,getHeight(),Color.TRANSPARENT,Color.BLACK,Shader.TileMode.CLAMP));c.drawRect(0,0,getWidth(),getHeight(),paint);
   paint.setShader(null);paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(3);paint.setColor(Color.WHITE);
   c.drawCircle(hsv[1]*getWidth(),(1-hsv[2])*getHeight(),8,paint);paint.setStyle(Paint.Style.FILL);
  }
  public boolean onTouchEvent(MotionEvent e){
   if(e.getActionMasked()==MotionEvent.ACTION_DOWN||e.getActionMasked()==MotionEvent.ACTION_MOVE||e.getActionMasked()==MotionEvent.ACTION_UP){
    getParent().requestDisallowInterceptTouchEvent(true);
    hsv[1]=Math.max(0,Math.min(1,e.getX()/getWidth()));hsv[2]=1-Math.max(0,Math.min(1,e.getY()/getHeight()));
    invalidate();changed.set(Color.HSVToColor(hsv));return true;
   }
   return true;
  }
 }
 static void show(Activity activity){
  android.content.SharedPreferences prefs=activity.getSharedPreferences("VirtualMouse",0);
  int[] selected={prefs.getInt("cursor-color",Color.WHITE)};
  LinearLayout panel=CastPanels.panel(activity,"选择光标颜色");
  TextView preview=new TextView(activity);preview.setGravity(Gravity.CENTER);preview.setPadding(0,10,0,10);panel.addView(preview);
  EditText hex=new EditText(activity);hex.setSingleLine(true);hex.setHint("#RRGGBB");
  Changed update=color->{selected[0]=color;preview.setText(String.format("#%06X",color&0xffffff));preview.setBackgroundColor(color);preview.setTextColor(Color.luminance(color)>.5?Color.BLACK:Color.WHITE);hex.setText(String.format("#%06X",color&0xffffff));};
  Palette palette=new Palette(activity,selected[0],update);
  panel.addView(palette,new LinearLayout.LayoutParams(-1,CastPanels.dp(activity,170)));
  TextView hueLabel=new TextView(activity);hueLabel.setText("色相");panel.addView(hueLabel);
  SeekBar hue=new SeekBar(activity);hue.setMax(359);hue.setProgress((int)palette.hsv[0]);hue.setContentDescription("色相");
  hue.setProgressTintList(android.content.res.ColorStateList.valueOf(0xff507964));
  hue.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){
   public void onProgressChanged(SeekBar bar,int value,boolean user){if(user)palette.hue(value);}
   public void onStartTrackingTouch(SeekBar bar){}
   public void onStopTrackingTouch(SeekBar bar){}
  });panel.addView(hue);
  LinearLayout swatches=new LinearLayout(activity);panel.addView(swatches);
  for(int color:new int[]{Color.WHITE,Color.BLACK,0xfff05f65,0xffffc857,0xff30b795,0xff409cff,0xffbd79ef}){
   Button button=new Button(activity);button.setBackground(CastPanels.bg(activity,color,8));button.setContentDescription(String.format("颜色 #%06X",color&0xffffff));
   CastPanels.rowButton(swatches,button,1,32);
   button.setOnClickListener(v->{Color.colorToHSV(color,palette.hsv);hue.setProgress((int)palette.hsv[0]);palette.invalidate();update.set(color);});
  }
  Button input=CastPanels.button(activity,"输入颜色值",false);panel.addView(input);hex.setVisibility(View.GONE);panel.addView(hex);
  input.setOnClickListener(v->hex.setVisibility(hex.getVisibility()==View.VISIBLE?View.GONE:View.VISIBLE));
  LinearLayout actions=new LinearLayout(activity);panel.addView(actions);
  Button cancel=CastPanels.button(activity,"取消",false),apply=CastPanels.button(activity,"应用",true);
  CastPanels.rowButton(actions,cancel,1,40);CastPanels.rowButton(actions,apply,1,40);
  update.set(selected[0]);
  Dialog dialog=CastPanels.show(activity,panel,400);
  cancel.setOnClickListener(v->dialog.dismiss());
  apply.setOnClickListener(v->{
   String value=hex.getText().toString().trim();
   if(!value.matches("#[0-9a-fA-F]{6}")){hex.setVisibility(View.VISIBLE);hex.setError("请输入六位颜色值，例如 #00CC88");return;}
   prefs.edit().putInt("cursor-color",Color.parseColor(value)).apply();dialog.dismiss();
  });
 }
 static void pick(Activity activity){
  View video=null;
  if(activity instanceof UsbDesktop)video=((UsbDesktop)activity).picture;
  else if(Remote.current!=null&&Remote.current.ui==activity)video=Remote.current.renderer;
  if(video==null||video.getWidth()<1||video.getHeight()<1){
   Toast.makeText(activity,"请先连接电脑桌面投屏",Toast.LENGTH_SHORT).show();return;
  }
  final View source=video;
  Dialog panel=CastPanels.openPanels.get(activity);if(panel!=null)panel.dismiss();
  View decor=activity.getWindow().getDecorView();
  decor.postDelayed(()->{
   if(activity.isFinishing()||activity.isDestroyed())return;
   if(source.getWidth()<1||source.getHeight()<1)return;
   Bitmap image=Bitmap.createBitmap(source.getWidth(),source.getHeight(),Bitmap.Config.ARGB_8888);
   try{
    Surface surface;
    boolean owned=source instanceof TextureView;
    if(owned){
     android.graphics.SurfaceTexture texture=((TextureView)source).getSurfaceTexture();
     if(texture==null){image.recycle();return;}
     surface=new Surface(texture);
    }else surface=((SurfaceView)source).getHolder().getSurface();
    PixelCopy.request(surface,image,result->{
     if(owned)surface.release();
     if(result!=PixelCopy.SUCCESS||activity.isFinishing()||activity.isDestroyed()){
      image.recycle();Toast.makeText(activity,"暂时无法取色，请等待投屏画面出现后重试",Toast.LENGTH_LONG).show();return;
     }
     Dialog picker=new Dialog(activity,android.R.style.Theme_Material_Light_NoActionBar_Fullscreen);
     FrameLayout box=new FrameLayout(activity);ImageView view=new ImageView(activity);
     view.setBackgroundColor(Color.BLACK);view.setScaleType(ImageView.ScaleType.FIT_CENTER);view.setImageBitmap(image);box.addView(view,new FrameLayout.LayoutParams(-1,-1));
     TextView hint=new TextView(activity);hint.setText("点选画面颜色 · 返回取消");hint.setTextColor(Color.WHITE);hint.setBackgroundColor(0xb0000000);hint.setPadding(18,14,18,14);
     FrameLayout.LayoutParams hintLp=new FrameLayout.LayoutParams(-2,-2,Gravity.TOP|Gravity.CENTER_HORIZONTAL);hintLp.topMargin=CastPanels.dp(activity,16);box.addView(hint,hintLp);
     view.setOnTouchListener((v,e)->{
      if(e.getActionMasked()==MotionEvent.ACTION_UP){
       float scale=Math.min(view.getWidth()/(float)image.getWidth(),view.getHeight()/(float)image.getHeight());
       float left=(view.getWidth()-image.getWidth()*scale)/2,top=(view.getHeight()-image.getHeight()*scale)/2;
       float px=(e.getX()-left)/scale,py=(e.getY()-top)/scale;
       if(px<0||py<0||px>=image.getWidth()||py>=image.getHeight())return true;
       int x=(int)px,y=(int)py;
       int color=image.getPixel(x,y)|0xff000000;
       activity.getSharedPreferences("VirtualMouse",0).edit().putInt("cursor-color",color).apply();
       picker.dismiss();Toast.makeText(activity,String.format("已选取 #%06X",color&0xffffff),Toast.LENGTH_SHORT).show();
      }
      return true;
     });
     picker.setContentView(box);picker.getWindow().getDecorView().setSystemUiVisibility(5894);
     picker.setOnDismissListener(d->{view.setImageDrawable(null);image.recycle();});picker.show();picker.getWindow().setLayout(-1,-1);
    },new Handler(Looper.getMainLooper()));
   }catch(Exception ex){image.recycle();Toast.makeText(activity,"当前画面暂时无法取色",Toast.LENGTH_SHORT).show();}
  },180);
 }
}
