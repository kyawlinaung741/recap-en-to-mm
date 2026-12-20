package mm.recap.studio;

import android.app.Activity;
import android.content.*;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.media.*;
import android.net.Uri;
import android.os.*;
import android.provider.MediaStore;
import android.view.*;
import android.widget.*;
import java.nio.ByteBuffer;
import java.util.Locale;

public class Main extends Activity {
    static final int MINT=0xff64ebc6, WHITE=0xfff5f8ff, MUTED=0xffb1bfd4, PANEL=0xff1a263b;
    LinearLayout column, presets;
    VideoView player;
    TextView info, status;
    Button pick, save;
    int seconds=60;
    boolean busy, pendingDub;
    volatile boolean cancel;
    final java.util.ArrayList<Uri> batch=new java.util.ArrayList<>();
    Uri source, replacement, lastOutput;
    CheckBox mute, single;
    EditText duration, from, until;
    Button audioPick, share;
    Studio studio;
    Handset phone;
    long chunkUs, trimStart, trimEnd;
    boolean silent, oneFile;

    EditText number(String hint){
        EditText e=new EditText(this);
        e.setInputType(android.text.InputType.TYPE_CLASS_NUMBER);
        e.setHint(hint); e.setTextSize(15); row(e,-2,4); return e;
    }
    int numberOr(EditText e,int fallback){
        String value=e.getText().toString().trim();
        return value.isEmpty()?fallback:Integer.parseInt(value);
    }
    int partSeconds(){
        int n=numberOr(duration,seconds);
        if(n<5||n>7200)throw new IllegalArgumentException();
        return n;
    }
    CheckBox check(String name){
        CheckBox b=new CheckBox(this); b.setText(name);row(b,-2,4);return b;
    }
    void shareFile(Uri uri,String type){
        Intent send=new Intent(Intent.ACTION_SEND).setType(type);
        send.putExtra(Intent.EXTRA_STREAM,uri);
        send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        startActivity(Intent.createChooser(send,"Share"));
    }

