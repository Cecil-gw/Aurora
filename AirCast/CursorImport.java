package local.aircast;

import android.app.*;
import android.content.*;
import android.database.Cursor;
import android.net.Uri;
import android.widget.*;
import java.io.*;
import java.util.*;
import android.provider.DocumentsContract;
import java.util.concurrent.*;

/** Imports a single cursor file into the app after explicit preview approval. */
final class CursorImport {
 static final int FILE=741,FOLDER=742;
 static final ExecutorService worker=Executors.newSingleThreadExecutor();
 static volatile CursorSet cached;
 static byte[] read(InputStream input,int limit)throws IOException{
  if(input==null)throw new IOException("无法读取文件");
  try(InputStream in=input;ByteArrayOutputStream out=new ByteArrayOutputStream()){
   byte[] buffer=new byte[8192];int count;
   while((count=in.read(buffer))!=-1){
    if(out.size()+count>limit)throw new IOException("请选择小于 8 MB 的光标文件");
    out.write(buffer,0,count);
   }
   return out.toByteArray();
  }
 }
 static void choose(Activity activity){
  new AlertDialog.Builder(activity).setTitle("添加自定义光标")
   .setItems(new String[]{"导入整套主题文件夹","选择单个光标文件"},(dialog,index)->open(activity,index==0)).show();
 }
 static void open(Activity activity,boolean folder){
  Dialog panel=CastPanels.openPanels.get(activity);
  if(panel!=null)panel.dismiss();
  Intent intent=new Intent(folder?Intent.ACTION_OPEN_DOCUMENT_TREE:Intent.ACTION_OPEN_DOCUMENT);
  if(!folder){intent.setType("*/*");intent.addCategory(Intent.CATEGORY_OPENABLE);}
  activity.startActivityForResult(intent,folder?FOLDER:FILE);
 }
 static boolean result(Activity activity,int request,int code,Intent intent){
  if(request!=FILE&&request!=FOLDER)return false;
  if(code!=Activity.RESULT_OK||intent==null||intent.getData()==null)return true;
  Uri uri=intent.getData();
  worker.execute(()->{
   try{
    if(request==FOLDER){folder(activity,uri);return;}
    String name="自定义光标";
    try(Cursor c=activity.getContentResolver().query(uri,new String[]{android.provider.OpenableColumns.DISPLAY_NAME},null,null,null)){
     if(c!=null&&c.moveToFirst())name=c.getString(0);
    }
    if(!name.toLowerCase(Locale.ROOT).matches(".*\\.(cur|ani)"))
     throw new IOException("请选择 .cur 或 .ani 光标文件，例如 Normal.ani");
    byte[] bytes=read(activity.getContentResolver().openInputStream(uri),8*1024*1024);
    CursorSet set=CursorSet.single(bytes);set.validate();
    String label=name;
    activity.runOnUiThread(()->preview(activity,bytes,set,label));
   }catch(Exception ex){error(activity,ex);}
  });
  return true;
 }
 static void folder(Activity activity,Uri tree)throws Exception{
  Map<String,Uri> files=new LinkedHashMap<>();
  Uri children=DocumentsContract.buildChildDocumentsUriUsingTree(tree,DocumentsContract.getTreeDocumentId(tree));
  try(Cursor cursor=activity.getContentResolver().query(children,new String[]{
   DocumentsContract.Document.COLUMN_DOCUMENT_ID,DocumentsContract.Document.COLUMN_DISPLAY_NAME,
   DocumentsContract.Document.COLUMN_MIME_TYPE},null,null,null)){
   if(cursor==null)throw new IOException("无法读取主题文件夹");
   while(cursor.moveToNext()){
    if(DocumentsContract.Document.MIME_TYPE_DIR.equals(cursor.getString(2)))continue;
    String name=cursor.getString(1),lower=name.toLowerCase(Locale.ROOT);
    if(!lower.endsWith(".cur")&&!lower.endsWith(".ani")&&!lower.endsWith(".inf"))continue;
    if(files.size()>=256)throw new IOException("请选择只包含一套光标的文件夹");
    files.put(name,DocumentsContract.buildDocumentUriUsingTree(tree,cursor.getString(0)));
   }
  }
  ArrayList<String> definitions=new ArrayList<>();
  for(String file:files.keySet())if(file.toLowerCase(Locale.ROOT).endsWith(".inf"))definitions.add(file);
  if(definitions.size()>1){
   activity.runOnUiThread(()->{
    if(activity.isFinishing()||activity.isDestroyed())return;
    new AlertDialog.Builder(activity).setTitle("选择主题")
     .setItems(definitions.toArray(new String[0]),(d,index)->worker.execute(()->{
      try{folderTheme(activity,tree,files,definitions.get(index));}catch(Exception ex){error(activity,ex);}
     })).show();
   });
  }else folderTheme(activity,tree,files,definitions.isEmpty()?null:definitions.get(0));
 }
 static void folderTheme(Activity activity,Uri tree,Map<String,Uri> files,String definition)throws Exception{
  Map<String,String> mapping=CursorSet.filenames(files.keySet());
  if(definition!=null)mapping.putAll(CursorSet.inf(read(activity.getContentResolver().openInputStream(files.get(definition)),65536)));
  Map<String,byte[]> data=new LinkedHashMap<>();
  int total=0;
  for(String role:CursorSet.ROLES){
   String wanted=mapping.get(role);if(wanted==null)continue;
   Uri found=null;for(Map.Entry<String,Uri> file:files.entrySet())if(file.getKey().equalsIgnoreCase(wanted))found=file.getValue();
   if(found==null)throw new IOException("主题缺少 "+wanted+"，请把配套光标放在同一文件夹");
   byte[] bytes=read(activity.getContentResolver().openInputStream(found),8*1024*1024);
   total+=bytes.length;if(total>32*1024*1024)throw new IOException("整套主题超过 32 MB");
   data.put(role,bytes);
  }
  CursorSet set=new CursorSet(data);set.validate();
  byte[] packed=set.pack();
  Uri document=DocumentsContract.buildDocumentUriUsingTree(tree,DocumentsContract.getTreeDocumentId(tree));
  String name="自定义主题";
  try(Cursor cursor=activity.getContentResolver().query(document,new String[]{DocumentsContract.Document.COLUMN_DISPLAY_NAME},null,null,null)){
   if(cursor!=null&&cursor.moveToFirst())name=cursor.getString(0);
  }
  String label=name;
  activity.runOnUiThread(()->preview(activity,packed,set,label));
 }
 static void preview(Activity activity,byte[] bytes,CursorSet set,String name){
  CursorTheme theme=set.get("arrow");
  if(activity.isFinishing()||activity.isDestroyed())return;
  LinearLayout panel=CastPanels.panel(activity,"预览光标");
  TextView filename=new TextView(activity);filename.setText(name);panel.addView(filename);
  if(set.files.size()>1){
   TextView summary=new TextView(activity);StringBuilder roles=new StringBuilder();
   for(int i=0;i<CursorSet.ROLES.length;i++)if(set.files.containsKey(CursorSet.ROLES[i])){
    if(roles.length()>0)roles.append("、");roles.append(CursorSet.LABELS[i]);
   }
   summary.setText("已识别 "+set.files.size()+" 种状态，应用后随电脑自动切换。\n"+roles);
   summary.setTextColor(0xff507964);panel.addView(summary);
  }
  android.view.View preview=new android.view.View(activity){
   final android.graphics.Paint paint=new android.graphics.Paint(3);
   final android.graphics.Bitmap[] images=new android.graphics.Bitmap[theme.frames.length];
   final long began=android.os.SystemClock.uptimeMillis();
   {
    for(int i=0;i<images.length;i++){
     CursorTheme.Frame f=theme.frames[i];
     images[i]=android.graphics.Bitmap.createBitmap(f.pixels,f.width,f.height,android.graphics.Bitmap.Config.ARGB_8888);
    }
   }
   protected void onDraw(android.graphics.Canvas canvas){
    int cell=CastPanels.dp(activity,16);
    for(int y=0;y<getHeight();y+=cell)for(int x=0;x<getWidth();x+=cell){
     paint.setColor(((x/cell+y/cell)&1)==0?0xffeeeeee:0xffdddddd);canvas.drawRect(x,y,x+cell,y+cell,paint);
    }
    long total=0;for(int duration:theme.durations)total+=duration;
    long phase=(android.os.SystemClock.uptimeMillis()-began)%total;int step=0;
    while(step<theme.durations.length-1&&phase>=theme.durations[step])phase-=theme.durations[step++];
    int index=theme.sequence[step];CursorTheme.Frame frame=theme.frames[index];
    float scale=Math.min(CastPanels.dp(activity,96)/(float)Math.max(frame.width,frame.height),Math.min(getWidth()/(float)frame.width,getHeight()/(float)frame.height));
    float left=(getWidth()-frame.width*scale)/2,top=(getHeight()-frame.height*scale)/2;
    paint.setFilterBitmap(true);
    canvas.drawBitmap(images[index],null,new android.graphics.RectF(left,top,left+frame.width*scale,top+frame.height*scale),paint);
    if(theme.sequence.length>1&&isShown())postInvalidateDelayed(Math.max(16,theme.durations[step]-phase));
   }
  };
  panel.addView(preview,new LinearLayout.LayoutParams(-1,CastPanels.dp(activity,120)));
  LinearLayout actions=new LinearLayout(activity);panel.addView(actions);
  Button cancel=CastPanels.button(activity,"取消",false),apply=CastPanels.button(activity,"应用光标",true);
  CastPanels.rowButton(actions,cancel,1,40);CastPanels.rowButton(actions,apply,1,40);
  Dialog dialog=CastPanels.show(activity,panel,360);
  cancel.setOnClickListener(v->dialog.dismiss());
  apply.setOnClickListener(v->{
   apply.setEnabled(false);cancel.setEnabled(false);dialog.setCancelable(false);
   worker.execute(()->{
    try{
     android.util.AtomicFile file=new android.util.AtomicFile(new File(activity.getFilesDir(),"cursor-theme.bin"));
     FileOutputStream out=null;
     try{out=file.startWrite();out.write(bytes);file.finishWrite(out);}
     catch(IOException ex){if(out!=null)file.failWrite(out);throw ex;}
     cached=set;
     activity.runOnUiThread(()->{
      activity.getSharedPreferences("VirtualMouse",0).edit().putString("cursor-name",name)
       .putLong("cursor-revision",System.currentTimeMillis()).putInt("cursor-style",3).apply();
      dialog.dismiss();
      Toast.makeText(activity,"已应用 "+name,Toast.LENGTH_SHORT).show();
     });
    }catch(Exception ex){
     activity.runOnUiThread(()->{apply.setEnabled(true);cancel.setEnabled(true);dialog.setCancelable(true);});
     error(activity,ex);
    }
   });
  });
 }
 static CursorTheme load(Context context){return load(context,"arrow");}
 static CursorTheme load(Context context,String role){
  if(cached==null)try{
   android.util.AtomicFile file=new android.util.AtomicFile(new File(context.getFilesDir(),"cursor-theme.bin"));
   cached=CursorSet.read(read(file.openRead(),32*1024*1024));
  }catch(Exception ignored){}
  try{return cached==null?null:cached.get(role);}catch(Exception ignored){return null;}
 }
 static void error(Activity activity,Exception ex){
  activity.runOnUiThread(()->{if(!activity.isFinishing()&&!activity.isDestroyed())
   new AlertDialog.Builder(activity).setTitle("无法导入光标").setMessage(ex.getMessage()==null?"请重新选择 CUR 或 ANI 文件":ex.getMessage()).setPositiveButton("知道了",null).show();});
 }
}
