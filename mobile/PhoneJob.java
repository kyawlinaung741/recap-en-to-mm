package mm.recap.studio;

import android.content.*;
import android.graphics.Bitmap;
import android.media.*;
import android.net.Uri;
import android.os.*;
import android.provider.MediaStore;
import java.io.*;
import java.nio.ByteBuffer;
import org.json.JSONObject;

final class PhoneJob {
    final PhoneService service;
    final Uri uri;
    final JSONObject opt;
    final String key,prefix;
    final Bitmap logo;
    File folder;
    long duration;
    final PowerManager power;
    long checked=0;
    PhoneJob(PhoneService s,PhoneService.Work task,Uri source,String p){
        service=s;uri=source;opt=task.options;key=task.key;prefix=p;logo=task.logo;
        power=s.getSystemService(PowerManager.class);
    }
    void report(String text){service.report(prefix+text);}
    boolean offline(){
        android.net.ConnectivityManager cm=service.getSystemService(android.net.ConnectivityManager.class);
        android.net.NetworkCapabilities caps=cm.getNetworkCapabilities(cm.getActiveNetwork());
        return caps==null||!caps.hasCapability(android.net.NetworkCapabilities.NET_CAPABILITY_INTERNET);
    }
    void awaitNetwork()throws Exception{
        if(!offline())return;
        report("အင်တာနက်စောင့်နေပါတယ် • Auto resume");
        long until=SystemClock.elapsedRealtime()+600000;
        while(offline()){
            check();
            if(SystemClock.elapsedRealtime()>until)throw new IOException("Offline • Start / Resume");
            Thread.sleep(2000);
        }
    }
    void check()throws InterruptedException{
        if(PhoneService.cancel)throw new InterruptedException("Stopped");
        long now=SystemClock.elapsedRealtime();
        if(now-checked>=1000){
            checked=now;
            int heat=power.getCurrentThermalStatus();
            if(heat>=PowerManager.THERMAL_STATUS_SEVERE){
                report("Cooling…");
                while(power.getCurrentThermalStatus()>=PowerManager.THERMAL_STATUS_SEVERE){
                    if(PhoneService.cancel)throw new InterruptedException("Stopped");
                    Thread.sleep(2000);
                }
            }else if(heat>=PowerManager.THERMAL_STATUS_MODERATE)Thread.sleep(240);
        }
    }
    static MediaFormat track(MediaExtractor e,String kind)throws IOException{
        for(int i=0;i<e.getTrackCount();i++){
            MediaFormat fmt=e.getTrackFormat(i);
            if(fmt.getString(MediaFormat.KEY_MIME).startsWith(kind)){e.selectTrack(i);return fmt;}
        }
        throw new IOException("No "+kind+" track");
    }
    static boolean feed(MediaExtractor e,MediaCodec c){
        int index=c.dequeueInputBuffer(1000);
        if(index<0)return false;
        ByteBuffer b=c.getInputBuffer(index);b.clear();
        int n=e.readSampleData(b,0);
        if(n<0){c.queueInputBuffer(index,0,0,0,MediaCodec.BUFFER_FLAG_END_OF_STREAM);return true;}
        c.queueInputBuffer(index,0,n,Math.max(0,e.getSampleTime()),0);e.advance();return false;
    }
    static void clear(File file){
        File[] all=file.listFiles();
        if(all!=null)for(File f:all)clear(f);
        file.delete();
    }
    Uri publish(String name,String type,Output action)throws Exception{
        ContentResolver r=service.getContentResolver();
        ContentValues v=new ContentValues();
        v.put(MediaStore.Downloads.DISPLAY_NAME,name);v.put(MediaStore.Downloads.MIME_TYPE,type);
        v.put(MediaStore.Downloads.RELATIVE_PATH,"Download/Recap Myanmar");v.put(MediaStore.Downloads.IS_PENDING,1);
        Uri out=r.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI,v);
        if(out==null)throw new IOException("No storage");
        boolean success=false;
        try{
            try(ParcelFileDescriptor fd=r.openFileDescriptor(out,"rw")){action.write(fd.getFileDescriptor());}
            check();
            v.clear();v.put(MediaStore.Downloads.IS_PENDING,0);
            if(r.update(out,v,null,null)!=1)throw new IOException("Cannot save");
            success=true;return out;
        }finally{if(!success)r.delete(out,null,null);}
    }
    interface Output {void write(FileDescriptor dest)throws Exception;}
    void process()throws Exception{
        check();
        String task=opt.getString("task");
        boolean dub=task.startsWith("Myanmar Dub"),original=task.startsWith("Render");
        report("Reading MP4…");
        String signature=uri.toString();
        try(MediaMetadataRetriever meta=new MediaMetadataRetriever()){
            meta.setDataSource(service,uri);
            duration=Long.parseLong(meta.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION));
            signature+=":"+duration+":"+meta.extractMetadata(MediaMetadataRetriever.METADATA_KEY_BITRATE);
        }
        try(android.database.Cursor info=service.getContentResolver().query(uri,new String[]{"_size","last_modified"},null,null,null)){
            if(info!=null&&info.moveToFirst())signature+=":"+info.getLong(0)+":"+info.getLong(1);
        }catch(RuntimeException ignored){}
        if(duration<=0)throw new IOException("Video duration missing");
        String project=Speech.hash(signature+"|"+opt.getString("language")+"|"+opt.getString("model")+"|"+opt.getString("textModel")+"|"+task);
        folder=new File(service.getFilesDir(),"projects/"+project);
        if(!folder.isDirectory()&&!folder.mkdirs())throw new IOException("Storage");
        String name="Recap_"+project.substring(0,5)+"_"+System.currentTimeMillis();
        if(folder.getUsableSpace()<128L*1024*1024)throw new IOException("Free up storage");
        Speech speech=new Speech(this);
        File voice=new File(folder,"voice.m4a");
        try{
            if(!original){
                speech.transcribe();
                if(task.startsWith("Myanmar"))speech.translate();
                if(dub)speech.narrate();
                else for(Speech.Cue c:speech.cues){c.out=c.start;c.until=c.end;}
                byte[] text=speech.subtitles();
                publish(name+".srt","application/x-subrip",fd->{
                    try(FileOutputStream out=new FileOutputStream(fd)){out.write(text);}
                });
            }
            if(original||dub){
                if(dub){report("Mixing voice…");new Narration(this,speech.cues).encode(voice);}
                Uri output=publish(name+".mp4","video/mp4",fd->new Movie(this,speech.cues).render(fd,dub?voice:null));
                String split=opt.getString("autoSplit");
                if(dub&&!split.equals("Off")){
                    report("Splitting • Movies/Recap Myanmar");
                    Main.splitMedia(service,output,null,false,0,Long.MAX_VALUE,Long.parseLong(split)*1000000L,
                        ()->PhoneService.cancel,this::report,file->{});
                    check();
                }
            }
            clear(folder);
        }finally{voice.delete();}
    }
}
