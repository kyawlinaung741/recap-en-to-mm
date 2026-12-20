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
    boolean busy;
    volatile boolean cancel;
    Uri source;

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
        label("Video Splitter",31,WHITE,8).setTypeface(Typeface.DEFAULT_BOLD);
        label("ဖုန်းထဲမှာပဲ ဗီဒီယို အပိုင်းခွဲပါ",15,MUTED,3);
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
            .addCategory(Intent.CATEGORY_OPENABLE).setType("video/mp4"),1));
        label("တစ်ပိုင်းစာ ကြာချိန်",16,WHITE,24);
        presets=new LinearLayout(this); row(presets,dp(50),10);
        for(int n:new int[]{30,60,180,300}){
            Button b=button(n<60?"30 s":n/60+" min",false); b.setTag(n);
            b.setOnClickListener(v->choose(n));
            LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(0,-1,1);
            if(n!=30)p.leftMargin=dp(6);
            presets.addView(b,p);
        }
        choose(seconds);
        label("နောက်ထပ် keyframe မှာ ဖြတ်တဲ့အတွက် အချိန်အနည်းငယ် ကွာနိုင်ပါတယ်။",13,MUTED,12);
        save=button("အပိုင်းခွဲပြီး သိမ်းမယ်",true); row(save,dp(56),20);
        status=label("Movies / Recap Myanmar",14,MINT,14);
        save.setOnClickListener(v->{
            if(busy){cancel=true; save.setEnabled(false);return;}
            if(source==null){pick.performClick();return;}
            player.pause(); cancel=false; toggle(true);
            status.setText("ပြင်ဆင်နေပါတယ်…");
            new Thread(this::split).start();
        });
    }
    protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);
        if(result!=RESULT_OK||data==null||data.getData()==null)return;
        source=data.getData(); player.setVisibility(View.VISIBLE); player.setVideoURI(source);
        pick.setText("ဗီဒီယို ပြောင်းရွေးမယ်"); status.setText("Movies / Recap Myanmar");
    }
    void toggle(boolean on){
        busy=on; pick.setEnabled(!on); save.setEnabled(true);
        for(int i=0;i<presets.getChildCount();i++) presets.getChildAt(i).setEnabled(!on);
        save.setText(on?"ရပ်မယ်":"အပိုင်းခွဲပြီး သိမ်းမယ်");
        if(on)getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    }
    protected void onDestroy(){cancel=true; player.stopPlayback(); super.onDestroy();}

    void split(){
        MediaExtractor video=new MediaExtractor(), audio=new MediaExtractor();
        int count=0;
        String message="";
        try{
            video.setDataSource(this,source,null);
            MediaFormat vf=null,af=null;
            for(int i=0;i<video.getTrackCount();i++){
                MediaFormat f=video.getTrackFormat(i);
                String mime=f.getString(MediaFormat.KEY_MIME);
                if(vf==null&&("video/avc".equals(mime)||"video/hevc".equals(mime))){
                    vf=f; video.selectTrack(i);
                }else if(af==null&&mime.startsWith("audio/")){
                    if(!"audio/mp4a-latm".equals(mime))throw new IllegalArgumentException();
                    af=f; audio.setDataSource(this,source,null); audio.selectTrack(i);
                }
            }
            if(vf==null||video.getSampleTime()<0)throw new IllegalArgumentException();
            String prefix="Recap_"+System.currentTimeMillis();
            ContentResolver resolver=getContentResolver();
            ByteBuffer buffer=ByteBuffer.allocateDirect(8*1024*1024);
            while(video.getSampleTime()>=0&&!cancel){
                long start=video.getSampleTime();
                long base=af!=null&&audio.getSampleTime()>=0?Math.min(start,audio.getSampleTime()):start;
                String part=String.format(Locale.US,"Part %03d",count+1);
                runOnUiThread(()->status.setText(part+"  •  သိမ်းနေပါတယ်…"));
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
                            int v=mux.addTrack(vf),a=af==null?-1:mux.addTrack(af);
                            mux.start();
                            while(!cancel&&video.getSampleTime()>=0){
                                long t=video.getSampleTime();
                                if(t-start>=seconds*1000000L&&(video.getSampleFlags()&MediaExtractor.SAMPLE_FLAG_SYNC)!=0)break;
                                while(!cancel&&a>=0&&audio.getSampleTime()>=0&&audio.getSampleTime()<t)
                                    copy(audio,mux,a,base,buffer);
                                copy(video,mux,v,base,buffer);
                            }
                            long end=video.getSampleTime();
                            while(!cancel&&a>=0&&audio.getSampleTime()>=0&&(end<0||audio.getSampleTime()<end))
                                copy(audio,mux,a,base,buffer);
                            if(cancel)break;
                            mux.stop();
                        }finally{mux.release();}
                    }
                    values.clear(); values.put(MediaStore.Video.Media.IS_PENDING,0);
                    if(resolver.update(file,values,null,null)!=1)throw new java.io.IOException();
                    done=true; count++;
                }finally{if(!done)resolver.delete(file,null,null);}
            }
            message=cancel?"ရပ်လိုက်ပါပြီ":"ပြီးပါပြီ";
        }catch(Exception e){
            android.util.Log.e("Recap","Export failed",e);
            message="မသိမ်းနိုင်ပါ။ MP4 (H.264/H.265 + AAC) နဲ့ နေရာလွတ် စစ်ပါ။";
        }finally{
            video.release(); audio.release();
            String result=message+"\n"+count+" ပိုင်း သိမ်းပြီး  •  Movies / Recap Myanmar";
            runOnUiThread(()->{toggle(false);status.setText(result);});
        }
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
