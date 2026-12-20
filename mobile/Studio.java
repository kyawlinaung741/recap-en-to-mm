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
        label(panel,"PC STUDIO    /    Wi-Fi",20);
        label(panel,"PC မှာ mobile/PC-Bridge.bat ဖွင့်ပြီး ကုဒ်ထည့်ပါ။ ကိုယ်ပိုင် Wi-Fi တစ်ခုတည်း သုံးပါ။",14);
        code=new EditText(m);
        code.setHint("IP   PIN   TOKEN");
        code.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);
        code.setSaveEnabled(false);
        panel.addView(code);
        button(panel,"ချိတ်ဆက်မယ်  /  Refresh",false,v->refresh());
        progress=label(panel,"",15);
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
        check("logo","PC ရှိ mobile/logo.png ထည့်မယ်",false);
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
    JSONObject options() throws JSONException {
        JSONObject o=new JSONObject();
        for(String key:inputs.keySet()){
            View v=inputs.get(key);
            if(v instanceof CheckBox)o.put(key,((CheckBox)v).isChecked());
            else if(v instanceof Spinner)o.put(key,((Spinner)v).getSelectedItem().toString());
            else o.put(key,((EditText)v).getText().toString());
        }
        return o.put("seconds",o.getString("mode").equals("split")?m.partSeconds():60);
    }
    void open(){dialog.show();scroll.scrollTo(0,0);if(!active&&!code.getText().toString().isEmpty())refresh();}
    void progressStop(){progress.removeCallbacks(poll);}
    void close(){closed=true;progressStop();dialog.dismiss();}
    void confirm(){
        if(m.source==null){progress.setText("ပင်မစာမျက်နှာမှာ MP4 ရွေးပါ");scroll.scrollTo(0,0);return;}
        try{
            JSONObject opts=options();
            Uri src=m.source;
            new AlertDialog.Builder(m).setTitle("Start  /  "+opts.getString("mode"))
                .setMessage("PC မှာ အလုပ်အသစ် စမယ်။ အရင်ဖိုင်တွေကို PC မှာ ဆက်သိမ်းထားပါမယ်။")
                .setNegativeButton("Cancel",null).setPositiveButton("Start",(d,w)->{
                    scroll.scrollTo(0,0);
                    run(c->c.call("/upload",opts,src),this::show);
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
    void finish(){dialog.getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);active=false;code.setEnabled(true);upload.setEnabled(true);}
    void failure(Exception e){
        progress.setText("မအောင်မြင်ပါ • "+e.getClass().getSimpleName()+" "+e.getMessage()+"\nPC၊ ကုဒ်နဲ့ Wi-Fi စစ်ပြီး Refresh နှိပ်ပါ။");
    }
    void refresh(){run(c->c.call("/status",null,null),this::show);}
    void action(String op){
        try{
            JSONObject cmd=new JSONObject().put("op",op).put("job",job);
            if(op.equals("resume")&&current.equals("review"))cmd.put("options",options());
            run(c->c.call("/action",cmd,null),o->refresh());
        }catch(Exception e){failure(e);}
    }
    void show(JSONObject s)throws Exception{
        String id=s.getString("job");
        if(!id.equals(job))line=0;
        job=id; current=s.getString("state");
        progress.setText("PC  •  "+current+"  "+s.optString("message"));
        results.removeAllViews();
        boolean busy=current.equals("running")||current.equals("uploading");
        upload.setEnabled(!busy);
        if(busy){
            button(results,"ရပ်မယ်",false,v->action("stop"));
            if(dialog.isShowing())progress.postDelayed(poll,3000);
            return;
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
            if(parts.length!=3||!parts[0].matches("[0-9.]+")||!parts[1].matches("[a-f0-9]{32}")||
                !parts[2].matches("[a-f0-9]{24}"))throw new IOException("IP PIN TOKEN");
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
            HttpsURLConnection c=(HttpsURLConnection)URI.create("https://"+host+":8765"+path).toURL().openConnection(Proxy.NO_PROXY);
            c.setSSLSocketFactory(factory);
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
        JSONObject call(String path,JSONObject data,Uri source)throws Exception{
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
                                transfer(in,out,size,"Upload");
                            }
                        }
                    }else{
                        c.setRequestProperty("Content-Type","application/json");
                        c.setFixedLengthStreamingMode(json.length);
                        try(OutputStream out=c.getOutputStream()){out.write(json);}
                    }
                }
                if(c.getResponseCode()!=200)throw new IOException("HTTP "+c.getResponseCode());
                try(BufferedReader in=new BufferedReader(new InputStreamReader(c.getInputStream(),"UTF-8"))){
                    return new JSONObject(in.readLine());
                }
            }finally{c.disconnect();}
        }
        JSONObject download(String id,int index,String name)throws Exception{
            HttpsURLConnection c=connect("/files/"+id+"/"+index);
            ContentResolver resolver=m.getContentResolver();
            Uri uri=null;boolean done=false;
            try{
                if(c.getResponseCode()!=200||c.getContentLengthLong()<=0)throw new IOException("Refresh");
                String type=name.endsWith(".mp4")?"video/mp4":name.endsWith(".srt")?"application/x-subrip":"audio/wav";
                ContentValues v=new ContentValues();
                v.put(MediaStore.Downloads.DISPLAY_NAME,name);
                v.put(MediaStore.Downloads.MIME_TYPE,type);
                v.put(MediaStore.Downloads.RELATIVE_PATH,"Download/Recap Myanmar");
                v.put(MediaStore.Downloads.IS_PENDING,1);
                uri=resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI,v);
                if(uri==null)throw new IOException("storage");
                try(InputStream in=c.getInputStream();OutputStream out=resolver.openOutputStream(uri)){
                    transfer(in,out,c.getContentLengthLong(),"Download");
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
