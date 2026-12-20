package mm.recap.studio;

import android.app.*;
import android.content.*;
import android.content.pm.ServiceInfo;
import android.graphics.Bitmap;
import android.net.Uri;
import android.os.*;
import org.json.JSONObject;
import java.util.*;

public class PhoneService extends Service {
    static volatile boolean running,cancel;
    static volatile String status="Ready  •  Download / Recap Myanmar";
    static final String CHANNEL="recap-jobs";
    static class Work {
        final List<Uri> batch;
        final JSONObject options;
        final String key;
        final Bitmap logo;
        Work(Main m,JSONObject opts,String api,Bitmap image){
            batch=new ArrayList<>(m.batch);options=opts;key=api;logo=image;
        }
    }
    private static volatile Work pending;
    static synchronized void launch(Main m,JSONObject opts,String api,Bitmap image){
        if(running)return;
        cancel=false;running=true;status="Starting…";pending=new Work(m,opts,api,image);
        try{m.startForegroundService(new Intent(m,PhoneService.class));}
        catch(RuntimeException e){pending=null;running=false;throw e;}
    }
    public IBinder onBind(Intent i){return null;}
    NotificationManager notifications;
    long lastNotice;
    Notification notification(String text){
        PendingIntent open=PendingIntent.getActivity(this,1,new Intent(this,Main.class).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),PendingIntent.FLAG_IMMUTABLE);
        return new Notification.Builder(this,CHANNEL).setContentTitle("Recap Myanmar  •  Standalone")
            .setContentText(text).setSmallIcon(android.R.drawable.stat_sys_upload).setContentIntent(open).setOngoing(true).build();
    }
    void report(String text){
        status=text;
        if(SystemClock.elapsedRealtime()-lastNotice>1200){
            lastNotice=SystemClock.elapsedRealtime();notifications.notify(6,notification(text));
        }
    }
    public int onStartCommand(Intent intent,int flags,int id){
        Work task=pending;
        if(task==null)return START_NOT_STICKY;
        pending=null;
        notifications=getSystemService(NotificationManager.class);
        notifications.createNotificationChannel(new NotificationChannel(CHANNEL,"Video processing",NotificationManager.IMPORTANCE_LOW));
        startForeground(6,notification(status),Build.VERSION.SDK_INT>=35?ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROCESSING:ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
        new Thread(()->{
            PowerManager.WakeLock wake=getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,"recap:phone");
            int complete=0,index=0;String error="";
            try{
                wake.acquire(6*3600000L);
                for(Uri uri:task.batch){
                    if(cancel)break;
                    String prefix=(++index)+"/"+task.batch.size()+"   ";
                    try{
                        new PhoneJob(this,task,uri,prefix).process();
                        complete++;
                    }catch(Exception|LinkageError e){
                        String msg=e.getMessage();
                        error=prefix+(msg==null?e.getClass().getSimpleName():msg.substring(0,Math.min(150,msg.length())));
                        if(e instanceof LinkageError||error.contains("HTTP 4"))break;
                    }
                }
            }finally{
                if(wake.isHeld())wake.release();
                final String end=(cancel?"Stopped":error.isEmpty()?"Done":"Error  "+error)+"  •  "+complete+"/"+task.batch.size()+"  •  Download/Recap Myanmar";
                new Handler(Looper.getMainLooper()).post(()->{
                    status=end;running=false;stopForeground(STOP_FOREGROUND_REMOVE);stopSelf(id);
                });
            }
        },"RecapWorker").start();
        return START_NOT_STICKY;
    }
    public void onTimeout(int startId,int type){cancel=true;stopSelf(startId);}
    public void onDestroy(){cancel=true;super.onDestroy();}
}
