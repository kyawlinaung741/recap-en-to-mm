package mm.recap.studio;

import android.app.Dialog;
import android.graphics.*;
import android.media.MediaMetadataRetriever;
import android.net.Uri;
import android.view.*;
import android.widget.*;
import java.util.*;
import org.json.*;

/** Positions use the same normalized output coordinates as the desktop renderer. */
final class LayoutEditor {
    final Studio s;
    final Main m;
    final Dialog dialog;
    final LinearLayout root, tools;
    final Stage stage;
    final List<String> layers=new ArrayList<>();
    final List<RectF> masks=new ArrayList<>();
    final Map<String,PointF> positions=new HashMap<>();
    final Map<String,Integer> values=new HashMap<>();
    final Spinner picker;
    final TextView note;
    JSONObject opts;
    Bitmap frame,low;
    String selected;
    boolean split;

    int current=0, generation;
    final java.util.concurrent.ExecutorService decoder=java.util.concurrent.Executors.newSingleThreadExecutor();

    final Handset phone;
    final JSONObject target;
    LayoutEditor(Studio studio){this(studio,null);}
    LayoutEditor(Studio studio,Handset mode){
        phone=mode;target=mode==null?studio.layout:mode.layout;
        s=studio;m=s.m;
        dialog=new Dialog(m,android.R.style.Theme_Material_NoActionBar);
        root=s.box();tools=s.box();stage=new Stage();
        picker=new Spinner(m);
        root.setPadding(m.dp(12),m.dp(32),m.dp(12),m.dp(30));
        root.setBackgroundColor(0xff0b1220);
        note=s.label(root,"",14);
    }
    void open(){
        try{
            opts=phone==null?s.options():phone.options();
            split="split".equals(opts.optString("mode"));
            if(split){
                layer("split",.5f,.86f,42,100);
                layer("part",.5f,.1f,48,100);
            }else{
                layer("title",.5f,.12f,54,100);
                layer("extra",.5f,.84f,42,65);
                layer("logo",.8f,.06f,16,65);
                layer("sub",.5f,opts.optInt("position",92)/100f,48,62);
                values.put("strength",opts.optInt("strength",6));
                values.put("subWidth",opts.optInt("subWidth",86));
                JSONArray a=opts.optJSONArray("boxes");
                if(a!=null){
                    for(int i=0;i<a.length();i++){
                        JSONArray r=a.getJSONArray(i);
                        float x=(float)r.getDouble(0),y=(float)r.getDouble(1);
                        add(new RectF(x,y,x+(float)r.getDouble(2),y+(float)r.getDouble(3)));
                    }
                }else if(!"off".equals(opts.optString("blur"))){
                    float y="top".equals(opts.optString("blur"))?0:.76f;
                    add(new RectF(0,y,1,y+.24f));
                }
            }
        }catch(Exception e){decoder.shutdown();s.failure(e);return;}
        selected=layers.get(0);
        root.addView(stage,new LinearLayout.LayoutParams(-1,0,1.45f));
        LinearLayout bar=new LinearLayout(m);
        SeekBar time=new SeekBar(m);time.setMax(1000);
        if(m.batch.size()>1)small(bar,"Next MP4",v->{
            s.previewIndex=(s.previewIndex+1)%m.batch.size();current=0;time.setProgress(0);load();
        });
        if(!split)small(bar,"+ Blur",v->{
            if(masks.size()>=16)return;
            add(new RectF(.2f,.38f,.8f,.62f));select(layers.size()-1);
        });
        small(bar,"Reset",v->{
            for(String key:new ArrayList<>(values.keySet()))target.remove(key);
            for(String key:positions.keySet())target.remove(key+"Pos");
            if(!split)target.remove("boxes");
            dialog.dismiss();new LayoutEditor(s,phone).open();
        });
        small(bar,"Apply ✓",v->save());
        root.addView(bar);
        ScrollView sc=new ScrollView(m);
        LinearLayout body=s.box();sc.addView(body);
        root.addView(sc,new LinearLayout.LayoutParams(-1,0,1f));
        body.addView(time);
        time.setOnSeekBarChangeListener(new Change(){
            public void onStopTrackingTouch(SeekBar b){current=b.getProgress();load();}
        });
        body.addView(picker,-1,m.dp(48));
        body.addView(tools);
        picker.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){
            public void onItemSelected(AdapterView<?> p,View v,int i,long id){
                if(i<layers.size()){selected=layers.get(i);controls();}
            }
            public void onNothingSelected(AdapterView<?> p){}
        });
        select(0);
        dialog.setContentView(root);
        dialog.setOnDismissListener(d->{generation++;decoder.shutdownNow();});
        dialog.show();load();
    }
    void small(LinearLayout b,String name,View.OnClickListener listener){
        Button v=m.button(name,name.startsWith("Apply"));v.setTextSize(13);
        v.setPadding(0,0,0,0);v.setOnClickListener(listener);
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(0,m.dp(48),1);p.rightMargin=m.dp(3);b.addView(v,p);
    }
    void layer(String key,float x,float y,int size,int alpha)throws JSONException{
        JSONArray pair=opts.optJSONArray(key+"Pos");
        if(pair!=null){x=(float)pair.getDouble(0);y=(float)pair.getDouble(1);}
        positions.put(key,new PointF(x,y));layers.add(key);
        if(!key.equals("sub"))values.put(key+"Size",opts.optInt(key+"Size",size));
        if(!key.equals("title"))values.put(key+"Alpha",opts.optInt(key+"Alpha",alpha));
    }
    void add(RectF box){masks.add(box);layers.add("Blur "+masks.size());}
    void select(int i){
        picker.setAdapter(new ArrayAdapter<String>(m,android.R.layout.simple_spinner_dropdown_item,new ArrayList<>(layers)));
        picker.setSelection(i); selected=layers.get(i);controls();
    }
    void controls(){
        tools.removeAllViews();stage.invalidate();
        if(selected.startsWith("Blur")){
            s.label(tools,"Drag box • Resize from bottom right",14);
            slider("strength",4,40);
            s.button(tools,"Remove blur",false,v->{
                masks.remove(maskIndex());layers.remove(layers.size()-1);select(0);
            });
        }else{
            s.label(tools,"Drag on preview • Enable layer in PC Studio",14);
            if(selected.equals("sub"))slider("subWidth",20,100);
            else if(selected.equals("logo"))slider("logoSize",4,40);
            else slider(selected+"Size",12,144);
            if(!selected.equals("title"))slider(selected+"Alpha",10,100);
        }
    }
    int maskIndex(){return Integer.parseInt(selected.substring(5))-1;}
    static class Change implements SeekBar.OnSeekBarChangeListener{
        public void onStartTrackingTouch(SeekBar b){}
        public void onStopTrackingTouch(SeekBar b){}
        public void onProgressChanged(SeekBar b,int i,boolean user){}
    }
    void slider(String key,int min,int max){
        TextView t=s.label(tools,key+"  "+values.get(key),14);
        SeekBar b=new SeekBar(m);b.setMin(min);b.setMax(max);b.setProgress(values.get(key));
        b.setOnSeekBarChangeListener(new Change(){
            public void onProgressChanged(SeekBar v,int i,boolean user){
                if(user){values.put(key,i);t.setText(key+"  "+i);stage.invalidate();}
            }
        });
        tools.addView(b,-1,m.dp(42));
    }
    void save(){
        try{
            for(String k:positions.keySet()){
                PointF p=positions.get(k);
                target.put(k+"Pos",new JSONArray().put(p.x).put(p.y));
            }
            for(String k:values.keySet())target.put(k,values.get(k).intValue());
            if(!split){
                JSONArray boxes=new JSONArray();
                for(RectF b:masks)boxes.put(new JSONArray().put(b.left).put(b.top).put(b.width()).put(b.height()));
                target.put("boxes",boxes);
            }
            dialog.dismiss();
        }catch(Exception e){s.failure(e);}
    }
    void load(){
        int token=++generation;
        Uri uri=m.batch.get(s.previewIndex);int fraction=current;
        frame=null;low=null;stage.invalidate();note.setText("Loading…");
        decoder.execute(()->{
            try(MediaMetadataRetriever r=new MediaMetadataRetriever()){
                r.setDataSource(m,uri);
                long ms=Long.parseLong(r.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION));
                Bitmap image=r.getScaledFrameAtTime(Math.min(ms*fraction,Math.max(0,ms-1)*1000),MediaMetadataRetriever.OPTION_CLOSEST_SYNC,1024,1024);
                if(image==null)throw new IllegalStateException();
                Bitmap tiny=Bitmap.createScaledBitmap(image,Math.max(1,image.getWidth()/24),Math.max(1,image.getHeight()/24),true);
                m.runOnUiThread(()->{
                    if(token!=generation)return;
                    frame=image;low=tiny;
                    note.setText((s.previewIndex+1)+"/"+m.batch.size()+"   •   "+(ms*fraction/1000000)+"s   •   Layout preview");
                    stage.invalidate();
                });
            }catch(Exception e){m.runOnUiThread(()->{if(token==generation)note.setText("Preview unavailable • layout only");});}

        });
    }
    static float clamp(float f,float min,float max){return Math.max(min,Math.min(f,max));}
    class Stage extends View{
        final RectF canvas=new RectF();
        final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG|Paint.FILTER_BITMAP_FLAG);
        float lastX,lastY;
        boolean resize;
        Stage(){super(m);setBackgroundColor(0xff050a12);}
        RectF bounds(RectF b){
            return new RectF(b.left*canvas.width(),b.top*canvas.height(),b.right*canvas.width(),b.bottom*canvas.height());
        }
        void drawFrame(Canvas c,Bitmap image,float scale){
            float w=image.getWidth()*scale,h=image.getHeight()*scale;
            float x=(canvas.width()-w)/2,y=(canvas.height()-h)/2;
            c.drawBitmap(image,null,new RectF(x,y,x+w,y+h),paint);
        }
        protected void onDraw(Canvas c){
            super.onDraw(c);
            String ratio=opts.optString("ratio");
            float ar=frame==null?16/9f:frame.getWidth()/(float)frame.getHeight();
            if(ratio.equals("9:16"))ar=9/16f;
            if(ratio.equals("16:9"))ar=16/9f;
            if(ratio.equals("1:1"))ar=1;
            float w=Math.min(getWidth(),getHeight()*ar),h=w/ar;
            if(w<=0||h<=0)return;
            canvas.set(0,0,w,h);canvas.offset((getWidth()-w)/2,(getHeight()-h)/2);
            c.save();c.translate(canvas.left,canvas.top);c.clipRect(0,0,w,h);
            c.drawColor(Color.BLACK);paint.setStyle(Paint.Style.FILL);paint.setAlpha(255);
            if(frame!=null){
                c.save();
                if(!split&&opts.optBoolean("mirror"))c.scale(-1,1,w/2,h/2);
                if("blur".equals(opts.optString("fill")))drawFrame(c,low,Math.max(w/low.getWidth(),h/low.getHeight()));
                float sx=w/frame.getWidth(),sy=h/frame.getHeight();
                drawFrame(c,frame,("crop".equals(opts.optString("fill"))?Math.max(sx,sy):Math.min(sx,sy))*
                    (split?1:opts.optInt("zoom",100)/100f));
                c.restore();
            }
            for(int i=0;i<masks.size();i++){
                RectF r=bounds(masks.get(i)); boolean active=selected.equals("Blur "+(i+1));
                paint.setColor(0x991a263b);paint.setStyle(Paint.Style.FILL);c.drawRect(r,paint);
                paint.setColor(active?Main.MINT:Main.WHITE);paint.setStyle(Paint.Style.STROKE);
                paint.setStrokeWidth(m.dp(2));c.drawRect(r,paint);paint.setStyle(Paint.Style.FILL);
                if(active)c.drawCircle(r.right,r.bottom,m.dp(8),paint);
            }
            for(String key:layers){
                if(!positions.containsKey(key))continue;
                boolean active=key.equals(selected);
                PointF p=positions.get(key);float x=p.x*w,y=p.y*h;
                String text=opts.optString("title");
                if(key.equals("extra"))text=opts.optString("text");
                if(key.equals("part"))text=opts.optBoolean("label")?opts.optString("partTemplate",""):"";
                if(key.equals("part")&&opts.optBoolean("label")&&text.isEmpty())text="Part 1";
                if(key.equals("sub"))text=opts.optBoolean("subs")?"မြန်မာစာတန်း":"";
                if(key.equals("logo"))text=opts.optBoolean("logo")?"LOGO":"";
                if(text.isEmpty()&&!active)continue;
                if(text.isEmpty())text="["+key+"]";
                float px=Math.max(12,Math.min(w,h)*(key.equals("sub")?opts.optInt("size",48):values.getOrDefault(key+"Size",40))/1080f);
                paint.setTextSize(px);paint.setFakeBoldText(key.equals("sub")&&opts.optBoolean("bold"));
                float tw=Math.min(.97f*w,paint.measureText(text)+12);
                RectF b=new RectF(x-tw/2,y-px*.85f,x+tw/2,y+px*.85f);
                if(key.equals("sub")){
                    float width=w*values.get("subWidth")/100;
                    float left=clamp(x-width/2,0,w-width);
                    b.set(left,Math.max(0,y-px*2),left+width,Math.max(px*2,y));
                }
                if(key.equals("logo")){
                    float lw=w*values.get("logoSize")/100;
                    b.set(x,y,x+lw,y+(s.logoImage==null?lw*.55f:lw*s.logoImage.getHeight()/s.logoImage.getWidth()));
                }
                int alpha=values.getOrDefault(key+"Alpha",100)*255/100;
                if(key.equals("logo")&&s.logoImage!=null){
                    paint.setAlpha(alpha);c.drawBitmap(s.logoImage,null,b,paint);
                }else{
                    paint.setColor(0xff111827);paint.setAlpha(key.equals("sub")?alpha:140);
                    c.drawRect(b,paint);paint.setColor(key.equals("sub")?Color.parseColor(opts.optString("color","#FFFFFF")):Color.WHITE);
                    if(!key.equals("sub"))paint.setAlpha(alpha);
                    paint.setTextAlign(Paint.Align.CENTER);
                    c.save();c.clipRect(b);c.drawText(text,b.centerX(),b.centerY()+px*.3f,paint);c.restore();
                }
                if(active){
                    paint.setColor(Main.MINT);paint.setStrokeWidth(m.dp(2));paint.setStyle(Paint.Style.STROKE);
                    c.drawRect(b,paint);paint.setStyle(Paint.Style.FILL);
                    c.drawCircle(x,y,m.dp(4),paint);
                }
            }
            c.restore();
        }
        public boolean onTouchEvent(MotionEvent e){
            if(canvas.isEmpty())return false;
            float x=(e.getX()-canvas.left)/canvas.width(),y=(e.getY()-canvas.top)/canvas.height();
            PointF p=positions.get(selected);
            RectF r=p==null?masks.get(maskIndex()):null;
            if(e.getActionMasked()==MotionEvent.ACTION_DOWN){
                if(!canvas.contains(e.getX(),e.getY()))return false;
                lastX=x;lastY=y;
                resize=r!=null&&Math.abs(x-r.right)*canvas.width()<m.dp(20)&&Math.abs(y-r.bottom)*canvas.height()<m.dp(20);
                if(p!=null){p.set(x,y);invalidate();}
                return true;
            }
            if(e.getActionMasked()==MotionEvent.ACTION_MOVE){
                if(p!=null){
                    p.set(clamp(x,0,1),clamp(y,0,1));
                    if(selected.equals("logo")){
                        float width=values.get("logoSize")/100f;
                        p.x=Math.min(p.x,1-width);p.y=Math.min(p.y,.95f);
                    }
                }else if(resize){
                    r.right=clamp(x,r.left+.025f,1);r.bottom=clamp(y,r.top+.025f,1);
                }else r.offsetTo(clamp(r.left+x-lastX,0,1-r.width()),clamp(r.top+y-lastY,0,1-r.height()));
                lastX=x;lastY=y;invalidate();
            }
            return true;
        }
    }
}
