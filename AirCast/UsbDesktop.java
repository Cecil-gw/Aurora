package local.aircast;

import android.app.*;
import android.os.*;
import android.view.*;
import android.widget.*;
import android.media.*;
import org.json.*;
import okhttp3.*;
import okio.ByteString;
import java.nio.ByteBuffer;
import java.util.concurrent.*;

/** Local USB viewer. The desktop endpoint is reached only through adb reverse. */
public class UsbDesktop extends Activity implements TextureView.SurfaceTextureListener {
 final Handler main=new Handler(Looper.getMainLooper());
 final ArrayBlockingQueue<byte[]> video=new ArrayBlockingQueue<>(8);
 final ArrayBlockingQueue<byte[]> audio=new ArrayBlockingQueue<>(8);
 volatile boolean closed,muted;
 volatile Surface surface;
 final Object videoLock=new Object();
 final UsbVideoPackets packets=new UsbVideoPackets();
 boolean waitingKeyframe=true;
 volatile int width,height,sampleRate=48000,channels=2;
 volatile int generation;
 MediaCodec decoder;
 android.media.AudioTrack speaker;
 WebSocket socket;
 OkHttpClient client;
 TextView status;
 TextureView picture;
 LinearLayout root;
 VirtualMouse mouse;
 CursorView arrow;
 int oldVolume;
 boolean held;
 float downX,downY,x=.5f,y=.5f,lastScroll;
 boolean multi,moved;
 long downAt,lastMove,lastVirtualMove;
 final java.util.Map<String,Button> modButtons=new java.util.HashMap<>();
 final java.util.Set<String> mods=new java.util.LinkedHashSet<>();