    int dp(int n){ return Math.round(n*getResources().getDisplayMetrics().density); }
    GradientDrawable bg(int color){
        GradientDrawable g=new GradientDrawable();
        g.setCornerRadius(dp(14)); g.setColor(color); return g;
    }
    void row(View v,int h,int gap){
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,h);
        p.topMargin=dp(gap); column.addView(v,p);
    }
    TextView label(String s,int size,int color,int gap){
        TextView t=new TextView(this);
        t.setText(s); t.setTextSize(size); t.setTextColor(color);
        row(t,-2,gap); return t;
    }
    Button button(String s,boolean primary){
        Button b=new Button(this);
        b.setAllCaps(false); b.setText(s); b.setTextSize(15);
        paint(b,primary); return b;
    }
    void paint(Button b,boolean active){
        b.setBackground(bg(active?MINT:PANEL));
        b.setTextColor(active?0xff092820:WHITE);
    }
    void choose(int n){
        seconds=n;
        for(int i=0;i<presets.getChildCount();i++){
            Button b=(Button)presets.getChildAt(i);
            paint(b,((Integer)b.getTag())==n);
        }
    }
    public void onCreate(Bundle state){
        super.onCreate(state);
        ScrollView scroll=new ScrollView(this);
        scroll.setBackgroundColor(0xff0b1220);
        column=new LinearLayout(this); column.setOrientation(LinearLayout.VERTICAL);
        scroll.addView(column); setContentView(scroll);
        if(Build.VERSION.SDK_INT>=30) scroll.setOnApplyWindowInsetsListener((v,w)->{
            Insets i=w.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());
            v.setPadding(i.left,i.top,i.right,i.bottom); return w;
        });
        column.setPadding(dp(22),dp(26),dp(22),dp(32));
        label("RECAP   /   MYANMAR",13,MINT,0).setLetterSpacing(.15f);
        label("Recap Studio",31,WHITE,8).setTypeface(Typeface.DEFAULT_BOLD);
        label("0.7   /   Standalone + PC Boost",15,MUTED,3);
        FrameLayout frame=new FrameLayout(this); frame.setBackground(bg(PANEL));
        frame.setClipToOutline(true);
        ImageView icon=new ImageView(this); icon.setImageResource(getApplicationInfo().icon);
        frame.addView(icon,new FrameLayout.LayoutParams(dp(72),dp(72),Gravity.CENTER));
        player=new VideoView(this); player.setVisibility(View.GONE);
        frame.addView(player,new FrameLayout.LayoutParams(-1,-1,Gravity.CENTER));
        row(frame,dp(205),20);
        player.setMediaController(new MediaController(this));
        player.setOnPreparedListener(mp->{
            int s=mp.getDuration()/1000;
            info.setText(String.format(Locale.US,"%02d:%02d   •   %d × %d",s/60,s%60,mp.getVideoWidth(),mp.getVideoHeight()));
            player.seekTo(1);
        });
        player.setOnErrorListener((mp,a,b)->{info.setText("ကြိုကြည့်လို့ မရပါ");return true;});
        info=label("MP4  •  H.264 / H.265",14,MUTED,10);
        pick=button("＋   ဗီဒီယိုရွေးပါ",false); row(pick,dp(54),10);
        pick.setOnClickListener(v->startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT)
            .addCategory(Intent.CATEGORY_OPENABLE).setType("video/mp4").putExtra(Intent.EXTRA_ALLOW_MULTIPLE,true),1));
        label("Batch အတွက် MP4 အများကြီး ရွေးနိုင်ပါတယ်။",13,MUTED,8);
        studio=new Studio(this);
        column.post(studio::startup);
        phone=new Handset(studio);
        Button dub=button("မြန်မာအသံသွင်းမယ်  •  Dub MP4",true);
        row(dub,dp(60),16);
        dub.setOnClickListener(v->{
            if(busy){Toast.makeText(this,"အရင်အလုပ် ပြီးအောင် စောင့်ပါ",Toast.LENGTH_LONG).show();return;}
            if(source==null){pendingDub=true;pick.performClick();return;}
            player.pause();phone.openDub();
        });
        Button localMode=button("Standalone   •   ဖုန်းတစ်လုံးတည်း",false);
        row(localMode,dp(56),16);
        localMode.setOnClickListener(v->{if(!busy){player.pause();phone.open();}});
        Button remote=button("PC Boost   •   လက်တော့ပ်နဲ့ ချိတ်မယ်",false);
        row(remote,dp(56),20);
        remote.setOnClickListener(v->{
            if(!busy){player.pause(); studio.open();}
        });
        label("OFFLINE  •  ဖြတ် / ခွဲ / အသံအစားထိုး",16,MINT,24);
        label("ပထမဖိုင်ကိုသာ ပြင်ပါမယ်။ မြန်မာအသံသွင်းဖို့ အပေါ်က Dub MP4 ကို နှိပ်ပါ။",14,MUTED,8);
        label("တစ်ပိုင်းစာ ကြာချိန်",16,WHITE,24);
        presets=new LinearLayout(this); row(presets,dp(50),10);
        for(int n:new int[]{30,60,180,300}){
            Button b=button(n<60?"30 s":n/60+" min",false); b.setTag(n);
            b.setOnClickListener(v->{duration.setText("");choose(n);});
            LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(0,-1,1);
            if(n!=30)p.leftMargin=dp(6);
            presets.addView(b,p);
        }
        choose(seconds);
        label("နောက်ထပ် keyframe မှာ ဖြတ်တဲ့အတွက် အချိန်အနည်းငယ် ကွာနိုင်ပါတယ်။",13,MUTED,12);
        duration=number("စိတ်ကြိုက် စက္ကန့် (5–7200)");
        from=number("အစ စက္ကန့်  •  0");
        until=number("အဆုံး စက္ကန့်  •  ဗီဒီယိုအဆုံးထိ");
        single=check("မခွဲဘဲ တစ်ဖိုင်တည်း သိမ်းမယ်");
        mute=check("အသံပိတ်မယ်");
        audioPick=button("အသံအစားထိုးရန် M4A ရွေးပါ",false);
        row(audioPick,dp(52),8);
        audioPick.setOnClickListener(v->{
            if(replacement!=null){
                replacement=null;audioPick.setText("အသံအစားထိုးရန် M4A ရွေးပါ");
            }else startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE).setType("audio/*"),2);
        });
        label("AAC အသံဖိုင်ကို ဖြတ်ထားတဲ့ ဗီဒီယိုအစကနေ ဖွင့်ပါမယ်။",13,MUTED,8);
        save=button("Offline • ဖြတ် / ခွဲပြီး သိမ်းမယ်",false); row(save,dp(56),20);
        status=label("Movies / Recap Myanmar",14,MINT,14);
        share=button("နောက်ဆုံးဖိုင် မျှဝေမယ်",false);
        row(share,dp(50),10); share.setVisibility(View.GONE);
        share.setOnClickListener(v->shareFile(lastOutput,"video/mp4"));
        save.setOnClickListener(v->{
            if(busy){cancel=true; save.setEnabled(false);return;}
            if(source==null){pick.performClick();return;}
            try{
                trimStart=numberOr(from,0)*1000000L;
                trimEnd=numberOr(until,Integer.MAX_VALUE)*1000000L;
                if(trimStart<0||trimEnd<=trimStart)throw new IllegalArgumentException();
                oneFile=single.isChecked(); silent=mute.isChecked();
                if(!oneFile)partSeconds();
            }catch(IllegalArgumentException e){status.setText("အချိန် ပြန်စစ်ပါ");return;}
            chunkUs=oneFile?Long.MAX_VALUE:partSeconds()*1000000L;
            share.setVisibility(View.GONE); lastOutput=null;
            player.pause(); cancel=false; toggle(true);
            status.setText("ပြင်ဆင်နေပါတယ်…");
            new Thread(this::split).start();
        });
    }
    protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);
        boolean openDub=request==1&&pendingDub;
        if(request==1)pendingDub=false;
        if(result!=RESULT_OK||data==null)return;
        if(request==4&&data.getData()!=null){phone.loadKeys(data.getData());return;}
        if(request==3&&data.getData()!=null){studio.logo(data.getData());return;}
        if(request==2){
            replacement=data.getData();mute.setChecked(false);
            audioPick.setText("M4A ရွေးပြီး  •  ပြန်ဖြုတ်မယ်");return;
        }
        if(request!=1)return;
        java.util.LinkedHashSet<Uri> selected=new java.util.LinkedHashSet<>();
        ClipData clips=data.getClipData();
        if(clips!=null)for(int i=0;i<clips.getItemCount();i++){
            Uri u=clips.getItemAt(i).getUri(); if(u!=null)selected.add(u);
        }
        if(selected.isEmpty()&&data.getData()!=null)selected.add(data.getData());
        if(selected.isEmpty())return;
        for(Uri u:selected)try{getContentResolver().takePersistableUriPermission(u,Intent.FLAG_GRANT_READ_URI_PERMISSION);}catch(SecurityException ignored){}
        batch.clear();batch.addAll(selected);
        mute.setChecked(false);
        source=batch.get(0); player.setVisibility(View.VISIBLE); player.setVideoURI(source);
        pick.setText(batch.size()+" MP4   •   ပြောင်းရွေးမယ်"); status.setText("Movies / Recap Myanmar");
        if(openDub)phone.openDub();
    }
    void toggle(boolean on){
        for(View control:new View[]{audioPick,mute,single,from,until,duration})control.setEnabled(!on);
        if(!on&&lastOutput!=null)share.setVisibility(View.VISIBLE);
        busy=on; pick.setEnabled(!on); save.setEnabled(true);
        for(int i=0;i<presets.getChildCount();i++) presets.getChildAt(i).setEnabled(!on);
        save.setText(on?"ရပ်မယ်":"Offline • ဖြတ် / ခွဲပြီး သိမ်းမယ်");
        if(on)getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    }
    protected void onDestroy(){cancel=true;if(phone!=null)phone.dialog.dismiss();if(studio!=null)studio.close(); player.stopPlayback(); super.onDestroy();}

    static class AudioMissing extends Exception {private static final long serialVersionUID=1L;}
    void split(){
        int[] count={0};
        String message="";
        try{
            splitMedia(this,source,replacement,silent,trimStart,trimEnd,chunkUs,()->cancel,
                text->runOnUiThread(()->status.setText(text)),file->{lastOutput=file;count[0]++;});
            message=cancel?"ရပ်လိုက်ပါပြီ":"ပြီးပါပြီ";
        }catch(AudioMissing e){
            message="ဒီအပိုင်းမှာ အသံဖတ်မရလို့ မသိမ်းပါ။ မူရင်း AAC အသံနဲ့ ဖြတ်ချိန်ကို စစ်ပါ။";
        }catch(Exception e){
            android.util.Log.e("Recap","Export failed",e);
            message="မသိမ်းနိုင်ပါ။ MP4 (H.264/H.265 + AAC) နဲ့ နေရာလွတ် စစ်ပါ။";
        }finally{
            String result=message+"\n"+count[0]+" ပိုင်း သိမ်းပြီး  •  Movies / Recap Myanmar";
            runOnUiThread(()->{toggle(false);status.setText(result);});
        }
    }
    static void splitMedia(Context ctx,Uri source,Uri replacement,boolean silent,long trimStart,long trimEnd,long chunkUs,
        java.util.function.BooleanSupplier stop,java.util.function.Consumer<String> progress,java.util.function.Consumer<Uri> saved)throws Exception{
        MediaExtractor video=new MediaExtractor(), audio=new MediaExtractor();
        int count=0;
        try{
            video.setDataSource(ctx,source,null);
            MediaFormat vf=null,af=null;
            for(int i=0;i<video.getTrackCount();i++){
                MediaFormat f=video.getTrackFormat(i);
                String mime=f.getString(MediaFormat.KEY_MIME);
                if(vf==null&&("video/avc".equals(mime)||"video/hevc".equals(mime))){
                    vf=f; video.selectTrack(i);
                }else if(!silent&&replacement==null&&af==null&&mime.startsWith("audio/")){
                    if(!"audio/mp4a-latm".equals(mime))throw new IllegalArgumentException();
                    af=f; audio.setDataSource(ctx,source,null); audio.selectTrack(i);
                }
            }
            if(vf==null)throw new IllegalArgumentException();
            if(trimStart>0)video.seekTo(trimStart,MediaExtractor.SEEK_TO_NEXT_SYNC);
            long first=video.getSampleTime();
            if(first<0||first>=trimEnd)throw new IllegalArgumentException();
            long endLimit=Math.min(trimEnd,vf.getLong(MediaFormat.KEY_DURATION,Long.MAX_VALUE));
            long offset=0;
            if(!silent&&replacement!=null){
                audio.setDataSource(ctx,replacement,null);
                for(int i=0;i<audio.getTrackCount();i++){
                    MediaFormat f=audio.getTrackFormat(i);
                    if("audio/mp4a-latm".equals(f.getString(MediaFormat.KEY_MIME))){
                        af=f; audio.selectTrack(i);break;
                    }
                }
                if(af==null||audio.getSampleTime()<0)throw new IllegalArgumentException();
                offset=first-audio.getSampleTime();
            }else if(af!=null&&first>0){
                audio.seekTo(first,MediaExtractor.SEEK_TO_NEXT_SYNC);
            }
            if(!silent){
                if(af==null)throw new AudioMissing();
                AudioGuard.skipPreroll(audio);
            }
            String prefix="Recap_"+System.currentTimeMillis();
            ContentResolver resolver=ctx.getContentResolver();
            ByteBuffer buffer=ByteBuffer.allocateDirect(8*1024*1024);
            while(video.getSampleTime()>=0&&video.getSampleTime()<endLimit&&!stop.getAsBoolean()){
                long start=video.getSampleTime();
                long base=af!=null&&audio.getSampleTime()>=0?Math.min(start,audio.getSampleTime()+offset):start;
                String part=String.format(Locale.US,"Part %03d",count+1);
                progress.accept(part+"  •  သိမ်းနေပါတယ်…");
                ContentValues values=new ContentValues();
                values.put(MediaStore.Video.Media.DISPLAY_NAME,prefix+"_"+part+".mp4");
                values.put(MediaStore.Video.Media.MIME_TYPE,"video/mp4");
                values.put(MediaStore.Video.Media.RELATIVE_PATH,"Movies/Recap Myanmar");
                values.put(MediaStore.Video.Media.IS_PENDING,1);
                Uri file=resolver.insert(MediaStore.Video.Media.EXTERNAL_CONTENT_URI,values);
                if(file==null)throw new java.io.IOException();
                boolean done=false;
                try{
                    try(ParcelFileDescriptor fd=resolver.openFileDescriptor(file,"rw")){
                        MediaMuxer mux=new MediaMuxer(fd.getFileDescriptor(),MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4);
                        try{
                            mux.setOrientationHint(vf.getInteger(MediaFormat.KEY_ROTATION,0));
                            int v=mux.addTrack(vf),a=af==null||audio.getSampleTime()<0||audio.getSampleTime()+offset>=endLimit?-1:mux.addTrack(af);
                            if(!silent&&a<0)throw new AudioMissing();
                            long audioStart=a<0?-1:audio.getSampleTime();
                            mux.start();
                            while(!stop.getAsBoolean()&&video.getSampleTime()>=0){
                                long t=video.getSampleTime();
                                if(t>=endLimit)break;
                                if(t-start>=chunkUs&&(video.getSampleFlags()&MediaExtractor.SAMPLE_FLAG_SYNC)!=0)break;
                                while(!stop.getAsBoolean()&&a>=0&&audio.getSampleTime()>=0&&audio.getSampleTime()+offset<t)
                                    copy(audio,mux,a,base-offset,buffer);
                                copy(video,mux,v,base,buffer);
                            }
                            long end=video.getSampleTime()<0?endLimit:Math.min(video.getSampleTime(),endLimit);
                            while(!stop.getAsBoolean()&&a>=0&&audio.getSampleTime()>=0&&audio.getSampleTime()+offset<end)
                                copy(audio,mux,a,base-offset,buffer);
                            if(stop.getAsBoolean())break;
                            if(a>=0&&audio.getSampleTime()==audioStart)throw new AudioMissing();
                            mux.stop();
                        }finally{mux.release();}
                    }
                    values.clear(); values.put(MediaStore.Video.Media.IS_PENDING,0);
                    if(resolver.update(file,values,null,null)!=1)throw new java.io.IOException();
                    done=true; count++;saved.accept(file);
                }finally{if(!done)resolver.delete(file,null,null);}
            }
        }finally{ video.release(); audio.release(); }
    }
    static void copy(MediaExtractor in,MediaMuxer out,int track,long base,ByteBuffer buf){
        if(in.getSampleSize()>buf.capacity()||(in.getSampleFlags()&MediaExtractor.SAMPLE_FLAG_ENCRYPTED)!=0)
            throw new IllegalArgumentException();
        buf.clear();
        int size=in.readSampleData(buf,0);
        MediaCodec.BufferInfo info=new MediaCodec.BufferInfo();
        int flags=(in.getSampleFlags()&MediaExtractor.SAMPLE_FLAG_SYNC)!=0?MediaCodec.BUFFER_FLAG_KEY_FRAME:0;
        info.set(0,size,Math.max(0,in.getSampleTime()-base),flags);
        out.writeSampleData(track,buf,info);
        in.advance();
    }
}
