package mm.recap.studio;

import android.app.*;
import android.content.*;
import android.content.res.AssetFileDescriptor;
import android.net.Uri;
import android.provider.MediaStore;
import android.text.InputType;
import android.util.Base64;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.net.*;
import java.security.MessageDigest;
import java.security.cert.*;
import java.util.*;
import javax.net.ssl.*;
import org.json.*;

final class Studio {
    final Main m;
    final JSONObject layout=new JSONObject();
    android.graphics.Bitmap logoImage;

    String uploading="";
    int previewIndex;
    volatile boolean stopUploads;
    Button stopBatch;
    final Dialog dialog;
    final LinearLayout panel, fields, results;
    final ScrollView scroll;
    final EditText code;
    final TextView progress;
    final Map<String,View> inputs=new LinkedHashMap<>();
    final Button upload;
    String job="", current="";
    int line=0;
    volatile boolean closed;
    boolean active;
    final Runnable poll=()->refresh();

    Studio(Main parent){
        m=parent;
        dialog=new Dialog(m,android.R.style.Theme_Material_NoActionBar);
        scroll=new ScrollView(m);
        panel=box(); scroll.addView(panel);
        panel.setPadding(m.dp(20),m.dp(38),m.dp(20),m.dp(44));
        panel.setBackgroundColor(0xff0b1220);
        dialog.setContentView(scroll);
        dialog.setOnDismissListener(d->progressStop());
        button(panel,"‹   Recap Studio",false,v->dialog.dismiss());
        label(panel,"PC STUDIO    /    LAN + Internet",20);
        label(panel,"Wi-Fi တူရင် PC-Bridge.bat သုံးပါ။ VPN မသုံးဘဲ အဝေးကချိတ်ဖို့ PC-Internet.bat ဖွင့်ပြီး WEB ကုဒ်ကို ထည့်ပါ။ Cloudflare မှတစ်ဆင့် ပို့မှာမို့ လျှို့ဝှက်ဖိုင်တွေ မသုံးပါနဲ့။",14);
        code=new EditText(m);
        code.setHint("WEB …   /   IP PIN TOKEN");
        code.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);
        code.setSaveEnabled(false);
        panel.addView(code);
        button(panel,"ချိတ်ဆက်မယ်  /  Refresh",false,v->refresh());
        progress=label(panel,"",15);
        stopBatch=button(panel,"နောက်ထပ်ဖိုင်ပို့တာ ရပ်မယ်",false,v->stopUploads=true);
        stopBatch.setVisibility(View.GONE);
        results=box();panel.addView(results);
        fields=box();panel.addView(fields);
        label(fields,"01    /    Video",18);
        choice("mode","လုပ်ဆောင်ချက်","dub","split");
        choice("ratio","Frame","Original","9:16","16:9","1:1");
        choice("fill","နောက်ခံ","blur","black","crop");
        choice("quality","Resolution","720","480","1080");
        input("title","ခေါင်းစဉ်  /  Title");
        LinearLayout dubFields=box(),splitFields=box();
        int common=fields.getChildCount();
        label(fields,"02    /    Dub   •   မြန်မာအသံ",18);
        choice("language","မူရင်းဘာသာ","auto","en","zh","hi","ko","ja","th","vi","id","ms","tl","es","pt","fr","de","it","ru","tr","ar","bn","ta","te","ur");
        choice("voice","အသံ","my-MM-ThihaNeural","my-MM-NilarNeural","gemini:Charon","gemini:Algenib","gemini:Orus","gemini:Iapetus","gemini:Puck","gemini:Gacrux","gemini:Sulafat","gemini:Kore","gemini:Achernar","gemini:Leda");
        choice("rate","Edge speed %","0","-20","-10","10","20","30","50");
        choice("pitch","Edge pitch Hz","0","-10","-5","5","10");
        choice("volume","Volume %","100","50","75","125","150","200");
        choice("zoom","Zoom %","100","105","110","120","130");
        input("direction","Gemini အသံပြောဟန်");
        input("text","ထပ်ဆောင်းစာသား");
        check("review","အသံမထုတ်ခင် စာပြင်မယ်",true);
        check("subs","မြန်မာစာတန်းထိုးမယ်",false);
        choice("size","စာတန်းအရွယ်","48","32","40","56","64","72");
        choice("color","စာတန်းအရောင် • White / Gold / Mint","#FFFFFF","#FFDE59","#66FFCC");
        choice("position","စာတန်းနေရာ • အပေါ်ကနေ %","92","80","65","50","20");
        check("bold","စာလုံးအထူ",false);
        choice("blur","မူရင်းစာတန်း ဖုံးရန် blur","off","top","bottom");
        check("logo","Logo ထည့်မယ် (မရွေးရင် PC mobile/logo.png)",false);
        button(fields,"ဖုန်းထဲက Logo ရွေးမယ်",false,v->m.startActivityForResult(
            new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("image/*"),3));
        check("subBox","စာတန်းနောက်ခံ",true);
        choice("speed","Smart Sync • အမြန်ဆုံး %","150","100","125","175","200");
        choice("slow","Smart Sync • အနှေးအတွက် ကြာချိန် %","135","100","120","150","175","200");
        check("smooth","Smooth freeze",false);
        check("mirror","ရုပ်ပုံ ဘယ်ညာပြောင်းမယ်",false);
        check("pauses","အသံကြား ခဏနားမယ်",true);
        check("audioOnly","အသံဖိုင်ပဲ ထုတ်မယ်",false);
        while(fields.getChildCount()>common){
            View child=fields.getChildAt(common); fields.removeViewAt(common);dubFields.addView(child);
        }
        label(fields,"02    /    Split   •   အပိုင်းခွဲ",18);
        label(fields,"ပင်မစာမျက်နှာက ကြာချိန်ကို သုံးပါမယ်။",14);
        check("smart","စကားပြောနားတဲ့နေရာမှာ ဖြတ်မယ်",true);
        check("label","Part နံပါတ်ထည့်မယ်",false);
        input("partTemplate","Part {n}   /   အပိုင်း {mm} / {total}");
        check("partBox","Part နောက်ခံ",true);
        check("textBox","စာသား နောက်ခံ",true);
        while(fields.getChildCount()>common){
            View child=fields.getChildAt(common);fields.removeViewAt(common);splitFields.addView(child);
        }
        fields.addView(dubFields);fields.addView(splitFields);
        splitFields.setVisibility(View.GONE);
        ((Spinner)inputs.get("mode")).setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){
            public void onItemSelected(AdapterView<?> a,View v,int index,long id){
                dubFields.setVisibility(index==0?View.VISIBLE:View.GONE);
                splitFields.setVisibility(index==1?View.VISIBLE:View.GONE);
            }
            public void onNothingSelected(AdapterView<?> a){}
        });
        label(fields,"မူရင်း MP4 ကို PC ဆီ ပို့ပါမယ်။ Dub အတွက် Gemini နဲ့ အသံဝန်ဆောင်မှုတွေ သုံးပါမယ်။ API ကြေး ကျနိုင်ပါတယ်။",14);
        button(panel,"Overlay Editor   /   နေရာရွှေ့မယ်",false,v->{
            if(m.batch.isEmpty()){Toast.makeText(m,"MP4 ရွေးပါ",Toast.LENGTH_SHORT).show();return;}
            previewIndex=0;
            new LayoutEditor(this).open();
        });
        upload=button(panel,"PC ဆီပို့ပြီး စမယ်",true,v->confirm());
    }

    LinearLayout box(){
        LinearLayout b=new LinearLayout(m); b.setOrientation(LinearLayout.VERTICAL);return b;
    }
    TextView label(LinearLayout b,String s,int size){
        TextView t=new TextView(m);t.setTextColor(size>14?Main.MINT:Main.MUTED);
        t.setTextSize(size);t.setText(s);t.setPadding(0,m.dp(14),0,m.dp(5));b.addView(t);return t;
    }
    Button button(LinearLayout b,String text,boolean primary,View.OnClickListener listener){
        Button v=m.button(text,primary);v.setOnClickListener(listener);
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);
        p.topMargin=m.dp(8);b.addView(v,p);return v;
    }
    void choice(String key,String name,String... items){
        label(fields,name,14);
        Spinner s=new Spinner(m);
        s.setAdapter(new ArrayAdapter<String>(m,android.R.layout.simple_spinner_dropdown_item,items));
        fields.addView(s,-1,m.dp(50));inputs.put(key,s);
    }
    void check(String key,String name,boolean checked){
        CheckBox c=new CheckBox(m);c.setText(name);c.setChecked(checked);
        fields.addView(c);inputs.put(key,c);
    }
    void input(String key,String hint){
        EditText e=new EditText(m);e.setHint(hint);fields.addView(e);inputs.put(key,e);
    }
    void logo(Uri uri){
        new Thread(()->{
            try{
                android.graphics.ImageDecoder.Source source=android.graphics.ImageDecoder.createSource(m.getContentResolver(),uri);
                android.graphics.Bitmap b=android.graphics.ImageDecoder.decodeBitmap(source,(decoder,info,src)->{
                    decoder.setAllocator(android.graphics.ImageDecoder.ALLOCATOR_SOFTWARE);
                    int n=Math.max(info.getSize().getWidth(),info.getSize().getHeight());
                    decoder.setTargetSampleSize(Math.max(1,(n+511)/512));
                });
                m.runOnUiThread(()->{
                    logoImage=b;
                    ((CheckBox)inputs.get("logo")).setChecked(true);
                    Toast.makeText(m,"Logo ✓",Toast.LENGTH_SHORT).show();
                });
            }catch(Exception e){m.runOnUiThread(()->failure(e));}
        }).start();
    }
    String name(Uri uri){
        try(android.database.Cursor cur=m.getContentResolver().query(uri,new String[]{"_display_name"},null,null,null)){
            if(cur!=null&&cur.moveToFirst())return cur.getString(0);
        }catch(Exception ignored){}
        return "Video";
    }
    JSONObject options() throws JSONException {
        JSONObject o=new JSONObject();
        for(String key:inputs.keySet()){
            View v=inputs.get(key);
            if(v instanceof CheckBox)o.put(key,((CheckBox)v).isChecked());
            else if(v instanceof Spinner)o.put(key,((Spinner)v).getSelectedItem().toString());
            else o.put(key,((EditText)v).getText().toString());
        }
        for(Iterator<String> i=layout.keys();i.hasNext();){
            String key=i.next();o.put(key,layout.get(key));
        }
        if("split".equals(o.getString("mode")))o.put("logo",false);
        return o.put("seconds",o.getString("mode").equals("split")?m.partSeconds():60);
    }
    void open(){dialog.show();scroll.scrollTo(0,0);if(!active&&!code.getText().toString().isEmpty())refresh();}
    void progressStop(){progress.removeCallbacks(poll);}
    void close(){closed=true;progressStop();dialog.dismiss();}
    void confirm(){
        if(m.source==null){progress.setText("ပင်မစာမျက်နှာမှာ MP4 ရွေးပါ");scroll.scrollTo(0,0);return;}
        try{
            JSONObject opts=options();
            List<Uri> sources=new ArrayList<>(m.batch);
            android.graphics.Bitmap logo=opts.optBoolean("logo")?logoImage:null;
            new AlertDialog.Builder(m).setTitle("Start  /  "+opts.getString("mode"))
                .setMessage("MP4 × "+sources.size()+"  •  အားလုံးကို ဆက်တင်တူတူနဲ့ PC ဆီ ပို့ပါမယ်။")
                .setNegativeButton("Cancel",null).setPositiveButton("Start",(d,w)->{
                    scroll.scrollTo(0,0);
                    stopUploads=false;
                    stopBatch.setVisibility(View.VISIBLE);
                    run(c->{
                        JSONObject state=c.call("/status",null,null);
                        if(!state.has("jobs"))throw new IOException("Update PC Bridge to v0.3");
                        c.attachLogo(opts,logo);
                        int i=0,failed=0;
                        for(Uri src:sources){
                            if(stopUploads||closed)break;
                            uploading=(++i)+"/"+sources.size()+"  ";
                            try{
                                state=c.call("/upload",opts.put("name",name(src)),src);
                            }catch(Exception e){
                                failed++;
                                String warning=uploading+name(src)+" "+e.getMessage();
                                m.runOnUiThread(()->Toast.makeText(m,warning,Toast.LENGTH_LONG).show());
                                if(e instanceof java.net.ConnectException||e instanceof SSLException)throw e;
                            }
                        }
                        uploading="";
                        return state.put("failed",failed);
                    },o->{
                        show(o);
                        if(o.optInt("failed")>0)progress.append(" • Upload failed: "+o.optInt("failed"));
                    });
                }).show();
        }catch(Exception e){Toast.makeText(m,"ကြာချိန် 5–7200 စက္ကန့် သုံးပါ",Toast.LENGTH_LONG).show();}
    }
    interface Work {JSONObject execute(Client c)throws Exception;}
    interface Done {void accept(JSONObject o)throws Exception;}
    void run(Work work,Done done){
        if(active||closed)return;
        dialog.getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        active=true;progressStop();code.setEnabled(false);upload.setEnabled(false);
        progress.setText("ချိတ်ဆက်နေပါတယ်…");
        String pair=code.getText().toString().trim();
        new Thread(()->{
            try{
                JSONObject answer=work.execute(new Client(pair));
                m.runOnUiThread(()->{
                    finish();
                    if(!closed)try{done.accept(answer);}catch(Exception e){failure(e);}
                });
            }catch(Exception e){m.runOnUiThread(()->{finish();failure(e);});}
        }).start();
    }
    void finish(){stopBatch.setVisibility(View.GONE);uploading="";dialog.getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);active=false;code.setEnabled(true);upload.setEnabled(true);}
    void failure(Exception e){
        progress.setText("မအောင်မြင်ပါ • "+e.getClass().getSimpleName()+" "+e.getMessage()+"\nPC၊ ကုဒ်နဲ့ Wi-Fi စစ်ပြီး Refresh နှိပ်ပါ။");
    }
    void refresh(){String path=job.isEmpty()?"/status":"/status/"+job;run(c->c.call(path,null,null),this::show);}
    void action(String op){
        try{
            JSONObject cmd=new JSONObject().put("op",op).put("job",job);
            if(op.equals("apply")){
                cmd.put("op","resume");cmd.put("options",options());
            }
            android.graphics.Bitmap logo=logoImage;
            run(c->{
                if(cmd.has("options"))c.attachLogo(cmd.getJSONObject("options"),logo);
                return c.call("/action",cmd,null);
            },o->refresh());
        }catch(Exception e){failure(e);}
    }
    void show(JSONObject s)throws Exception{
        String id=s.getString("job");
        if(!id.equals(job))line=0;
        job=id; current=s.getString("state");
        progress.setText("PC  •  "+current+"  "+s.optString("message"));
        results.removeAllViews();
        JSONArray jobs=s.optJSONArray("jobs");

        if(jobs!=null&&jobs.length()>0){
            ArrayList<String> titles=new ArrayList<>(),ids=new ArrayList<>();
            int focus=0;
            for(int i=0;i<jobs.length();i++){
                JSONObject entry=jobs.getJSONObject(i);
                String key=entry.getString("job"),state=entry.getString("state");

                if(key.equals(job))focus=i;
                titles.add((i+1)+"  "+state+"  •  "+entry.getString("name"));ids.add(key);
            }
            button(results,"Batch ("+jobs.length()+")  ▾  "+titles.get(focus),false,v->{
                progressStop();
                new AlertDialog.Builder(m).setTitle("Batch queue").setItems(titles.toArray(new String[0]),(d,k)->{
                    if(!ids.get(k).equals(job))line=0;
                    job=ids.get(k);refresh();
                }).setOnCancelListener(d->refresh()).show();
            });
        }
        if(jobs!=null&&jobs.length()>1)button(results,"↓   Batch   /   ပြီးတဲ့ဖိုင်အားလုံး",false,v->run(c->{
            JSONArray done=c.call("/completed",null,null).getJSONArray("completed");
            int count=0;
            for(int i=0;i<done.length();i++){
                JSONObject entry=done.getJSONObject(i);
                JSONArray list=entry.getJSONArray("files");
                for(int k=0;k<list.length();k++){
                    String key=entry.getString("job");
                    c.download(key,k,key+"_"+list.getString(k));count++;
                }
            }
            return new JSONObject().put("count",count);
        },o->progress.setText("Download / Recap Myanmar  •  "+o.getInt("count")+" files")));
        boolean busy=current.equals("running")||current.equals("queued")||current.equals("uploading");
        if(busy){
            button(results,"ရပ်မယ်",false,v->action("stop"));
            if(dialog.isShowing())progress.postDelayed(poll,3000);
            return;
        }
        if(s.optBoolean("review")||"split".equals(s.optString("mode"))){
            button(results,"လက်ရှိဆက်တင်နဲ့ ပြန်ထုတ်မယ်",false,v->{
                if(!s.optString("mode").equals(((Spinner)inputs.get("mode")).getSelectedItem().toString())){
                    Toast.makeText(m,"Select mode: "+s.optString("mode"),Toast.LENGTH_SHORT).show();return;
                }
                action("apply");
            });
        }
        if(s.optBoolean("review")){
            button(results,"စာသားပြင်မယ်  /  Edit narration",false,v->edit(line));
        }
        if(!current.equals("idle")&&!current.equals("done"))
            button(results,"ဆက်လုပ်မယ်  /  Render",true,v->action("resume"));
        JSONArray files=s.getJSONArray("files");
        if(files.length()>1)button(results,"ဖိုင်အားလုံး သိမ်းမယ်",true,v->run(c->{
            for(int k=0;k<files.length();k++)c.download(id,k,files.getString(k));
            return new JSONObject();
        },o->progress.setText("Download / Recap Myanmar  •  "+files.length()+" files")));
        for(int i=0;i<files.length();i++){
            int index=i;String name=files.getString(i);
            button(results,"↓  "+name,false,v->run(c->c.download(id,index,name),o->{
                progress.setText("Download / Recap Myanmar  •  "+name);
                button(results,"Share   /   "+name,false,w->m.shareFile(Uri.parse(o.optString("uri")),o.optString("type")));
            }));
        }
    }
    void edit(int index){
        run(c->c.call("/action",new JSONObject().put("op","line").put("job",job).put("index",index),null),o->{
            line=index; int count=o.getInt("count");
            LinearLayout b=box();
            label(b,o.getString("source"),14);
            EditText text=new EditText(m);text.setText(o.getString("text"));b.addView(text);
            AlertDialog popup=new AlertDialog.Builder(m).setTitle((index+1)+" / "+count+"   •   "+o.getDouble("start")+"s")
                .setNegativeButton("Close",null).create();
            EditText jump=new EditText(m);
            jump.setHint("Line 1–"+count);
            jump.setInputType(InputType.TYPE_CLASS_NUMBER); b.addView(jump);
            button(b,"Go",false,v->{
                try{
                    int n=Integer.parseInt(jump.getText().toString());
                    if(n<1||n>count)throw new NumberFormatException();
                    popup.dismiss();edit(n-1);
                }catch(NumberFormatException e){jump.setError("1–"+count);}
            });
            if(index>0)button(b,"‹  Previous",false,v->{popup.dismiss();edit(index-1);});
            if(index+1<count)button(b,"Next  ›",false,v->{popup.dismiss();edit(index+1);});
            button(b,"Save  /  သိမ်းမယ်",true,v->{
                String value=text.getText().toString().trim();
                if(value.isEmpty()){text.setError("စာရေးပါ");return;}
                popup.dismiss();
                run(c->c.call("/action",new JSONObject().put("op","edit").put("index",index)
                    .put("job",job).put("text",value),null),r->refresh());
            });
            ScrollView content=new ScrollView(m);
            content.addView(b);
            popup.setView(content);
            popup.show();
        });
    }

    final class Client {
        final String host,token,pin;
        final SSLSocketFactory factory;
        Client(String pair)throws Exception{
            String[] parts=pair.split("\\s+");
            if(parts.length==3&&"WEB".equals(parts[0])&&
                parts[1].matches("[a-z0-9-]{1,63}\\.trycloudflare\\.com")&&parts[2].matches("[a-f0-9]{48}")){
                host=parts[1];token=parts[2];pin=null;factory=null;return;
            }
            if(parts.length!=3||!parts[0].matches("[0-9.]+")||!parts[1].matches("[a-f0-9]{32}")||
                !parts[2].matches("[a-f0-9]{24}"))throw new IOException("WEB code or IP PIN TOKEN");
            host=parts[0];pin=parts[1];token=parts[2];
            SSLContext ctx=SSLContext.getInstance("TLS");
            ctx.init(null,new TrustManager[]{new X509TrustManager(){
                public X509Certificate[] getAcceptedIssuers(){return new X509Certificate[0];}
                public void checkClientTrusted(X509Certificate[] chain,String type)throws CertificateException{
                    throw new CertificateException();
                }
                public void checkServerTrusted(X509Certificate[] chain,String type)throws CertificateException{
                    if(chain==null||chain.length==0)throw new CertificateException();
                    try{
                        byte[] hash=MessageDigest.getInstance("SHA-256").digest(chain[0].getEncoded());
                        StringBuilder s=new StringBuilder();
                        for(int i=0;i<16;i++)s.append(String.format(Locale.US,"%02x",hash[i]&255));
                        if(!s.toString().equals(pin))throw new CertificateException("Wrong PC pin");
                    }catch(java.security.NoSuchAlgorithmException e){throw new CertificateException(e);}
                }
            }},null);
            factory=ctx.getSocketFactory();
        }
        HttpsURLConnection connect(String path)throws Exception{
            HttpsURLConnection c=(HttpsURLConnection)URI.create("https://"+host+(pin==null?"":":8765")+path).toURL().openConnection(Proxy.NO_PROXY);
            if(factory!=null)c.setSSLSocketFactory(factory);
            c.setUseCaches(false);
            c.setRequestProperty("Accept-Encoding","identity");
            c.setInstanceFollowRedirects(false);
            c.setConnectTimeout(12000); c.setReadTimeout(90000);
            c.setRequestProperty("Authorization","Bearer "+token);
            return c;
        }
        void transfer(InputStream in,OutputStream out,long length,String name)throws IOException{
            byte[] buf=new byte[131072];long total=0;int last=-1;
            while(total<length){
                if(closed)throw new InterruptedIOException();
                int n=in.read(buf,0,(int)Math.min(buf.length,length-total));
                if(n<0)throw new EOFException();
                out.write(buf,0,n);total+=n;
                int pct=(int)(100*total/length);
                if(pct!=last){
                    last=pct;
                    m.runOnUiThread(()->progress.setText(name+"   "+pct+"%"));
                }
            }
        }
        void attachLogo(JSONObject opts,android.graphics.Bitmap logo)throws Exception{
            if(logo==null||!opts.optBoolean("logo"))return;
            ByteArrayOutputStream png=new ByteArrayOutputStream();
            logo.compress(android.graphics.Bitmap.CompressFormat.PNG,100,png);
            String id=call("/logo",new JSONObject().put("png",Base64.encodeToString(png.toByteArray(),Base64.NO_WRAP)),null).getString("id");
            opts.put("logoID",id);
        }
        JSONObject response(HttpsURLConnection c)throws Exception{
            if(c.getResponseCode()!=200)throw new IOException("HTTP "+c.getResponseCode());
            try(BufferedReader in=new BufferedReader(new InputStreamReader(c.getInputStream(),"UTF-8"))){
                return new JSONObject(in.readLine());
            }
        }
        JSONObject chunks(JSONObject opts,Uri source)throws Exception{
            String key=UUID.randomUUID().toString().replace("-","");
            String config=Base64.encodeToString(opts.toString().getBytes("UTF-8"),Base64.NO_WRAP);
            try(AssetFileDescriptor fd=m.getContentResolver().openAssetFileDescriptor(source,"r")){
                long size=fd.getLength();
                if(size<12||size>8589934592L)throw new IOException("Use a local MP4 up to 8 GB");
                byte[] block=new byte[2*1024*1024];
                try(DataInputStream in=new DataInputStream(fd.createInputStream())){
                    for(long offset=0;offset<size;){
                        int length=(int)Math.min(block.length,size-offset);
                        in.readFully(block,0,length);
                        JSONObject answer=null;
                        for(int attempt=0;attempt<3;attempt++){
                            if(closed||stopUploads)throw new InterruptedIOException("Stopped");
                            String label=uploading+"  "+(offset*100/size)+"%"+(attempt==0?"":"  Retry "+attempt);
                            m.runOnUiThread(()->progress.setText(label));
                            HttpsURLConnection c=connect("/chunks/"+key+"/"+offset+"/"+size);
                            try{
                                c.setRequestMethod("POST");c.setDoOutput(true);
                                if(offset==0)c.setRequestProperty("X-Options",config);
                                c.setRequestProperty("Content-Type","application/octet-stream");
                                c.setFixedLengthStreamingMode(length);
                                try(OutputStream out=c.getOutputStream()){out.write(block,0,length);}
                                answer=response(c);
                                break;
                            }catch(IOException e){
                                if(attempt==2||e instanceof SSLHandshakeException)throw e;
                                Thread.sleep(1200L*(attempt+1));
                            }finally{c.disconnect();}
                        }
                        offset+=length;
                        if(offset==size)return answer;
                        if(answer==null||answer.optLong("next")!=offset)throw new IOException("Upload interrupted");
                    }
                }
            }
            throw new EOFException();
        }
        JSONObject call(String path,JSONObject data,Uri source)throws Exception{
            if(source!=null&&pin==null)return chunks(data,source);
            HttpsURLConnection c=connect(path);
            try{
                if(data!=null){
                    byte[] json=data.toString().getBytes("UTF-8");
                    c.setDoOutput(true);c.setRequestMethod("POST");
                    if(source!=null){
                        c.setRequestProperty("X-Options",Base64.encodeToString(json,Base64.NO_WRAP));
                        c.setRequestProperty("Content-Type","video/mp4");
                        try(AssetFileDescriptor fd=m.getContentResolver().openAssetFileDescriptor(source,"r")){
                            long size=fd.getLength();
                            if(size<12||size>8589934592L)throw new IOException("Use a local MP4 up to 8 GB");
                            c.setFixedLengthStreamingMode(size);
                            try(InputStream in=fd.createInputStream();OutputStream out=c.getOutputStream()){
                                transfer(in,out,size,uploading+"Upload");
                            }
                        }
                    }else{
                        c.setRequestProperty("Content-Type","application/json");
                        c.setFixedLengthStreamingMode(json.length);
                        try(OutputStream out=c.getOutputStream()){out.write(json);}
                    }
                }
                return response(c);
            }finally{c.disconnect();}
        }
        JSONObject download(String id,int index,String name)throws Exception{
            HttpsURLConnection c=connect("/files/"+id+"/"+index);
            ContentResolver resolver=m.getContentResolver();
            Uri uri=null;boolean done=false;
            try{
                if(c.getResponseCode()!=200)throw new IOException("HTTP "+c.getResponseCode());
                String reported=c.getHeaderField("X-Recap-Size");
                long length=reported==null?c.getContentLengthLong():Long.parseLong(reported);
                if(length<=0)throw new IOException("Refresh");
                String type=name.endsWith(".mp4")?"video/mp4":name.endsWith(".srt")?"application/x-subrip":"audio/wav";
                ContentValues v=new ContentValues();
                v.put(MediaStore.Downloads.DISPLAY_NAME,name);
                v.put(MediaStore.Downloads.MIME_TYPE,type);
                v.put(MediaStore.Downloads.RELATIVE_PATH,"Download/Recap Myanmar");
                v.put(MediaStore.Downloads.IS_PENDING,1);
                uri=resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI,v);
                if(uri==null)throw new IOException("storage");
                try(InputStream in=c.getInputStream();OutputStream out=resolver.openOutputStream(uri)){
                    transfer(in,out,length,"Download");
                }
                v.clear();v.put(MediaStore.Downloads.IS_PENDING,0);
                if(resolver.update(uri,v,null,null)!=1)throw new IOException("storage");
                done=true;
                return new JSONObject().put("uri",uri.toString()).put("type",type);
            }finally{
                c.disconnect();
                if(!done&&uri!=null)resolver.delete(uri,null,null);
            }
        }
    }
}
