package local.aircast;
import android.content.Intent;
import android.media.projection.*;
import android.os.*;
import android.widget.*;
import android.util.DisplayMetrics;
import android.view.WindowManager;
import java.io.*;
import java.util.*;
import java.security.*;
import java.security.cert.*;
import javax.net.ssl.*;
import org.json.*;
import org.webrtc.*;
import okhttp3.*;

final class Remote extends WebSocketListener implements PeerConnection.Observer, SdpObserver {
 static Remote current;
 boolean desktop;
 String pairingCode,checkCode;
 String initialCode;
 String signedOffer(String sdp)throws Exception{
  KeyStore keys=KeyStore.getInstance("AndroidKeyStore");
  keys.load(null);
  String alias="smartcast-viewer-v1";
  if(!keys.containsAlias(alias)){
   KeyPairGenerator gen=KeyPairGenerator.getInstance("EC","AndroidKeyStore");
   gen.initialize(new android.security.keystore.KeyGenParameterSpec.Builder(alias,
    android.security.keystore.KeyProperties.PURPOSE_SIGN)
    .setAlgorithmParameterSpec(new java.security.spec.ECGenParameterSpec("secp256r1"))
    .setDigests("SHA-256").build());
   gen.generateKeyPair();
  }
  Signature signer=Signature.getInstance("SHA256withECDSA");
  signer.initSign((PrivateKey)keys.getKey(alias,null));
  signer.update(("SmartCast-view-v1|"+pairingCode+"|"+checkCode+"|"+sdp).getBytes("UTF-8"));
  return sdp+"a=x-smartcast-view:"+Base64.getEncoder().encodeToString(keys.getCertificate(alias).getPublicKey().getEncoded())
    +"."+Base64.getEncoder().encodeToString(signer.sign())+"\r\n";
 }
 VirtualMouse mouse;
 DesktopPointer pointer;
 SurfaceViewRenderer renderer;
 android.app.Dialog viewer;
 VideoTrack incoming;
 AudioTrack incomingAudio;
 org.webrtc.audio.JavaAudioDeviceModule audioDevice;
 boolean audioMuted;
 int previousVolumeStream;
 boolean volumeStreamChanged;
 android.app.Dialog keyboard;
 android.widget.EditText draft;
 boolean sending;
 void sendKey(String action,String value){
  if(sending||closed||value.isEmpty()||control.state()!=DataChannel.State.OPEN)return;
  try{
   String data="kbd:"+new JSONObject().put("action",action).put("value",value);
   sending=control.send(new DataChannel.Buffer(java.nio.charset.StandardCharsets.UTF_8.encode(data),false));
   if(sending){
    draft.setFocusable(false);
    main.postDelayed(keyTimeout,4000);
   }else draft.setError("连接繁忙，请重试");
  }catch(Exception e){draft.setError("输入失败");}
 }
 final Runnable keyTimeout=()->keyResult(false);
 void keyResult(boolean ok){
  if(!sending||closed)return;
  sending=false;main.removeCallbacks(keyTimeout);
  draft.setFocusableInTouchMode(true);
  if(ok)draft.setText("");else draft.setError("未确认输入，请检查电脑端版本及光标位置");
  draft.requestFocus();
 }
 boolean vkReady;
 final Map<String,Button> modifiers=new LinkedHashMap<>();
 void clearModifiers(){
  for(Button b:modifiers.values())b.setBackground(ui.rounded(0xffdceae6,8));
  modifiers.clear();
 }
 void keyPress(String key,Button button){
  if(key.equals("收起")){keyboard.dismiss();return;}
  if(!vkReady){draft.setError("完整键盘需要更新电脑端");return;}
  if(Arrays.asList("Ctrl","Alt","Shift","Win").contains(key)){
   boolean off=modifiers.remove(key)!=null;
   if(!off)modifiers.put(key,button);
   button.setBackground(ui.rounded(off?0xffdceae6:0xff78d9bb,8));return;
  }
  try{
   JSONObject data=new JSONObject().put("action","key").put("value",key)
    .put("mods",new JSONArray(modifiers.keySet()));
   if(!pointer.send("vk:"+data))draft.setError("连接繁忙，请重试");
  }catch(Exception ex){draft.setError("按键发送失败");}
  clearModifiers();
 }
 void keyRow(LinearLayout panel,String spec){
  LinearLayout row=new LinearLayout(ui);panel.addView(row);
  for(String token:spec.split(" ")){
   String[] parts=token.split(":",2);
   Button button=new Button(ui);button.setAllCaps(false);button.setText(parts[0]);
   String key=parts[parts.length-1];
   button.setTextColor(0xff173d36);button.setTextSize(14);button.setPadding(0,0,0,0);
   button.setMinWidth(0);button.setMinimumWidth(0);
   button.setBackground(ui.rounded(parts[0].length()>1?0xffdceae6:0xffffffff,8));
   LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(0,ui.dp(39),key.equals("Space")?3:parts[0].length()>2?1.55f:1);
   lp.setMargins(ui.dp(2),ui.dp(2),ui.dp(2),ui.dp(2));row.addView(button,lp);
   button.setOnClickListener(v->keyPress(key,button));
  }
 }
 void showKeys(){
  if(closed||incoming==null||control.state()!=DataChannel.State.OPEN)return;
  CastPanels.keyboard(ui,(action,value,mods)->{
   try{pointer.send("vk:"+new JSONObject().put("action",action).put("value",value).put("mods",mods));}catch(Exception ignored){}
  });
 }
 final String[] modes={"auto","quality","smooth"};
 final String[] labels={"自动匹配","画质优先","流畅优先"};
 android.widget.Button quality;
 int selection;
 void sendMode(){
  if(closed||control==null||control.state()!=DataChannel.State.OPEN)return;
  android.util.DisplayMetrics dm=ui.getResources().getDisplayMetrics();
  String msg="mode:"+modes[selection]+":"+Math.max(dm.widthPixels,dm.heightPixels);
  control.send(new DataChannel.Buffer(java.nio.charset.StandardCharsets.UTF_8.encode(msg),false));
 }
 void showDesktop(){
  viewer=new android.app.Dialog(ui,android.R.style.Theme_Material_NoActionBar_Fullscreen);
  renderer=new SurfaceViewRenderer(ui);
  renderer.init(egl.getEglBaseContext(),new RendererCommon.RendererEvents(){
   public void onFirstFrameRendered(){main.post(()->{if(!closed)viewer.findViewById(android.R.id.content).findViewWithTag("verify").setVisibility(8);});}
   public void onFrameResolutionChanged(int w,int h,int rotation){}
  });
  renderer.setScalingType(RendererCommon.ScalingType.SCALE_ASPECT_FIT);
  renderer.setKeepScreenOn(true);
  android.widget.FrameLayout box=new android.widget.FrameLayout(ui);
  box.setBackgroundColor(android.graphics.Color.BLACK);
  box.addView(renderer,new android.widget.FrameLayout.LayoutParams(-2,-2,17));
  pointer=new DesktopPointer(this,box);
  mouse=VirtualMouse.attach(box,new VirtualMouse.Sink(){
   public void action(String action){if(action.equals("release"))pointer.send("release");else pointer.event(action);}
   public void move(float dx,float dy){
    if(ui.getSharedPreferences("VirtualMouse",0).getBoolean("game",false)){
     try{pointer.send(new JSONObject().put("action","relative").put("dx",dx).put("dy",dy).toString());}catch(Exception ignored){}return;
    }

    pointer.x=DesktopPointer.clamp(pointer.x+dx/Math.max(1,renderer.getWidth()));
    pointer.y=DesktopPointer.clamp(pointer.y+dy/Math.max(1,renderer.getHeight()));
    pointer.lastMove=android.os.SystemClock.uptimeMillis();
    pointer.draw();pointer.event("move");
   }
  });
  android.widget.Button mouseToggle=new android.widget.Button(ui);
  mouseToggle.setText("鼠标");

  mouseToggle.setOnClickListener(v->{pointer.cancel();mouse.settings();});
  android.widget.Button stop=new android.widget.Button(ui);
  android.widget.Button next=new android.widget.Button(ui);
  next.setText("切换屏幕");
  next.setOnClickListener(v->{
   pointer.cancel();
   if(!closed&&control!=null&&control.state()==DataChannel.State.OPEN)
    control.send(new DataChannel.Buffer(java.nio.charset.StandardCharsets.UTF_8.encode("next-display"),false));
  });
  android.widget.LinearLayout bar=new android.widget.LinearLayout(ui);
  quality=new android.widget.Button(ui);
  selection=ui.getPreferences(0).getInt("quality",0);
  quality.setText(labels[selection]);
  quality.setEnabled(false);
  quality.setOnClickListener(v->{
   android.widget.PopupMenu menu=new android.widget.PopupMenu(ui,quality);
   for(int i=0;i<labels.length;i++)menu.getMenu().add(0,i,i,labels[i]);
   menu.setOnMenuItemClickListener(item->{
    selection=item.getItemId();
    ui.getPreferences(0).edit().putInt("quality",selection).apply();
    sendMode();return true;
   });
   menu.show();
  });
  android.widget.Button keys=new android.widget.Button(ui);
  keys.setText("键盘");keys.setOnClickListener(v->showKeys());

  android.widget.Button mute=new android.widget.Button(ui);
  mute.setText("静音");
  mute.setOnClickListener(v->{
   audioMuted=!audioMuted;
   if(incomingAudio!=null)incomingAudio.setEnabled(!audioMuted);
   mute.setText(audioMuted?"开声音":"静音");
  });
  stop.setText("断开");
  stop.setOnClickListener(v->finish("已断开"));
  for(android.widget.Button button:new android.widget.Button[]{next,quality,mouseToggle,keys,mute,stop}){
   button.setTextSize(13);button.setPadding(0,0,0,0);button.setMinimumWidth(0);button.setMinWidth(0);
   bar.addView(button,new android.widget.LinearLayout.LayoutParams(0,ui.dp(38),1));
  }
  box.addView(bar,new android.widget.FrameLayout.LayoutParams(Math.min(ui.dp(480),ui.getResources().getDisplayMetrics().widthPixels),-2,49));
  android.widget.TextView verify=new android.widget.TextView(ui);
  verify.setText(pairingCode.length()>6?"正在连接我的电脑…":"核对码  "+checkCode+" · 首次连接请在电脑确认");
  verify.setTag("verify");
  verify.setTextSize(20);
  verify.setTextColor(android.graphics.Color.WHITE);
  box.addView(verify,new android.widget.FrameLayout.LayoutParams(-2,-2,17));
  viewer.setContentView(box);
  viewer.setOnCancelListener(d->finish("已断开"));
  viewer.show();
  viewer.getWindow().getDecorView().setSystemUiVisibility(5894);
  renderer.setOnTouchListener(pointer);
  renderer.setOnGenericMotionListener(pointer);
 }
 public void onTrack(RtpTransceiver transceiver){
  if(!desktop)return;
  MediaStreamTrack media=transceiver.getReceiver().track();
  if(media instanceof AudioTrack){
   main.post(()->{
    if(!closed){incomingAudio=(AudioTrack)media;incomingAudio.setEnabled(!audioMuted);}
   });
   return;
  }
  main.post(()->{
   if(!closed&&media instanceof VideoTrack&&incoming==null){
    incoming=(VideoTrack)media;
    incoming.addSink(renderer);
   }
  });
 }
 final Main ui;
 final Handler main=new Handler(Looper.getMainLooper());
 WebSocket ws;
 Cast cast;
 JSONObject settings;
 EglBase egl;
 PeerConnectionFactory factory;
 PeerConnection pc;
 ScreenCapturerAndroid capture;
 SurfaceTextureHelper helper;
 VideoSource source;
 VideoTrack track;
 boolean offered, closed, authorized;
 int screenWidth,screenHeight;
 RtpSender phoneSender;
 int captureWidth,captureHeight;
 void phoneVideo(String message){
  try{
   String[] parts=message.split(":");
   if(parts.length!=4)return;
   int fps=Integer.parseInt(parts[1]),edge=Integer.parseInt(parts[2]),mbps=Integer.parseInt(parts[3]);
   if(fps<0||fps>60||edge<0||edge>3840||mbps<0||mbps>50)return;
   if(fps==0)fps=30;
   if(edge==0)edge=2400;
   if(fps<15||edge<640)return;
   int limit=Math.min(settings.getInt("maxVideoKbps"),mbps==0?5000:mbps*1000)*1000;
   RtpParameters params=phoneSender.getParameters();
   for(RtpParameters.Encoding enc:params.encodings){
    enc.maxFramerate=fps;
    enc.maxBitrateBps=limit;
   }
   if(!phoneSender.setParameters(params))throw new IllegalStateException();
   pc.setBitrate(Math.min(300000,limit),Math.min(limit,4000000),limit);
   double scale=Math.min(1,edge/(double)Math.max(screenWidth,screenHeight));
   int w=(int)(screenWidth*scale)/2*2,h=(int)(screenHeight*scale)/2*2;
   if(w!=captureWidth||h!=captureHeight){
    capture.changeCaptureFormat(w,h,fps);
    captureWidth=w;captureHeight=h;
   }
   source.adaptOutputFormat(w,h,fps);
   ui.state.setText("正在共享 · "+w+" × "+h+" · "+fps+" FPS · 上限 "+(limit/1000000f)+" Mbps");
  }catch(Exception ex){ui.state.setText("未能应用全部投屏参数，请重新连接");}
 }
 DataChannel control;
 android.app.AlertDialog permission;
 final List<IceCandidate> waiting=new ArrayList<>();