 void send(String text){if(socket!=null&&!closed)socket.send(text);}
 void event(String action){
  try{send(new JSONObject().put("action",action).put("x",x).put("y",y).toString());}catch(Exception ignored){}
 }
 void release(){
  if(held){send("release");held=false;}
 }
 protected void onActivityResult(int request,int code,android.content.Intent intent){
  super.onActivityResult(request,code,intent);
  CursorImport.result(this,request,code,intent);
 }
 protected void onNewIntent(android.content.Intent intent){
  super.onNewIntent(intent);
  int port=intent.getIntExtra("port",0);
  String token=intent.getStringExtra("token");
  if(port<1024||port>65535||token==null||!token.matches("[a-f0-9]{64}"))return;
  if(port==getIntent().getIntExtra("port",0)&&token.equals(getIntent().getStringExtra("token")))return;
  setIntent(intent);
  recreate();
 }
 public void onCreate(Bundle state){
  super.onCreate(state);
  getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
  getWindow().getDecorView().setSystemUiVisibility(5894);
  oldVolume=getVolumeControlStream();setVolumeControlStream(AudioManager.STREAM_MUSIC);
  FrameLayout full=new FrameLayout(this);
  full.setBackgroundColor(0xff101514);
  root=new LinearLayout(this);root.setOrientation(1);root.setBackgroundColor(0xff101514);
  status=new TextView(this);status.setTextColor(-1);status.setText("USB 桌面连接");status.setGravity(Gravity.CENTER);
  FrameLayout area=new FrameLayout(this);full.addView(area,new FrameLayout.LayoutParams(-1,-1));
  picture=new TextureView(this);area.addView(picture,new FrameLayout.LayoutParams(-1,-1,Gravity.CENTER));
  picture.setOpaque(true);
  arrow=new CursorView(this,area);
  area.addView(status,new FrameLayout.LayoutParams(-2,-2,Gravity.CENTER));
  picture.addOnLayoutChangeListener((v,a,b,c,d,e,f,g,h)->arrow.position(picture.getLeft()+x*picture.getWidth(),picture.getTop()+y*picture.getHeight()));
  picture.setSurfaceTextureListener(this);
  area.addOnLayoutChangeListener((v,a,b,c,d,e,f,g,h)->fit());
  mouse=VirtualMouse.attach(area,new VirtualMouse.Sink(){
   public void action(String action){if(action.equals("release"))send("release");else event(action);}
   public void move(float dx,float dy){
    if(UsbDesktop.this.getSharedPreferences("VirtualMouse",0).getBoolean("game",false)){
     try{send(new JSONObject().put("action","relative").put("dx",dx).put("dy",dy).toString());}catch(Exception ignored){}return;
    }

    x=Math.max(0,Math.min(1,x+dx/Math.max(1,picture.getWidth())));
    y=Math.max(0,Math.min(1,y+dy/Math.max(1,picture.getHeight())));
    lastVirtualMove=SystemClock.uptimeMillis();
    arrow.position(picture.getLeft()+x*picture.getWidth(),picture.getTop()+y*picture.getHeight());arrow.setVisibility(0);
    mouse.follow(picture.getLeft()+x*picture.getWidth(),picture.getTop()+y*picture.getHeight());
    event("move");
   }
  });
  LinearLayout bar=new LinearLayout(this);bar.setBackgroundColor(0xc0303933);
  int barWidth=Math.min(getResources().getDisplayMetrics().widthPixels,(int)(480*getResources().getDisplayMetrics().density));
  FrameLayout.LayoutParams barLp=new FrameLayout.LayoutParams(barWidth,(int)(38*getResources().getDisplayMetrics().density),Gravity.TOP|Gravity.CENTER_HORIZONTAL);
  full.addView(bar,barLp);
  add(bar,"切屏",()->{release();send("next-display");});
  add(bar,"参数",()->options());
  Button mouseButton=add(bar,"鼠标",()->mouse.settings());
  add(bar,"键盘",()->keyboard());
  Button mute=add(bar,"静音",()->{});
  mute.setOnClickListener(v->{muted=!muted;mute.setText(muted?"声音":"静音");});
  add(bar,"断开",()->finish());
  setContentView(full);
  picture.setOnTouchListener((v,event)->touch(v,event));
  int port=getIntent().getIntExtra("port",0);
  String token=getIntent().getStringExtra("token");
  if(port<1024||port>65535||token==null||!token.matches("[a-f0-9]{64}")){finish();return;}
  new AlertDialog.Builder(this).setTitle("接收并控制电脑桌面？")
   .setMessage("连接来自已授权 USB 调试的电脑。确认后可查看桌面、听声音并操作电脑。数据通过 USB 传输。")
   .setNegativeButton("取消",(d,w)->finish()).setOnCancelListener(d->finish())
   .setPositiveButton("连接",(d,w)->connect(port,token)).show();
 }
 Button add(LinearLayout row,String text,Runnable action){
  Button b=new Button(this);b.setText(text);b.setTextSize(13);b.setPadding(0,0,0,0);
  b.setMinWidth(0);b.setMinimumWidth(0);
  row.addView(b,new LinearLayout.LayoutParams(0,-2,1));b.setOnClickListener(v->action.run());return b;
 }
 void fit(){
  if(width<=0||height<=0||picture.getParent()==null)return;
  View parent=(View)picture.getParent();
  if(parent.getWidth()==0||parent.getHeight()==0)return;
  float scale=Math.min(parent.getWidth()/(float)width,parent.getHeight()/(float)height);
  FrameLayout.LayoutParams lp=(FrameLayout.LayoutParams)picture.getLayoutParams();
  int w=Math.max(1,Math.round(width*scale)),h=Math.max(1,Math.round(height*scale));
  if(lp.width!=w||lp.height!=h){lp.width=w;lp.height=h;picture.setLayoutParams(lp);}
 }
 void connect(int port,String token){
  client=new OkHttpClient.Builder().pingInterval(10,TimeUnit.SECONDS).build();
  socket=client.newWebSocket(new Request.Builder().url("ws://127.0.0.1:"+port+"/usb?token="+token).build(),new WebSocketListener(){
   public void onOpen(WebSocket ws,Response response){socket=ws;send("accept");}
   public void onMessage(WebSocket ws,String text){
    try{
     JSONObject msg=new JSONObject(text);
     if(msg.getString("type").equals("video")){
      getSharedPreferences("LastConnection",0).edit().putString("mode","usb-desktop")
       .putInt("usb-port",port).putString("usb-token",token).apply();
      int nextWidth=msg.getInt("width"),nextHeight=msg.getInt("height");
      synchronized(videoLock){
       if(width!=nextWidth||height!=nextHeight){
        width=nextWidth;height=nextHeight;generation++;waitingKeyframe=true;video.clear();
       }
      }
      main.post(()->{status.setText("正在解码桌面画面…");fit();});
     }else if(msg.getString("type").equals("cursor")){
      float cx=(float)msg.getDouble("x"),cy=(float)msg.getDouble("y");
      String shape=msg.optString("shape","arrow");
      main.post(()->{
       boolean inside=cx>=0&&cx<=1&&cy>=0&&cy<=1;
       if(inside)arrow.role(shape);
       boolean localDrag=mouse.zones.containsValue(6)&&!getSharedPreferences("VirtualMouse",0).getBoolean("game",false);
       if(localDrag||SystemClock.uptimeMillis()-lastVirtualMove<100)return;
       arrow.setVisibility(inside?View.VISIBLE:View.INVISIBLE);
       if(inside)arrow.position(picture.getLeft()+cx*picture.getWidth(),picture.getTop()+cy*picture.getHeight());
       if(cx>=0&&cx<=1&&cy>=0&&cy<=1&&!mouse.zones.containsValue(6)){x=cx;y=cy;mouse.follow(picture.getLeft()+cx*picture.getWidth(),picture.getTop()+cy*picture.getHeight());}
      });
     }else if(msg.getString("type").equals("audio")){
      sampleRate=msg.getInt("rate");channels=msg.getInt("channels");
     }
    }catch(Exception ex){main.post(()->status.setText("参数接收失败"));}
   }
   public void onMessage(WebSocket ws,ByteString bytes){
    byte[] all=bytes.toByteArray();if(all.length<2)return;
    if(all[0]=='V'){
     byte[] frame;
     synchronized(videoLock){
      frame=packets.resume(all,waitingKeyframe);
      if(surface==null||!surface.isValid()||frame==null)return;
      waitingKeyframe=false;
     }
     try{
      if(!video.offer(frame,2,TimeUnit.SECONDS)&&surface!=null)ws.close(1000,"decoder overloaded");
     }catch(InterruptedException ex){Thread.currentThread().interrupt();ws.cancel();}
    }else if(all[0]=='A'){
     byte[] data=java.util.Arrays.copyOfRange(all,1,all.length);
     if(!audio.offer(data)){audio.poll();audio.offer(data);}
    }
   }
   public void onClosing(WebSocket ws,int code,String reason){ws.close(code==1005?1000:code,null);disconnected("USB 投屏已结束");}
   public void onFailure(WebSocket ws,Throwable ex,Response response){disconnected("USB 连接中断，请在电脑重新连接");}
   public void onClosed(WebSocket ws,int code,String reason){disconnected("decoder overloaded".equals(reason)?"手机解码超时，请降低帧率或分辨率后重连":"USB 已断开，请从电脑重新连接");}
  });
  new Thread(()->decode(),"UsbVideo").start();
  new Thread(()->play(),"UsbAudio").start();
 }
 void disconnected(String text){
  main.post(()->{if(!closed&&!isFinishing()){release();closed=true;picture.setVisibility(View.INVISIBLE);Toast.makeText(this,text,Toast.LENGTH_SHORT).show();finish();}});
 }
 void decode(){
  int current=-1;
  boolean firstFrame=true;
  byte[] pending=null;
  MediaCodec.BufferInfo info=new MediaCodec.BufferInfo();
  try{
   while(!closed){
    Surface target=surface;
    int nextGeneration=generation;
    if(target==null||!target.isValid()||width<=0){
     if(decoder!=null){decoder.stop();decoder.release();decoder=null;}
     pending=null;Thread.sleep(20);continue;
    }
    try{
     if(decoder==null||current!=nextGeneration){
      pending=null;firstFrame=true;
      if(decoder!=null){decoder.stop();decoder.release();}
      decoder=MediaCodec.createDecoderByType("video/avc");
      MediaFormat format=MediaFormat.createVideoFormat("video/avc",width,height);
      format.setInteger(MediaFormat.KEY_MAX_INPUT_SIZE,8388608);
      decoder.configure(format,target,null,0);decoder.start();current=nextGeneration;
     }
     if(pending==null)pending=video.poll(4,TimeUnit.MILLISECONDS);
     if(pending!=null){
      int index=decoder.dequeueInputBuffer(2000);
      if(index>=0){
       ByteBuffer input=decoder.getInputBuffer(index);
       int length=pending.length-1;
       if(input.remaining()<length)throw new IllegalStateException("frame too large");
       input.clear();input.put(pending,1,length);
       decoder.queueInputBuffer(index,0,length,System.nanoTime()/1000,0);
       pending=null;
      }
     }
     int newest=-1,index;
     while((index=decoder.dequeueOutputBuffer(info,0))>=0){
      if(newest>=0)decoder.releaseOutputBuffer(newest,false);
      newest=index;
     }
     if(newest>=0){
      decoder.releaseOutputBuffer(newest,true);
      if(firstFrame){firstFrame=false;main.post(()->status.setVisibility(View.GONE));}
     }
    }catch(Exception ex){
     if(target!=surface||!target.isValid()||nextGeneration!=generation){
      pending=null;continue;
     }
     throw ex;
    }
   }
  }catch(Exception ex){if(!closed){disconnected("手机视频解码失败，请重新连接");if(socket!=null)socket.close(1000,"decoder failed");}}
  finally{if(decoder!=null){try{decoder.stop();decoder.release();}catch(Exception ignored){}decoder=null;}}
 }
 void play(){
  try{
   while(!closed){
    byte[] data=audio.poll(100,TimeUnit.MILLISECONDS);if(data==null)continue;
    if(speaker==null){
     int mask=channels==1?AudioFormat.CHANNEL_OUT_MONO:AudioFormat.CHANNEL_OUT_STEREO;
     int size=Math.max(sampleRate*channels/5,android.media.AudioTrack.getMinBufferSize(sampleRate,mask,AudioFormat.ENCODING_PCM_16BIT));
     speaker=new android.media.AudioTrack.Builder()
      .setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_MOVIE).build())
      .setAudioFormat(new AudioFormat.Builder().setSampleRate(sampleRate).setChannelMask(mask).setEncoding(AudioFormat.ENCODING_PCM_16BIT).build())
      .setBufferSizeInBytes(size).setTransferMode(android.media.AudioTrack.MODE_STREAM).build();
     speaker.play();
    }
    speaker.setVolume(muted?0:1);speaker.write(data,0,data.length,android.media.AudioTrack.WRITE_BLOCKING);
   }
  }catch(Exception ignored){}
  finally{if(speaker!=null){speaker.release();speaker=null;}}
 }
 boolean touch(View view,MotionEvent e){
  if(mouse!=null&&mouse.getVisibility()==0)return true;
  int action=e.getActionMasked();
  if(action==MotionEvent.ACTION_CANCEL){release();return true;}
  if(action==MotionEvent.ACTION_DOWN){
   release();x=e.getX()/view.getWidth();y=e.getY()/view.getHeight();
   downX=e.getX();downY=e.getY();downAt=e.getEventTime();multi=moved=false;
   event("press");held=true;return true;
  }
  if(action==MotionEvent.ACTION_POINTER_DOWN){
   release();multi=true;lastScroll=(e.getY()+e.getY(1))/2;return true;
  }
  if(multi){
   if(action==MotionEvent.ACTION_MOVE&&e.getPointerCount()==2){
    float cy=(e.getY()+e.getY(1))/2;
    if(Math.abs(cy-lastScroll)>24){event(cy>lastScroll?"up":"down");lastScroll=cy;moved=true;}
   }
   if(action==MotionEvent.ACTION_UP&&!moved&&e.getEventTime()-downAt<400)event("right");
   return true;
  }
  x=Math.max(0,Math.min(1,e.getX()/view.getWidth()));y=Math.max(0,Math.min(1,e.getY()/view.getHeight()));
  if(action==MotionEvent.ACTION_MOVE&&e.getEventTime()-lastMove>12){event("move");lastMove=e.getEventTime();}
  if(action==MotionEvent.ACTION_UP){event("lift");held=false;}
  return true;
 }
 void options(){
  LinearLayout panel=CastPanels.panel(this,"投屏参数");
  int[][] values={{0,15,24,30,45,60},{0,960,1280,1600,1920,2560,3840},{0,1,2,4,6,8,12,16,24,32,50}};
  String[] labels={"目标帧率 FPS","画面长边 px","码率上限 Mbps"};Spinner[] combos=new Spinner[3];
  for(int i=0;i<3;i++){
   TextView label=new TextView(this);label.setText(labels[i]);label.setTextColor(0xff507964);label.setTextSize(13);label.setPadding(0,CastPanels.dp(this,8),0,0);panel.addView(label);
   Spinner combo=new Spinner(this);java.util.List<String> names=new java.util.ArrayList<>();
   for(int value:values[i])names.add(value==0?"自动":String.valueOf(value));
   combo.setAdapter(new ArrayAdapter<String>(this,android.R.layout.simple_spinner_dropdown_item,names));
   combo.setSelection(Math.min(values[i].length-1,getPreferences(0).getInt("usb-option-"+i,0)));
   combo.setBackground(CastPanels.bg(this,0xffffffff,10));
   combos[i]=combo;panel.addView(combo,new LinearLayout.LayoutParams(-1,CastPanels.dp(this,40)));
  }
  LinearLayout actions=new LinearLayout(this);panel.addView(actions);
  Button cancel=CastPanels.button(this,"取消",false),apply=CastPanels.button(this,"应用",true);
  CastPanels.rowButton(actions,cancel,1,38);CastPanels.rowButton(actions,apply,1,38);
  Dialog dialog=CastPanels.show(this,panel,480);
  cancel.setOnClickListener(v->dialog.dismiss());
  apply.setOnClickListener(v->{JSONArray data=new JSONArray();for(int i=0;i<3;i++){data.put(values[i][combos[i].getSelectedItemPosition()]);getPreferences(0).edit().putInt("usb-option-"+i,combos[i].getSelectedItemPosition()).apply();}send("options:"+data);dialog.dismiss();});

 }
 void key(String value,boolean text){
  try{
   JSONObject data=new JSONObject().put("action",text?"text":"key").put("value",value);
   if(!text)data.put("mods",new JSONArray(mods));
   send("kbd:"+data);mods.clear();for(Button b:modButtons.values())b.setAlpha(1);
  }catch(Exception ignored){}
 }
 void keyboard(){
  CastPanels.keyboard(this,(action,value,modifiers)->{
   try{send("kbd:"+new JSONObject().put("action",action).put("value",value).put("mods",modifiers));}catch(Exception ignored){}
  });
 }
 public void onSurfaceTextureAvailable(android.graphics.SurfaceTexture texture,int width,int height){
  synchronized(videoLock){video.clear();waitingKeyframe=true;generation++;surface=new Surface(texture);}
  send("keyframe");
 }
 public void onSurfaceTextureSizeChanged(android.graphics.SurfaceTexture texture,int width,int height){}
 public void onSurfaceTextureUpdated(android.graphics.SurfaceTexture texture){}
 public boolean onSurfaceTextureDestroyed(android.graphics.SurfaceTexture texture){
  release();
  synchronized(videoLock){
   Surface previous=surface;surface=null;generation++;waitingKeyframe=true;video.clear();
   if(previous!=null)previous.release();
  }
  return true;
 }
 protected void onDestroy(){
  release();closed=true;if(socket!=null)socket.close(1000,"closed");
  if(client!=null){client.dispatcher().executorService().shutdown();client.connectionPool().evictAll();}
  setVolumeControlStream(oldVolume);super.onDestroy();
 }
}
