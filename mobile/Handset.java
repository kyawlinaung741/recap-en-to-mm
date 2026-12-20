package mm.recap.studio;

import android.app.*;
import android.content.*;
import android.view.*;
import android.widget.*;
import android.text.InputType;
import org.json.*;
import java.util.*;

final class Handset {
    final Main m;
    final Studio ui;
    final Dialog dialog;
    final LinearLayout panel;
    final ScrollView scroll;
    final TextView progress;
    final EditText key;
    String imported="";
    int importId;
    final TextView keyStatus;
    final Map<String,View> fields=new LinkedHashMap<>();
    final JSONObject layout=new JSONObject();
    final Button start, quickStart;
    final Runnable tick=this::update;
    Handset(Studio s){
        ui=s;m=ui.m;
        if(android.os.Build.VERSION.SDK_INT>=33 && m.checkSelfPermission("android.permission.POST_NOTIFICATIONS")!=0)
            m.requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"},60);
        dialog=new Dialog(m,android.R.style.Theme_Material_NoActionBar);
        scroll=new ScrollView(m);panel=s.box();scroll.addView(panel);dialog.setContentView(scroll);
        panel.setPadding(m.dp(20),m.dp(34),m.dp(20),m.dp(44));
        panel.setBackgroundColor(0xff0b1220);
        dialog.setOnDismissListener(d->progressStop());
        ui.button(panel,"‹   Recap Studio",false,v->dialog.dismiss());
        ui.label(panel,"STANDALONE    /    Phone",21);
        progress=ui.label(panel,"",15);
        ui.button(panel,"ရပ်မယ်  /  Stop",false,v->PhoneService.cancel=true);
        choose("task","လုပ်ဆောင်ချက်","Whisper → SRT","Myanmar SRT","Myanmar Dub + MP4","Render + original audio");
        choose("model","Whisper • ပထမအကြိမ် အင်တာနက်လိုတယ်","Tiny","Base");
        choose("language","မူရင်းဘာသာ","auto","en","zh","hi","ko","ja","th","vi","id","ms","tl","es","pt","fr","de","it","ru","tr","ar","bn","ta","te","ur");
        choose("engine","အသံထုတ်စနစ်","Edge TTS","Edge + Gemini fallback","Gemini TTS");
        choose("edgeVoice","Microsoft မြန်မာအသံ","my-MM-NilarNeural","my-MM-ThihaNeural");
        choose("autoSplit","အသံသွင်းပြီး အပိုင်းခွဲမယ် • စက္ကန့်","Off","30","60","180","300","600");
        ui.label(panel,"ဘာသာပြန်ရန် Google၊ Edge အသံအတွက် Microsoft ဆီ စာသားပို့ပါမယ်။ Gemini fallback ရွေးရင် Edge မရတဲ့အခါ Google အသံသုံးပြီး ငွေကျနိုင်ပါတယ်။",14);
        keyStatus=ui.label(panel,"Key ကို ဒီ app ဖွင့်ထားစဉ်သာ မှတ်ထားပါမယ်။",14);
        ui.button(panel,"PC .env / keys.txt ဖိုင်ရွေးပါ",false,v->m.startActivityForResult(
            new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"),4));
        ui.button(panel,"Key ဖယ်မယ်",false,v->clearKeys());
        key=new EditText(m);key.setHint("Gemini API key");
        key.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);
        key.setSaveEnabled(false);key.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);panel.addView(key);
        quickStart=ui.button(panel,"Start / Resume",true,v->begin());
        ui.label(panel,"အသံ၊ ဗီဒီယိုနဲ့ စာတန်း ဆက်တင်များ",15);
        ui.label(panel,"PC model အစဉ် • ပထမဆုံး စမ်းမယ့် model ကို ပြင်နိုင်ပါတယ်။",14);
        input("textModel","Gemini text model",Models.TEXT[0]);
        input("voiceModel","Gemini voice model",Models.TTS[0]);
        choose("speaker","Gemini TTS","Charon","Algenib","Orus","Iapetus","Puck","Gacrux","Sulafat","Kore","Achernar","Leda");
        choose("quality","Video • H.264","720","1080","480");
        choose("ratio","Frame","Original","9:16","16:9","1:1");
        choose("fill","နောက်ခံ","blur","black","crop");
        check("subs","Dub • စာတန်းထိုးမယ်",true);
        choose("size","စာတန်းအရွယ်","48","36","60","72");
        choose("color","စာတန်းအရောင်","#FFFFFF","#FFDE59","#66FFCC");
        check("mirror","ဘယ်ညာပြောင်းမယ်",false);
        input("title","ခေါင်းစဉ်","");input("text","ထပ်ဆောင်းစာသား","");
        check("logo","Logo ထည့်မယ်",false);
        ui.button(panel,"Logo ရွေးမယ်",false,v->m.startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT)
            .addCategory(Intent.CATEGORY_OPENABLE).setType("image/*"),3));
        ui.button(panel,"Overlay Editor",false,v->{
            if(m.batch.isEmpty()){message("MP4 ရွေးပါ");return;}
            try{ui.previewIndex=0;new LayoutEditor(ui,this).open();}catch(Exception e){message(e.toString());}
        });
        ui.label(panel,"ရွေးထားတဲ့ဖိုင်အားလုံး အစဉ်လိုက်လုပ်ပါမယ်။ ပြတ်ရင် မူရင်းဖိုင်နဲ့ ဆက်တင်တူတူ ပြန်ရွေးပြီး Resume လုပ်ပါ။",14);
        start=ui.button(panel,"Start / Resume",true,v->begin());
        ui.button(panel,"မပြီးသေးတဲ့ အလုပ်မှတ်တမ်း ရှင်းမယ်",false,v->{
            if(PhoneService.running)return;
            new AlertDialog.Builder(m).setMessage("Whisper နဲ့ အသံဖိုင်အပိုင်းတွေ ပြန်လုပ်ရပါမယ်။ ရှင်းမလား။")
                .setNegativeButton("Cancel",null).setPositiveButton("Clear",(d,w)->{
                    if(!PhoneService.running)PhoneJob.clear(new java.io.File(m.getFilesDir(),"projects"));
                }).show();
        });
    }
    void clearKeys(){importId++;imported="";key.setText("");keyStatus.setText("Gemini key မရှိပါ");}
    void loadKeys(android.net.Uri uri){
        clearKeys();
        int id=importId;
        keyStatus.setText("Reading…");
        new Thread(()->{
            try(java.io.InputStream in=m.getContentResolver().openInputStream(uri)){
                String value=Models.keys(in);
                m.runOnUiThread(()->{
                    if(id!=importId)return;
                    imported=value;
                    keyStatus.setText("Gemini • "+value.split("\n").length+" key(s) • လက်ဖြင့်ထည့်ရင် ထို key ကိုသာ သုံးပါမယ်။");
                });
            }catch(Exception ex){m.runOnUiThread(()->keyStatus.setText("GEMINI_API_KEY ပါတဲ့ .env / keys.txt ရွေးပါ"));}
        },"ReadKeys").start();
    }
    void message(String text){Toast.makeText(m,text,Toast.LENGTH_LONG).show();}
    void choose(String k,String name,String... items){
        ui.label(panel,name,14);
        Spinner s=new Spinner(m);s.setAdapter(new ArrayAdapter<String>(m,android.R.layout.simple_spinner_dropdown_item,items));
        panel.addView(s,-1,m.dp(48));fields.put(k,s);
    }
    void check(String k,String name,boolean checked){
        CheckBox c=new CheckBox(m);c.setText(name);c.setChecked(checked);panel.addView(c);fields.put(k,c);
    }
    void input(String k,String name,String value){
        EditText e=new EditText(m);e.setHint(name);e.setText(value);e.setSingleLine(true);panel.addView(e);fields.put(k,e);
    }
    JSONObject options()throws JSONException{
        JSONObject o=new JSONObject().put("mode","dub").put("blur","off");
        for(String k:fields.keySet()){
            View f=fields.get(k);
            if(f instanceof Spinner)o.put(k,((Spinner)f).getSelectedItem().toString());
            else if(f instanceof CheckBox)o.put(k,((CheckBox)f).isChecked());
            else o.put(k,((EditText)f).getText().toString().trim());
        }
        for(Iterator<String> i=layout.keys();i.hasNext();){String k=i.next();o.put(k,layout.get(k));}
        return o;
    }
    void openDub(){
        if(!PhoneService.running)((Spinner)fields.get("task")).setSelection(2);
        open();
    }
    void open(){dialog.show();scroll.scrollTo(0,0);update();}
    void update(){
        progressStop();
        progress.setText(PhoneService.status);start.setEnabled(!PhoneService.running);quickStart.setEnabled(!PhoneService.running);
        if(dialog.isShowing())progress.postDelayed(tick,800);
    }
    void progressStop(){progress.removeCallbacks(tick);}
    void begin(){
        if(m.batch.isEmpty()){message("MP4 ရွေးပါ");return;}
        try{
            JSONObject o=options();
            String typed=key.getText().toString().trim();
            String api=typed.isEmpty()?imported:typed;
            boolean online=o.getString("task").startsWith("Myanmar");
            if(online&&api.isEmpty()){key.setError("Gemini key");key.requestFocus();return;}
            if(o.optBoolean("logo")&&ui.logoImage==null){message("Logo ရွေးပါ");return;}
            new AlertDialog.Builder(m).setTitle(o.getString("task")+"   × "+m.batch.size())
                .setMessage(online?"Google Gemini • "+o.getString("textModel")+(o.getString("task").startsWith("Myanmar Dub")?"\n"+o.getString("engine")+" • "+o.getString("edgeVoice"):"")+"\nGemini API ကုန်ကျစရိတ် ရှိနိုင်ပါတယ်။":"ဖုန်းထဲမှာ အလုပ်လုပ်ပါမယ်။")
                .setNegativeButton("Cancel",null).setPositiveButton("Start",(d,w)->{
                    try{
                        PhoneService.launch(m,o,online?api:"",ui.logoImage);
                        key.setText("");scroll.scrollTo(0,0);update();
                    }catch(Exception e){message(e.toString());}
                }).show();
        }catch(Exception e){message(e.toString());}
    }
}
