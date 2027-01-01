package local.aircast;
import android.app.*;
import android.hardware.usb.*;
import android.content.*;
import android.media.projection.*;
import android.os.*;
import android.widget.*;
import java.net.*;
import java.util.*;
public class Main extends Activity {
 LinearLayout list; TextView state; String host,pin; int epoch;
 EditText address;
 LinearLayout localBody;
 Button stopConnection;
 final Handler uiHandler=new Handler(Looper.getMainLooper());
 final Runnable refreshConnection=new Runnable(){
  public void run(){
   if(stopConnection!=null)stopConnection.setVisibility(Cast.active||Remote.current!=null?0:8);
   uiHandler.postDelayed(this,700);
  }
 };
 void explain(LinearLayout parent,String text){
  TextView hint=label(text,13,0xff63776c,false);
  hint.setPadding(0,dp(7),0,dp(2));hint.setLineSpacing(dp(3),1);
  parent.addView(hint);
 }
 UsbAccessory accessory;
 void share(){
  if(!Cast.active)startActivityForResult(getSystemService(MediaProjectionManager.class).createScreenCaptureIntent(),1);
 }
 boolean usb(){
  UsbManager manager=getSystemService(UsbManager.class);
  UsbAccessory[] items=manager.getAccessoryList();
  if(items==null)return false;
  for(UsbAccessory item:items){
   if(!"SmartCast".equals(item.getManufacturer())||!"SmartCast Screen".equals(item.getModel()))continue;
   if(!manager.hasPermission(item)){
    state.setText("请重新插拔数据线，选择Sìglow并允许 USB 配件访问。");return true;
   }
   ++epoch;list.removeAllViews();accessory=item;
   if(localBody!=null)localBody.setVisibility(0);
   state.setText("已连接 SmartCast USB 配件，请确认屏幕共享。");
   Button retry=new Button(this);retry.setText("通过 USB 共享屏幕");
   retry.setOnClickListener(v->usb());list.addView(retry);
   share();return true;
  }
  return false;
 }
 int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
 android.graphics.drawable.GradientDrawable rounded(int color,int radius){
  android.graphics.drawable.GradientDrawable shape=new android.graphics.drawable.GradientDrawable();
  shape.setColor(color);shape.setCornerRadius(dp(radius));return shape;
 }
 TextView label(String text,int size,int color,boolean bold){
  TextView t=new TextView(this);t.setText(text);t.setTextSize(size);t.setTextColor(color);
  if(bold)t.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);
  return t;
 }
 LinearLayout panel(LinearLayout parent){
  LinearLayout card=new LinearLayout(this);card.setOrientation(1);
  card.setPadding(dp(18),dp(16),dp(18),dp(16));card.setBackground(rounded(0xffffffff,22));
  LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,-2);lp.topMargin=dp(14);
  parent.addView(card,lp);return card;
 }
 void style(Button b,boolean primary){
  b.setAllCaps(false);b.setTextSize(15);b.setTextColor(primary?0xffffffff:0xff426651);
  b.setBackground(new android.graphics.drawable.RippleDrawable(android.content.res.ColorStateList.valueOf(0x3059816f),
    rounded(primary?0xff507964:0xffe9f2ec,14),null));
  b.setElevation(0);b.setStateListAnimator(null);
  LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,dp(48));lp.topMargin=dp(10);b.setLayoutParams(lp);
 }
 void field(EditText e){
  e.setTextColor(0xff263d33);e.setHintTextColor(0xff657b70);e.setTextSize(16);e.setSingleLine();
  e.setBackground(rounded(0xfff3f6f3,12));e.setPadding(dp(14),0,dp(14),0);
  LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,dp(50));lp.topMargin=dp(12);e.setLayoutParams(lp);
 }
 public void onCreate(Bundle b){
  super.onCreate(b);
  getWindow().setStatusBarColor(0xfff5f7f4);
  getWindow().getDecorView().setSystemUiVisibility(8192);
  getWindow().setSoftInputMode(3);
  ScrollView scroll=new ScrollView(this);scroll.setBackgroundColor(0xfff5f7f4);
  LinearLayout root=new LinearLayout(this);root.setOrientation(1);
  int pad=dp(16);
  root.setPadding(pad,dp(20),pad,dp(40));scroll.addView(root);setContentView(scroll);
  scroll.addOnLayoutChangeListener((v,l,t,r,bt,ol,ot,orr,ob)->{
   int side=Math.max(pad,(r-l-dp(600))/2);
   if(root.getPaddingLeft()!=side)root.setPadding(side,dp(20),side,dp(40));
  });
  FrameLayout hero=new FrameLayout(this);
  hero.setBackground(rounded(0xffdeede3,26));hero.setClipToOutline(true);
  root.addView(hero,new LinearLayout.LayoutParams(-1,dp(188)));
  ImageView art=new ImageView(this);
  try(java.io.InputStream stream=getAssets().open("home.webp")){
   art.setImageBitmap(android.graphics.BitmapFactory.decodeStream(stream));
  }catch(Exception ignored){}
  art.setScaleType(ImageView.ScaleType.FIT_START);
  hero.addView(art,new FrameLayout.LayoutParams(dp(230),dp(350),53));
  LinearLayout copy=new LinearLayout(this);copy.setOrientation(1);
  copy.setPadding(dp(18),dp(22),0,0);hero.addView(copy);
  copy.addView(label("AURORA   /   SÌGLOW",11,0xff507964,true));
  copy.addView(label("Sìglow",29,0xff203e30,true));
  copy.addView(label("跨网络 · 双向控制",13,0xff426651,false));
  Button resume=new Button(this);resume.setText("连接我的电脑  ›");style(resume,true);
  resume.getLayoutParams().width=dp(152);copy.addView(resume);
  state=label("先在电脑上选择连接方式，再从下方开始",14,0xff496855,false);
  state.setPadding(dp(8),dp(14),dp(8),0);root.addView(state);
  list=new LinearLayout(this);list.setOrientation(1);
  resume.setOnClickListener(v->resumeLast());
  LinearLayout box=panel(root);
  box.addView(label("远程投屏",19,0xff233a30,true));
  explain(box,"在 Aurora 打开「网络连接设备 → 远程投屏」，选好方向，再用手机扫码。");
  explain(box,"手机看电脑、电脑看手机都从这里连接，扫码后会按电脑选择的方向开始。");
  address=new EditText(this);address.setHint("电脑 IPv4 地址（留空自动查找）");field(address);
  Button refresh=new Button(this);refresh.setText("查找电脑");
  refresh.setOnClickListener(v->{
   address.setText("");scan();
  });
  code=new EditText(this);
  Button qr=new Button(this);style(qr,true);qr.setText("扫码配对");
  qr.setOnClickListener(v->{
   if(Cast.active||Remote.current!=null){state.setText("请先断开当前连接");return;}
   if(checkSelfPermission(android.Manifest.permission.CAMERA)!=0)
    requestPermissions(new String[]{android.Manifest.permission.CAMERA},9);
   else startScanner();
  });
  box.addView(qr);
  qr.setOnLongClickListener(v->{startActivityForResult(new Intent(Intent.ACTION_GET_CONTENT).setType("image/*"),10);return true;});
  qr.setText("扫描电脑二维码");
  explain(box,"二维码在相册里？长按上面的按钮选图。配对过的电脑可点顶部「连接我的电脑」选择连接方式；远程连接时电脑需要保持等待连接。");
  Button manualToggle=new Button(this);manualToggle.setText("手动输入投屏码  ▾");style(manualToggle,false);box.addView(manualToggle);
  LinearLayout manual=new LinearLayout(this);manual.setOrientation(1);manual.setVisibility(8);box.addView(manual);
  manualToggle.setOnClickListener(v->{
   boolean open=manual.getVisibility()!=0;manual.setVisibility(open?0:8);
   manualToggle.setText(open?"收起手动配对  ▴":"手动输入投屏码  ▾");
   code.setError(null);
  });
  explain(manual,"先用二维码配置这台服务器，以后可输入电脑显示的六位码。下方方向需要和电脑保持一致。");
  code.setHint("远程投屏 · 六位投屏码");
  code.setInputType(android.text.InputType.TYPE_CLASS_NUMBER);
  code.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(6)});
  field(code);code.setGravity(17);code.setLetterSpacing(.12f);code.setHint("六位投屏码");manual.addView(code);
  Button connect=new Button(this);connectPhone=connect;connect.setText("连接并允许电脑控制");
  connect.setOnClickListener(v->{
   if(Cast.active||Remote.current!=null){state.setText("请先断开当前连接");return;}
   if(!getPreferences(0).contains("endpoint")){state.setText("请先扫描一次电脑二维码，保存服务器信息");return;}
   if(!code.getText().toString().matches("[0-9]{6}")){code.setError("请输入六位数字");return;}
   ++epoch;list.removeAllViews();
   if(Control.enabled==null){
    new AlertDialog.Builder(this).setTitle("开启Sìglow远程控制")
     .setMessage("需要在无障碍设置中开启「Sìglow · 远程控制」。配对后电脑可点击、滑动和使用系统导航。请仅连接自己的电脑。")
     .setPositiveButton("前往设置",(d,w)->startActivity(new Intent(android.provider.Settings.ACTION_ACCESSIBILITY_SETTINGS)))
     .setNegativeButton("取消",null).show();
    return;
   }
   Remote.begin(this,code.getText().toString());
  });style(connect,false);connect.setText("手机 → 电脑");
  Button desktop=new Button(this);desktop.setText("电脑 → 手机");
  desktop.setOnClickListener(v->{
   if(Cast.active||Remote.current!=null){state.setText("请先断开当前连接");return;}
   if(!getPreferences(0).contains("endpoint")){state.setText("请先扫描一次电脑二维码，保存服务器信息");return;}
   String digits=code.getText().toString();
   if(!digits.matches("[0-9]{6}")){code.setError("请输入六位数字");return;}
   ++epoch;list.removeAllViews();
   Remote.cancel();
   Remote.current=new Remote(this);
   Remote.current.desktop=true;
   Remote.current.connect(digits);
  });style(desktop,true);manual.addView(desktop);manual.addView(connect);
  LinearLayout more=panel(root);
  more.addView(label("本地投屏到电脑",18,0xff233a30,true));
  explain(more,"同一 Wi-Fi 或 USB 网络共享时使用，不需要开启 USB 调试。本地模式只传画面。");
  Button localToggle=new Button(this);localToggle.setText("展开连接步骤  ▾");style(localToggle,false);more.addView(localToggle);
  localBody=new LinearLayout(this);localBody.setOrientation(1);localBody.setVisibility(8);more.addView(localBody);
  localToggle.setOnClickListener(v->{
   boolean open=localBody.getVisibility()!=0;localBody.setVisibility(open?0:8);
   localToggle.setText(open?"收起连接步骤  ▴":"展开连接步骤  ▾");
  });
  explain(localBody,"1. 电脑打开「网络连接设备 → Sìglow APK」，点击「开始接收」。");
  explain(localBody,"2. 手机与电脑连接同一可互访的 Wi-Fi。用数据线连接时，先开启下方的 USB 网络共享。");
  Button tether=new Button(this);tether.setText("打开 USB 网络共享设置");style(tether,false);
  tether.setOnClickListener(v->{
   try{startActivity(new Intent().setClassName("com.android.settings","com.android.settings.TetherSettings"));}
   catch(Exception e){startActivity(new Intent(android.provider.Settings.ACTION_WIRELESS_SETTINGS));}
  });
  localBody.addView(tether);
  explain(localBody,"手机系统需要你手动开启共享。只插数据线不会自动连接，USB 网络共享可能消耗移动流量。");
  explain(localBody,"3. 点击「查找电脑」，核对电脑接收窗口里的编号，再点编号共享屏幕。");
  style(refresh,true);localBody.addView(refresh);localBody.addView(list);
  Button ipToggle=new Button(this);ipToggle.setText("找不到电脑？手动填地址  ▾");style(ipToggle,false);localBody.addView(ipToggle);
  LinearLayout ipBox=new LinearLayout(this);ipBox.setOrientation(1);ipBox.setVisibility(8);localBody.addView(ipBox);
  ipToggle.setOnClickListener(v->{
   boolean open=ipBox.getVisibility()!=0;ipBox.setVisibility(open?0:8);
   ipToggle.setText(open?"收起手动地址  ▴":"找不到电脑？手动填地址  ▾");
  });
  explain(ipBox,"填电脑接收窗口里对应 Wi-Fi 或 USB 网卡的 IPv4 地址。校园网隔离时，填地址也可能无法连接。");
  address.setHint("电脑接收窗口显示的 IPv4 地址");
  ipBox.addView(address);
  Button findIp=new Button(this);findIp.setText("查找这个地址");style(findIp,false);ipBox.addView(findIp);
  findIp.setOnClickListener(v->{
   if(address.getText().toString().trim().isEmpty()){address.setError("请输入电脑 IPv4 地址");return;}
   scan();
  });
  stopConnection=new Button(this);stopConnection.setText("断开当前连接");style(stopConnection,false);stopConnection.setTextColor(0xffa25050);
  stopConnection.setVisibility(8);
  stopConnection.setOnClickListener(v->{
   ++epoch;Remote.cancel();stopService(new Intent(this,Cast.class));state.setText("已断开连接");
   stopConnection.setVisibility(8);
  });
  root.addView(stopConnection);
  addUpdates(root);
  usb();
 }
 void resumeLast(){
  if(Cast.active||Remote.current!=null){state.setText("当前已有连接，请先断开");return;}
  SharedPreferences prefs=getSharedPreferences("LastConnection",0);
  String last=prefs.getString("mode","");
  String[] modes={"USB 直连 · 电脑桌面投屏","远程连接 · 电脑桌面投屏","远程连接 · 手机窗口投屏","局域网 · 手机窗口投屏"};
  int previous=last.equals("usb-desktop")?0:last.equals("remote-phone")?2:last.equals("local-phone")?3:1;
  if(!last.isEmpty())modes[previous]+="（上次使用）";
  new AlertDialog.Builder(this).setTitle("选择连接方式")
   .setItems(modes,(dialog,which)->resumeMode(new String[]{"usb-desktop","remote-desktop","remote-phone","local-phone"}[which]))
   .setNegativeButton("取消",null).show();
 }
 void resumeMode(String mode){
  if(Cast.active||Remote.current!=null){state.setText("当前已有连接，请先断开");return;}
  SharedPreferences prefs=getSharedPreferences("LastConnection",0);
  if(mode.equals("usb-desktop")){
   int port=prefs.getInt("usb-port",0);String token=prefs.getString("usb-token","");
   if(port>0&&!token.isEmpty()){
    startActivity(new Intent(this,UsbDesktop.class).putExtra("port",port).putExtra("token",token));return;
   }
   state.setText("请在电脑设备卡片点「电脑桌面投屏」，重新建立 USB 接收");return;
  }
  if(mode.equals("local-phone")){
   if(usb())return;
   address.setText(prefs.getString("local-host",""));
   autoLocal=true;localBody.setVisibility(0);scan();return;
  }
  if(!getPreferences(0).contains("endpoint")){state.setText("第一次连接，请先扫描电脑投屏二维码");return;}
  ++epoch;list.removeAllViews();
  if(mode.equals("remote-phone")){
   if(Control.enabled==null){
    state.setText("上次是手机投到电脑，请先开启 Sìglow 无障碍控制");
    startActivity(new Intent(android.provider.Settings.ACTION_ACCESSIBILITY_SETTINGS));return;
   }
   String lastCode=prefs.getString("remote-code","");
   if(lastCode.isEmpty()){state.setText("请在电脑生成手机投屏码并扫码配对");return;}
   Remote.begin(this,lastCode);
  }else{
   Remote.current=new Remote(this);Remote.current.desktop=true;Remote.current.connect("");
  }
 }
 boolean autoLocal;
 boolean checking;
 void addUpdates(LinearLayout root){
  LinearLayout card=panel(root);
  String version;
  try{version=getPackageManager().getPackageInfo(getPackageName(),0).versionName;}
  catch(Exception ex){return;}
  SharedPreferences prefs=getPreferences(0);
  card.addView(label("软件更新 · Sìglow "+version,18,0xff233a30,true));
  Switch auto=new Switch(this);
  auto.setText("启动时自动检查更新");
  auto.setTextColor(0xff233a30);
  auto.setChecked(prefs.getBoolean("checkUpdates",true));
  card.addView(auto);
  Button check=new Button(this);
  check.setText("检查更新");style(check,false);card.addView(check);
  check.setOnClickListener(v->checkUpdates(check,version,true));
  auto.setOnCheckedChangeListener((v,on)->{
   prefs.edit().putBoolean("checkUpdates",on).apply();
   if(on)checkUpdates(check,version,false);
  });
  long elapsed=System.currentTimeMillis()-prefs.getLong("lastUpdateCheck",0);
  if(auto.isChecked()&&(elapsed<0||elapsed>=21600000))
   check.postDelayed(()->checkUpdates(check,version,false),3500);
 }
 void checkUpdates(Button button,String version,boolean manual){
  SharedPreferences prefs=getPreferences(0);
  if(isDestroyed()||isFinishing()||checking||(!manual&&!prefs.getBoolean("checkUpdates",true)))return;
  checking=true;button.setEnabled(false);button.setText("正在检查…");
  new Thread(()->{
   String result=null;
   try{
    String repo="https://github.com/Cecil-gw/Aurora/releases/download/";
    okhttp3.Request req=new okhttp3.Request.Builder()
     .url("https://api.github.com/repos/Cecil-gw/Aurora/releases/latest").build();
    try(okhttp3.Response res=new okhttp3.OkHttpClient().newCall(req).execute()){
     if(!res.isSuccessful())throw new java.io.IOException();
     org.json.JSONObject release=new org.json.JSONObject(res.body().string());
     String tag=release.getString("tag_name");
     if(!tag.matches("v?[0-9.]+"))throw new java.io.IOException();
     org.json.JSONArray files=release.getJSONArray("assets");
     for(int i=0;i<files.length();i++){
      org.json.JSONObject file=files.getJSONObject(i);
      String name=file.getString("name");
      if(!name.matches("Siglow-[0-9]+([.][0-9]+){1,3}[.]apk"))continue;
      String url=repo+tag+"/"+name;
      if(!url.equals(file.getString("browser_download_url")))continue;
      String latest=name.substring(7,name.length()-4);
      result=newer(latest,version)?url:"";
      break;
     }
    }
   }catch(Exception ignored){}
   String url=result;
   runOnUiThread(()->{
    checking=false;
    if(isDestroyed()||isFinishing())return;
    button.setEnabled(true);button.setText("检查更新");
    if(!manual&&!prefs.getBoolean("checkUpdates",true))return;
    if(url==null){
     if(manual)Toast.makeText(this,"暂时无法获取手机版更新，请稍后再试",Toast.LENGTH_LONG).show();
     return;
    }
    if(url.isEmpty()){
     prefs.edit().putLong("lastUpdateCheck",System.currentTimeMillis()).apply();
     if(manual)Toast.makeText(this,"当前已是最新版本",Toast.LENGTH_SHORT).show();
     return;
    }
    String latest=url.substring(url.lastIndexOf('/')+8,url.length()-4);
    button.setText("发现新版 "+latest+" · 查看更新");
    if(Cast.active||Remote.current!=null||!hasWindowFocus())return;
    prefs.edit().putLong("lastUpdateCheck",System.currentTimeMillis()).apply();
    new AlertDialog.Builder(this).setTitle("Sìglow "+latest+" 已发布")
     .setMessage("下载完成后，打开 APK 确认安装。")
     .setNegativeButton("稍后",null).setPositiveButton("下载新版",(d,w)->{
      try{startActivity(new Intent(Intent.ACTION_VIEW,android.net.Uri.parse(url)));}
      catch(ActivityNotFoundException ex){Toast.makeText(this,"请先安装浏览器",Toast.LENGTH_SHORT).show();}
     }).show();
   });
  },"SiglowUpdates").start();
 }
 static boolean newer(String latest,String current){
  String[] a=latest.split("[.]"),b=current.split("[.]");
  for(int i=0;i<Math.max(a.length,b.length);i++){
   int x=i<a.length?Integer.parseInt(a[i]):0,y=i<b.length?Integer.parseInt(b[i]):0;
   if(x!=y)return x>y;
  }
  return false;
 }
 protected void onResume(){
  super.onResume();uiHandler.removeCallbacks(refreshConnection);uiHandler.post(refreshConnection);
 }
 protected void onDestroy(){
  uiHandler.removeCallbacks(refreshConnection);
  if(Remote.current!=null&&Remote.current.ui==this&&Remote.current.desktop)Remote.cancel();
  super.onDestroy();
 }
 void scan(){
  if(Cast.active||Remote.current!=null){state.setText("请先断开当前连接，再查找电脑");return;}
  String ip=address.getText().toString().trim();
  if(!ip.isEmpty()&&!android.util.Patterns.IP_ADDRESS.matcher(ip).matches()){
   address.setError("请输入完整的 IPv4 地址");return;
  }
  int n=++epoch;list.removeAllViews();state.setText("正在查找同一局域网内的电脑…");
  new Thread(()->{
   Set<String> seen=new HashSet<>();
   try(DatagramSocket s=new DatagramSocket()){
    s.setBroadcast(true);s.setSoTimeout(650);
    byte[] q="AirCast1".getBytes();
    Set<InetAddress> targets=new HashSet<>();
    targets.add(InetAddress.getByName(ip.isEmpty()?"255.255.255.255":ip));
    if(ip.isEmpty()){
     for(NetworkInterface nic:Collections.list(NetworkInterface.getNetworkInterfaces())){
      if(!nic.isUp()||nic.isLoopback())continue;
      for(InterfaceAddress item:nic.getInterfaceAddresses())
       if(item.getBroadcast()!=null)targets.add(item.getBroadcast());
     }
     android.net.ConnectivityManager cm=getSystemService(android.net.ConnectivityManager.class);
     for(android.net.Network network:cm.getAllNetworks()){
      android.net.LinkProperties links=cm.getLinkProperties(network);
      if(links!=null)for(android.net.RouteInfo route:links.getRoutes()){
       InetAddress gateway=route.getGateway();
       if(gateway instanceof Inet4Address&&!gateway.isAnyLocalAddress())targets.add(gateway);
      }
     }
    }
    for(int i=0;i<6;i++){
     for(InetAddress target:targets)try{s.send(new DatagramPacket(q,q.length,target,38675));}catch(java.io.IOException ignored){}
     long end=SystemClock.elapsedRealtime()+600;
     while(SystemClock.elapsedRealtime()<end){
      DatagramPacket r=new DatagramPacket(new byte[100],100);
      try{s.receive(r);}catch(SocketTimeoutException e){break;}
      if(!ip.isEmpty()&&!ip.equals(r.getAddress().getHostAddress()))continue;
      String msg=new String(r.getData(),0,r.getLength());
      if(!msg.matches("AirCast1 [0-9a-f]{64}")||!seen.add(msg))continue;
      String key=msg.substring(9),addr=r.getAddress().getHostAddress();
      runOnUiThread(()->{
       if(n!=epoch)return;
       state.setText("请核对电脑上的编号，点选后按系统提示共享屏幕。");
       Button btn=new Button(this);style(btn,false);btn.setText("连接 "+addr+" · 编号 "+key.substring(0,6)+" "+key.substring(6,12));btn.setAllCaps(false);
       btn.setOnClickListener(v->{
        if(Cast.active){Toast.makeText(this,"请先停止当前共享",0).show();return;}
        accessory=null;host=addr;pin=key;
        startActivityForResult(getSystemService(MediaProjectionManager.class).createScreenCaptureIntent(),1);
       });list.addView(btn);
       if(autoLocal&&addr.equals(getSharedPreferences("LastConnection",0).getString("local-host",""))){
        autoLocal=false;btn.performClick();
       }
      });
     }
    }
   }catch(Exception ignored){}
   runOnUiThread(()->{if(n==epoch&&list.getChildCount()==0){autoLocal=false;state.setText("未找到电脑。请先在 Aurora 启动本地接收。USB 连接需要手动开启 USB 网络共享；也可输入电脑接收窗口显示的 IPv4 地址。检查防火墙是否允许 TCP 和 UDP 38675。");}});
  }).start();
 }
 public void onRequestPermissionsResult(int request,String[] permissions,int[] results){
  super.onRequestPermissionsResult(request,permissions,results);
  if(request==9){
   if(results.length>0&&results[0]==0)startScanner();
   else state.setText("未授权相机，可长按扫码按钮从相册选择二维码");
  }
 }
 Dialog scanner;
 void startScanner(){
  if(scanner!=null||isFinishing())return;
  scanner=new Dialog(this,android.R.style.Theme_Material_NoActionBar_Fullscreen);
  LiveScan view=new LiveScan(this);
  scanner.setContentView(view);
  scanner.setOnDismissListener(d->{view.close();scanner=null;});
  scanner.show();
 }
 protected void onPause(){
  uiHandler.removeCallbacks(refreshConnection);
  if(scanner!=null)scanner.dismiss();
  super.onPause();
 }
 EditText code;
 void readPair(android.graphics.Bitmap image)throws Exception{
  int w=image.getWidth(),h=image.getHeight();
  int[] px=new int[w*h];image.getPixels(px,0,w,0,0,w,h);
  com.google.zxing.BinaryBitmap bmp=new com.google.zxing.BinaryBitmap(new com.google.zxing.common.HybridBinarizer(new com.google.zxing.RGBLuminanceSource(w,h,px)));
  pairText(new com.google.zxing.qrcode.QRCodeReader().decode(bmp).getText());
 }
 void pairText(String text)throws Exception{
  String[] fields=text.split("\\|");
  if(fields.length!=5||!fields[0].equals("SC1")||!android.util.Patterns.IP_ADDRESS.matcher(fields[1]).matches()
   ||!fields[2].matches("[a-f0-9]{64}")||!fields[3].matches("[0-9]{6}")||!fields[4].matches("[01]"))throw new Exception();
  String cfg=new org.json.JSONObject().put("host",fields[1]).put("sha256",fields[2]).toString();
  new AlertDialog.Builder(this).setTitle("连接 "+fields[1]+"？").setMessage("请仅扫描可信电脑显示的二维码。")
   .setNegativeButton("取消",null).setPositiveButton("连接",(d,w1)->{
    getPreferences(0).edit().putString("endpoint",cfg).apply();
    code.setText(fields[3]);
    if(fields[4].equals("1")){Remote.cancel();Remote.current=new Remote(this);Remote.current.desktop=true;Remote.current.connect(fields[3]);}
    else connectPhone.performClick();
   }).show();
 }
 Button connectPhone;
 protected void onActivityResult(int request,int code,Intent data){
  super.onActivityResult(request,code,data);
  if(CursorImport.result(this,request,code,data))return;
  if(request==10){
   if(code==RESULT_OK&&data!=null)try{
    try(java.io.InputStream input=getContentResolver().openInputStream(data.getData())){
     android.graphics.BitmapFactory.Options opt=new android.graphics.BitmapFactory.Options();
     opt.inSampleSize=1;opt.inJustDecodeBounds=true;android.graphics.BitmapFactory.decodeStream(input,null,opt);
     while(Math.max(opt.outHeight,opt.outWidth)/opt.inSampleSize>2048&&opt.inSampleSize>0)opt.inSampleSize*=2;
     opt.inJustDecodeBounds=false;
     try(java.io.InputStream img=getContentResolver().openInputStream(data.getData())){readPair(android.graphics.BitmapFactory.decodeStream(img,null,opt));}
    }
   }catch(Exception e){state.setText("未识别，请让二维码占满取景框，或长按扫码按钮选图");}
   return;
  }
  if(request==2){
   if(code==RESULT_OK&&data!=null&&Remote.current!=null&&Remote.current.authorized&&Control.enabled!=null)
    startForegroundService(new Intent(this,Cast.class).putExtra("remote",true).putExtra("data",data));
   else Remote.cancel();
   return;
  }
  if(code==RESULT_OK&&data!=null&&(accessory!=null||pin!=null)){
   getSharedPreferences("LastConnection",0).edit().putString("mode","local-phone").putString("local-host",host==null?"":host).apply();
   startForegroundService(new Intent(this,Cast.class).putExtra("usb",accessory).putExtra("host",host).putExtra("pin",pin).putExtra("data",data));
  }
 }
}
