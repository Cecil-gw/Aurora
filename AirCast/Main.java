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
    state.setText("请重新插拔数据线，选择轻投屏并允许 USB 配件访问。");return true;
   }
   ++epoch;list.removeAllViews();accessory=item;
   state.setText("已连接 SmartCast USB 配件，请确认屏幕共享。");
   Button retry=new Button(this);retry.setText("通过 USB 共享屏幕");
   retry.setOnClickListener(v->usb());list.addView(retry);
   share();return true;
  }
  return false;
 }
 public void onCreate(Bundle b){
  super.onCreate(b);
  ScrollView scroll=new ScrollView(this);
  LinearLayout box=new LinearLayout(this); box.setOrientation(1);
  int p=(int)(24*getResources().getDisplayMetrics().density);
  box.setPadding(p,3*p,p,3*p);scroll.addView(box);setContentView(scroll);
  TextView title=new TextView(this);title.setText("轻投屏"); title.setTextSize(32);title.setTextColor(0xff103652);box.addView(title);
  state=new TextView(this);state.setTextSize(17);state.setPadding(0,p,0,p);box.addView(state);
  list=new LinearLayout(this);list.setOrientation(1);box.addView(list);
  address=new EditText(this);address.setHint("电脑 IPv4 地址（留空自动查找）");
  address.setSingleLine(true);address.setKeyListener(android.text.method.DigitsKeyListener.getInstance("0123456789."));
  box.addView(address);
  Button refresh=new Button(this);refresh.setText("重新查找电脑");refresh.setOnClickListener(v->scan());box.addView(refresh);
  Button stop=new Button(this);stop.setText("停止共享");stop.setOnClickListener(v->stopService(new Intent(this,Cast.class)));box.addView(stop);
  Button tether=new Button(this);tether.setText("USB 网络共享设置");
  tether.setOnClickListener(v->{
   try{startActivity(new Intent().setClassName("com.android.settings","com.android.settings.TetherSettings"));}
   catch(Exception e){startActivity(new Intent(android.provider.Settings.ACTION_WIRELESS_SETTINGS));}
  });box.addView(tether);
  if(!usb())scan();
 }
 void scan(){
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
    for(int i=0;i<6;i++){
     s.send(new DatagramPacket(q,q.length,InetAddress.getByName(ip.isEmpty()?"255.255.255.255":ip),38675));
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
       Button btn=new Button(this);btn.setText(key.substring(0,6)+"  "+key.substring(6,12));btn.setAllCaps(false);
       btn.setOnClickListener(v->{
        if(Cast.active){Toast.makeText(this,"请先停止当前共享",0).show();return;}
        accessory=null;host=addr;pin=key;
        startActivityForResult(getSystemService(MediaProjectionManager.class).createScreenCaptureIntent(),1);
       });list.addView(btn);
      });
     }
    }
   }catch(Exception ignored){}
   runOnUiThread(()->{if(n==epoch&&list.getChildCount()==0)state.setText("未找到电脑。请打开接收端，确认连接同一局域网，并允许专用网络防火墙访问。");});
  }).start();
 }
 protected void onActivityResult(int request,int code,Intent data){
  super.onActivityResult(request,code,data);
  if(code==RESULT_OK&&data!=null&&(accessory!=null||pin!=null))
   startForegroundService(new Intent(this,Cast.class).putExtra("usb",accessory).putExtra("host",host).putExtra("pin",pin).putExtra("data",data));
 }
}