 Remote(Main m){ui=m;}
 static void cancel(){if(current!=null)current.finish("已取消连接");}
 static void begin(Main m,String code){
  cancel();
  current=new Remote(m);
  current.connect(code);
 }
 void connect(String code){
  pairingCode=code;initialCode=code;
  ui.state.setText("正在连接远程服务器…");
  try{
   JSONObject config=new JSONObject(ui.getPreferences(0).getString("endpoint","{}"));
   if(!config.has("host")){finish("请先扫描电脑上的配对二维码");return;}
   String host=config.getString("host"), digest=config.getString("sha256");
   X509TrustManager trust=new X509TrustManager(){
    public X509Certificate[] getAcceptedIssuers(){return new X509Certificate[0];}
    public void checkClientTrusted(X509Certificate[] c,String a)throws CertificateException{throw new CertificateException();}
    public void checkServerTrusted(X509Certificate[] c,String a)throws CertificateException{
     try{
      c[0].checkValidity();
      StringBuilder hex=new StringBuilder();
      for(byte b:MessageDigest.getInstance("SHA-256").digest(c[0].getEncoded()))
       hex.append(String.format(Locale.US,"%02x",b&255));
      if(!digest.equals(hex.toString()))throw new CertificateException();
     }catch(Exception e){throw new CertificateException(e);}
    }
   };
   SSLContext ctx=SSLContext.getInstance("TLS");
   ctx.init(null,new TrustManager[]{trust},null);
   OkHttpClient client=new OkHttpClient.Builder().sslSocketFactory(ctx.getSocketFactory(),trust)
     .followRedirects(false).followSslRedirects(false).build();
   if(code==null){
    client.newCall(new Request.Builder().url("https://"+host+":8443/health").build()).enqueue(new Callback(){
     public void onFailure(Call call,IOException error){Remote.this.onFailure(null,error,null);}
     public void onResponse(Call call,Response r){
      int status=r.code();r.close();
      main.post(()->finish(status==200?"手机已连接服务器，证书校验通过。请输入电脑生成的新投屏码。":"服务器返回 HTTP "+status));
     }
    });
    return;
   }
   Request.Builder request=new Request.Builder().url("wss://"+host+":8443/v1/phone");
   if(desktop&&code.isEmpty()){
    KeyStore keys=KeyStore.getInstance("AndroidKeyStore");
    keys.load(null);
    if(!keys.containsAlias("smartcast-viewer-v1")){finish("首次配对请先输入六位投屏码");return;}
    MessageDigest hash=MessageDigest.getInstance("SHA-256");
    for(int i=0;i<digest.length();i+=2)hash.update((byte)Integer.parseInt(digest.substring(i,i+2),16));
    StringBuilder id=new StringBuilder();
    for(byte b:hash.digest(keys.getCertificate("smartcast-viewer-v1").getPublicKey().getEncoded()))
     id.append(String.format(Locale.US,"%02x",b&255));
    request.header("X-SmartCast-Viewer",id.toString());
   }else request.header("X-Pair-Code",code);
   ws=client.newWebSocket(request.build(),this);
  }catch(Exception e){finish("远程配置不可用");}
 }
 public void onMessage(WebSocket socket,String raw){
  main.post(()->{
   if(closed)return;
   try{
    JSONObject data=new JSONObject(raw);
    switch(data.getString("type")){
     case "pending":
      if(data.has("challenge"))pairingCode=data.getString("challenge");
      checkCode=data.getString("check");
      ui.state.setText("核对码  "+data.getString("check")+"\n请在电脑上核对并确认。");
      break;
     case "ready":
      android.content.SharedPreferences.Editor remembered=ui.getSharedPreferences("LastConnection",0).edit();
      remembered.putString("mode",desktop?"remote-desktop":"remote-phone");
      if(initialCode!=null&&initialCode.matches("[0-9]{6}"))remembered.putString("remote-code",initialCode);
      remembered.apply();
      settings=data;
      if(ui.isFinishing()||ui.isDestroyed()||Cast.active){finish("请重新连接");return;}
      if(desktop){start(null,null);break;}
      if(Control.enabled==null){finish("远程控制权限不可用");return;}
      permission=new android.app.AlertDialog.Builder(ui).setTitle("允许这台电脑控制手机？")
       .setMessage("请核对两端数字一致。电脑将看到屏幕并可点击、滑动和导航。请选择共享整个屏幕。可随时从通知栏停止。")
       .setNegativeButton("拒绝",(d,w)->finish("已拒绝"))
       .setOnCancelListener(d->finish("已取消"))
       .setPositiveButton("允许本次控制",(d,w)->{
        if(current!=this||closed)return;
        authorized=true;
        Intent grant=Build.VERSION.SDK_INT>=34?
         ui.getSystemService(MediaProjectionManager.class).createScreenCaptureIntent(MediaProjectionConfig.createConfigForDefaultDisplay()):
         ui.getSystemService(MediaProjectionManager.class).createScreenCaptureIntent();
        ui.startActivityForResult(grant,2);
       }).show();
      break;
     case "answer":
      pc.setRemoteDescription(this,new SessionDescription(SessionDescription.Type.ANSWER,data.getString("sdp")));
      break;
    }
   }catch(Exception e){finish("远程协商失败");}
  });
 }
 public void onClosing(WebSocket socket,int code,String reason){main.post(()->finish("远程会话已结束"));}
 public void onFailure(WebSocket socket,Throwable error,Response response){
  Throwable root=error;
  while(root.getCause()!=null&&root.getCause()!=root)root=root.getCause();
  String msg="连接失败 · "+error.getClass().getSimpleName()+" / "+root.getClass().getSimpleName();
  if(response!=null)msg=response.code()==404?("".equals(pairingCode)?"请在电脑打开远程投屏等待连接，或用六位码重新配对":"投屏码无效或已过期"):
   response.code()==429?"尝试过多，请稍后重试":"服务器返回 HTTP "+response.code();
  else if(error instanceof java.net.SocketTimeoutException)msg="连接超时，请检查手机网络和服务器 8443 端口";
  else if(error instanceof SSLException)msg="证书校验失败 · "+root.getClass().getSimpleName();
  final String note=msg;
  main.post(()->finish(note));
 }
 void start(Cast service,Intent grant){
  cast=service;
  try{
   PeerConnectionFactory.initialize(PeerConnectionFactory.InitializationOptions.builder(ui.getApplicationContext()).createInitializationOptions());
   egl=EglBase.create();
   audioDevice=org.webrtc.audio.JavaAudioDeviceModule.builder(ui.getApplicationContext())
    .setAudioAttributes(new android.media.AudioAttributes.Builder()
     .setUsage(android.media.AudioAttributes.USAGE_MEDIA)
     .setContentType(android.media.AudioAttributes.CONTENT_TYPE_MOVIE).build())
    .setUseStereoOutput(true).createAudioDeviceModule();
   if(desktop){
    previousVolumeStream=ui.getVolumeControlStream();
    ui.setVolumeControlStream(android.media.AudioManager.STREAM_MUSIC);
    volumeStreamChanged=true;
   }
   factory=PeerConnectionFactory.builder().setAudioDeviceModule(audioDevice)
     .setVideoEncoderFactory(new DefaultVideoEncoderFactory(egl.getEglBaseContext(),true,true))
     .setVideoDecoderFactory(new DefaultVideoDecoderFactory(egl.getEglBaseContext())).createPeerConnectionFactory();
   List<PeerConnection.IceServer> servers=new ArrayList<>();
   JSONArray list=settings.getJSONArray("iceServers");
   for(int i=0;i<list.length();i++){
    JSONObject s=list.getJSONObject(i);
    JSONArray urls=s.getJSONArray("urls");
    for(int j=0;j<urls.length();j++)
     servers.add(PeerConnection.IceServer.builder(urls.getString(j)).setUsername(s.optString("username"))
       .setPassword(s.optString("credential")).createIceServer());
   }
   PeerConnection.RTCConfiguration config=new PeerConnection.RTCConfiguration(servers);
   config.sdpSemantics=PeerConnection.SdpSemantics.UNIFIED_PLAN;
   pc=factory.createPeerConnection(config,this);
   if(desktop){
    showDesktop();
    pc.addTransceiver(MediaStreamTrack.MediaType.MEDIA_TYPE_AUDIO,
     new RtpTransceiver.RtpTransceiverInit(RtpTransceiver.RtpTransceiverDirection.RECV_ONLY));
    pc.addTransceiver(MediaStreamTrack.MediaType.MEDIA_TYPE_VIDEO,
     new RtpTransceiver.RtpTransceiverInit(RtpTransceiver.RtpTransceiverDirection.RECV_ONLY));
   }else{
   if(!authorized||Control.enabled==null){finish("需要手机授权");return;}
   capture=new ScreenCapturerAndroid(grant,new MediaProjection.Callback(){
    public void onStop(){main.post(()->finish("共享已停止"));}
   });
   source=factory.createVideoSource(true);
   helper=SurfaceTextureHelper.create("RemoteScreen",egl.getEglBaseContext());
   capture.initialize(helper,service,source.getCapturerObserver());
   DisplayMetrics m=new DisplayMetrics();
   service.getSystemService(WindowManager.class).getDefaultDisplay().getRealMetrics(m);
   screenWidth=m.widthPixels;screenHeight=m.heightPixels;
   double k=Math.min(1,2400.0/Math.max(m.widthPixels,m.heightPixels));
   captureWidth=(int)(m.widthPixels*k)/2*2;captureHeight=(int)(m.heightPixels*k)/2*2;
   capture.startCapture(captureWidth,captureHeight,30);
   source.adaptOutputFormat((int)(m.widthPixels*k)/2*2,(int)(m.heightPixels*k)/2*2,30);
   track=factory.createVideoTrack("screen",source);
   RtpSender sender=pc.addTrack(track,Collections.singletonList("smartcast"));
   phoneSender=sender;
   RtpParameters params=sender.getParameters();
   params.degradationPreference=RtpParameters.DegradationPreference.MAINTAIN_RESOLUTION;
   int limit=Math.min(5000,settings.getInt("maxVideoKbps"))*1000;
   for(RtpParameters.Encoding encoding:params.encodings){
    encoding.scaleResolutionDownBy=1.0;
    encoding.maxFramerate=30;
    encoding.maxBitrateBps=limit;
   }
   if(!sender.setParameters(params))android.util.Log.w("LightCast","Encoder retained default parameters");
   pc.setBitrate(300000,Math.min(limit,4000000),limit);
   }
   DataChannel.Init options=new DataChannel.Init();

   control=pc.createDataChannel("smartcast-control",options);
   control.registerObserver(new DataChannel.Observer(){
    public void onBufferedAmountChange(long previous){}
    public void onStateChange(){
     main.post(()->{
      if(closed)return;
      if(desktop&&control.state()==DataChannel.State.OPEN){
       sendMode();
       pointer.send("pointer-v2");
      }
      if(control.state()==DataChannel.State.OPEN&&!desktop){
       control.send(new DataChannel.Buffer(java.nio.charset.StandardCharsets.UTF_8.encode("media-volume-v1"),false));
       ui.state.setText("电脑正在控制手机 · 点停止共享即可断开");
      }
      if(control.state()==DataChannel.State.CLOSED)finish("控制连接已关闭");
     });
    }
    public void onMessage(DataChannel.Buffer message){
     if(message.binary||message.data.remaining()>512)return;
     String text=java.nio.charset.StandardCharsets.UTF_8.decode(message.data).toString();
     main.post(()->{
      if(!closed&&!desktop&&authorized&&text.startsWith("phone-video:")){phoneVideo(text);return;}
      if(!closed&&desktop&&text.equals("vk:ready")){vkReady=true;return;}
      if(!closed&&desktop&&text.equals("vk:error")&&draft!=null){draft.setError("电脑未接收按键");return;}
      if(!closed&&desktop&&pointer.receive(text))return;
      if(!closed&&desktop&&text.equals("mode:"+modes[selection])){
       quality.setText(labels[selection]);quality.setEnabled(true);return;
      }
      if(desktop&&text.startsWith("kbd:")){keyResult(text.equals("kbd:ok"));return;}
      if(!closed&&authorized&&Control.enabled!=null)Control.enabled.handle(Remote.this,text);
     });
    }
   });
   pc.createOffer(this,new MediaConstraints());
   ui.state.setText("已授权，正在建立视频连接…");
   main.postDelayed(()->{
    if(!closed && pc.iceConnectionState()!=PeerConnection.IceConnectionState.CONNECTED
       && pc.iceConnectionState()!=PeerConnection.IceConnectionState.COMPLETED)finish("连接超时，请检查网络及中继端口");
   },desktop?105000:45000);
  }catch(Exception|LinkageError e){finish("启动失败："+e.getClass().getSimpleName());}
 }
 public void onCreateSuccess(SessionDescription offer){
  main.post(()->{if(!closed)pc.setLocalDescription(this,offer);});
 }
 public void onSetSuccess(){
  main.post(()->{
   if(closed||offered)return;
   try{
    String sdp=pc.getLocalDescription().description;
    ws.send(new JSONObject().put("type","offer").put("sdp",desktop?signedOffer(sdp):sdp).toString());
    offered=true;
    for(IceCandidate item:waiting)send(item);
    waiting.clear();
   }catch(Exception e){finish("发送视频参数失败");}
  });
 }
 void send(IceCandidate c){
  try{ws.send(new JSONObject().put("type","candidate").put("candidate",c.sdp)
   .put("sdpMid",c.sdpMid).put("sdpMLineIndex",c.sdpMLineIndex).toString());}
  catch(Exception e){finish("网络协商失败");}
 }
 public void onIceCandidate(IceCandidate c){
  main.post(()->{if(!closed){if(offered)send(c);else waiting.add(c);}});
 }
 public void onIceConnectionChange(PeerConnection.IceConnectionState s){
  main.post(()->{
   if(closed)return;
   if(s==PeerConnection.IceConnectionState.FAILED)finish("网络连接失败，请检查中继服务");
   if(s==PeerConnection.IceConnectionState.CONNECTED||s==PeerConnection.IceConnectionState.COMPLETED)
    ui.state.setText("远程控制已连接");
  });
 }
 void finish(String note){
  if(closed)return;
  closed=true;
  authorized=false;
  if(permission!=null)permission.dismiss();
  if(control!=null){control.unregisterObserver();control.dispose();}
  main.removeCallbacksAndMessages(null);
  if(current==this)current=null;
  ui.state.setText(note);
  if(ws!=null)ws.close(1000,"");
  if(capture!=null){try{capture.stopCapture();}catch(Exception ignored){}capture.dispose();}
  if(incoming!=null)incoming.removeSink(renderer);
  if(keyboard!=null)keyboard.dismiss();
  if(viewer!=null)viewer.dismiss();
  if(renderer!=null)renderer.release();
  if(pc!=null)pc.dispose();
  if(track!=null)track.dispose();
  if(source!=null)source.dispose();
  if(helper!=null)helper.dispose();
  if(factory!=null)factory.dispose();
  if(audioDevice!=null){audioDevice.release();audioDevice=null;}
  incomingAudio=null;
  if(volumeStreamChanged){ui.setVolumeControlStream(previousVolumeStream);volumeStreamChanged=false;}
  if(egl!=null)egl.release();
  if(cast!=null)cast.stopSelf();
 }
 public void onCreateFailure(String s){main.post(()->finish("视频协商失败"));}
 public void onSetFailure(String s){onCreateFailure(s);}
 public void onSignalingChange(PeerConnection.SignalingState s){}
 public void onIceConnectionReceivingChange(boolean b){}
 public void onIceGatheringChange(PeerConnection.IceGatheringState s){}
 public void onIceCandidatesRemoved(IceCandidate[] c){}
 public void onAddStream(MediaStream s){}
 public void onRemoveStream(MediaStream s){}
 public void onDataChannel(DataChannel c){}
 public void onRenegotiationNeeded(){}
}
