package local.aircast;

import android.app.*;
import android.content.Context;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.view.*;
import android.widget.*;
import org.json.*;
import java.util.*;

/** Shared Aurora styling for compact desktop-viewer panels. */
final class CastPanels {
 static final java.util.WeakHashMap<Activity,Dialog> openPanels=new java.util.WeakHashMap<>();
 static final java.util.WeakHashMap<Activity,String> panelKinds=new java.util.WeakHashMap<>();
 static boolean toggleExisting(Activity a,String kind){
  Dialog previous=openPanels.get(a);
  boolean same=previous!=null&&previous.isShowing()&&kind.equals(panelKinds.get(a));
  if(previous!=null&&previous.isShowing())previous.dismiss();
  openPanels.remove(a);panelKinds.remove(a);
  return same;
 }
 static void remember(Activity a,Dialog dialog,String kind){
  openPanels.put(a,dialog);panelKinds.put(a,kind);
 }
 interface Input { void send(String action,String value,JSONArray mods); }
 static int dp(Context c,int n){return Math.round(n*c.getResources().getDisplayMetrics().density);}
 static GradientDrawable bg(Context c,int color,int radius){
  GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(c,radius));return d;
 }
 static LinearLayout panel(Context c,String title){
  LinearLayout p=new LinearLayout(c);p.setOrientation(1);p.setPadding(dp(c,16),dp(c,12),dp(c,16),dp(c,12));
  p.setBackground(bg(c,0xfff5f7f4,20));
  if(title!=null){TextView t=new TextView(c);t.setText(title);t.setTextColor(0xff234439);t.setTextSize(18);t.setTypeface(null,1);p.addView(t);}
  return p;
 }
 static Button button(Context c,String text,boolean primary){
  Button b=new Button(c);b.setText(text);b.setAllCaps(false);b.setTextSize(13);
  b.setTextColor(primary?Color.WHITE:0xff365b4b);b.setPadding(0,0,0,0);b.setMinWidth(0);b.setMinimumWidth(0);
  b.setBackground(bg(c,primary?0xff507964:0xffe2eee7,10));return b;
 }
 static void rowButton(LinearLayout row,Button button,float weight,int height){
  LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(0,dp(row.getContext(),height),weight);
  lp.setMargins(dp(row.getContext(),2),dp(row.getContext(),3),dp(row.getContext(),2),dp(row.getContext(),3));row.addView(button,lp);
 }
 static Dialog show(Activity a,LinearLayout content,int maxWidth){
  Dialog previous=openPanels.get(a);
  if(previous!=null&&previous.isShowing())previous.dismiss();
  Dialog d=new Dialog(a,android.R.style.Theme_Material_Light_Dialog_NoActionBar);
  remember(a,d,"other");
  ScrollView scroll=new ScrollView(a);scroll.setFillViewport(false);scroll.addView(content);
  d.setContentView(scroll);Window w=d.getWindow();
  w.setBackgroundDrawableResource(android.R.color.transparent);w.setGravity(Gravity.BOTTOM|Gravity.CENTER_HORIZONTAL);
  w.setDimAmount(.06f);w.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE|WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN);
  d.show();w.setLayout(Math.min(dp(a,maxWidth),a.getResources().getDisplayMetrics().widthPixels),-2);
  scroll.post(()->{int limit=(int)(a.getResources().getDisplayMetrics().heightPixels*.46f);if(scroll.getHeight()>limit)w.setLayout(Math.min(dp(a,maxWidth),a.getResources().getDisplayMetrics().widthPixels),limit);});
  return d;
 }
 static void keyboard(Activity a,Input input){
  if(toggleExisting(a,"keyboard"))return;
  LinearLayout p=panel(a,null),top=new LinearLayout(a);p.addView(top);
  EditText draft=new EditText(a);draft.setSingleLine();draft.setTextSize(14);draft.setTextColor(0xff263d33);
  draft.setHint("中文或整段文字");draft.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(256)});
  draft.setBackground(bg(a,Color.WHITE,8));top.addView(draft,new LinearLayout.LayoutParams(0,dp(a,38),1));
  Button send=button(a,"发送",true),toggle=button(a,"功能键",false),hide=button(a,"收起",false);
  for(Button b:new Button[]{send,toggle,hide}){LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(dp(a,60),dp(a,36));lp.leftMargin=dp(a,5);top.addView(b,lp);}
  Set<String> modifiers=new LinkedHashSet<>();Map<String,Button> modButtons=new HashMap<>();
  Runnable clear=()->{modifiers.clear();for(Button b:modButtons.values())b.setBackground(bg(a,0xffe2eee7,10));};
  send.setOnClickListener(v->{if(draft.length()>0){input.send("text",draft.getText().toString(),new JSONArray());draft.setText("");}});
  LinearLayout letters=new LinearLayout(a),functions=new LinearLayout(a);
  for(LinearLayout page:new LinearLayout[]{letters,functions}){page.setOrientation(1);p.addView(page);}
  String[][] pages={{"1 2 3 4 5 6 7 8 9 0 ⌫:back","Q W E R T Y U I O P","A S D F G H J K L ↵:enter","Z X C V B N M ,:Comma .:Dot /:Slash"},
                   {"Esc:esc F1 F2 F3 F4 F5 F6","F7 F8 F9 F10 F11 F12 Del","Caps Ins Home End PgUp PgDn Tab:tab","-:Minus =:Equal [:Open ]:Close ;:Semi ':Quote"}};
  for(int page=0;page<2;page++)for(String spec:pages[page])keys(a,page==0?letters:functions,spec,input,modifiers,modButtons,clear);
  functions.setVisibility(8);
  toggle.setOnClickListener(v->{boolean fn=functions.getVisibility()!=0;functions.setVisibility(fn?0:8);letters.setVisibility(fn?8:0);toggle.setText(fn?"字母":"功能键");});
  keys(a,p,"Ctrl Shift Alt Win 空格:Space ←:left ↑:up ↓:down →:right",input,modifiers,modButtons,clear);
  p.setFocusableInTouchMode(true);p.requestFocus();
  Dialog d=show(a,p,720);remember(a,d,"keyboard");
  if(a.getSharedPreferences("VirtualMouse",0).getBoolean("game",false)){
   d.getWindow().addFlags(WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL);
   d.getWindow().clearFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND);
   d.setCanceledOnTouchOutside(false);
  }
  hide.setOnClickListener(v->d.dismiss());d.setOnDismissListener(v->{clear.run();input.send("release-keys","",new JSONArray());});
 }
 static void keys(Activity a,LinearLayout parent,String spec,Input input,Set<String> mods,Map<String,Button> buttons,Runnable clear){
  LinearLayout row=new LinearLayout(a);parent.addView(row);
  for(String token:spec.split(" ")){
   String[] parts=token.split(":",2);String value=parts[parts.length-1];
   Button b=button(a,parts[0],false);
   int h=a.getResources().getDisplayMetrics().widthPixels>a.getResources().getDisplayMetrics().heightPixels?29:36;
   rowButton(row,b,value.equals("Space")?2.5f:parts[0].length()>2?1.4f:1,h);
   if(a.getSharedPreferences("VirtualMouse",0).getBoolean("game",false)){
    b.setOnTouchListener((v,event)->{
     int action=event.getActionMasked();
     if(action==MotionEvent.ACTION_DOWN){input.send("keydown",value,new JSONArray());b.setAlpha(.55f);return true;}
     if(action==MotionEvent.ACTION_UP||action==MotionEvent.ACTION_CANCEL){input.send("keyup",value,new JSONArray());b.setAlpha(1);return true;}
     return true;
    });continue;
   }
   if(value.equals("Win")){
    final boolean[] held={false},used={false};
    b.setOnTouchListener((v,event)->{
     int action=event.getActionMasked();
     if(action==MotionEvent.ACTION_DOWN){
      held[0]=true;used[0]=false;mods.add("Win");buttons.put("Win",b);
      b.setBackground(bg(a,0xff9dd8bc,10));return true;
     }
     if(action==MotionEvent.ACTION_UP||action==MotionEvent.ACTION_CANCEL){
      used[0]=!mods.contains("Win");
      if(action==MotionEvent.ACTION_UP&&held[0]&&!used[0])input.send("key","Win",new JSONArray());
      held[0]=false;mods.remove("Win");b.setBackground(bg(a,0xffe2eee7,10));return true;
     }
     return true;
    });
    continue;
   }
   b.setOnClickListener(v->{
    if(Arrays.asList("Ctrl","Shift","Alt","Win").contains(value)){
     if(!mods.remove(value))mods.add(value);buttons.put(value,b);
     b.setBackground(bg(a,mods.contains(value)?0xff9dd8bc:0xffe2eee7,10));
    }else{input.send("key",value,new JSONArray(mods));clear.run();}
   });
  }
 }
}
