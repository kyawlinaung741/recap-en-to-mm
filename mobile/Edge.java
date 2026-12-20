package mm.recap.studio;

import android.media.*;
import android.system.Os;
import java.io.*;
import java.nio.ByteBuffer;
import java.util.zip.*;

final class Edge {
    static native int speak(String home,byte[] text,String voice,String file);
    private static File home;

    // Python imports extension modules from links to the signed, installed ABI libraries.
    static synchronized File prepare(PhoneJob job)throws Exception{
        if(home!=null)return home;
        System.loadLibrary("edge");
        File libs=new File(job.service.getApplicationInfo().nativeLibraryDir);
        File root=new File(job.service.getFilesDir(),"edge-runtime");
        File marker=new File(root,"ready-"+Speech.hash(libs.getPath()));
        if(!marker.isFile()){
            // Never traverse symlinks when replacing an installation.
            if(root.exists())removeTree(root);
            if(!root.mkdirs())throw new IOException("Python storage");
            try(ZipInputStream zip=new ZipInputStream(job.service.getAssets().open("edge.zip"))){
                byte[] buf=new byte[32768];
                ZipEntry entry;
                while((entry=zip.getNextEntry())!=null){
                    File f=new File(root,entry.getName());
                    if(!f.getCanonicalPath().startsWith(root.getCanonicalPath()+"/"))throw new IOException("Runtime path");
                    if(entry.isDirectory())continue;
                    f.getParentFile().mkdirs();
                    try(FileOutputStream out=new FileOutputStream(f)){
                        int n;while((n=zip.read(buf))!=-1)out.write(buf,0,n);
                    }
                }
            }
            for(File f:libs.listFiles()){
                String name=f.getName();
                if(name.startsWith("libext_")&&name.endsWith(".so"))
                    Os.symlink(f.getPath(),new File(root,name.substring(7)).getPath());
            }
            if(!new File(root,"_ssl.so").isFile())throw new IOException("Edge runtime missing SSL");
            marker.createNewFile();
        }
        home=root;return root;
    }
    static void removeTree(File f)throws IOException{
        if(!java.nio.file.Files.isSymbolicLink(f.toPath())&&f.isDirectory()){
            File[] items=f.listFiles();if(items!=null)for(File item:items)removeTree(item);
        }
        if(!f.delete())throw new IOException("Runtime storage");
    }
    static byte[] voice(PhoneJob job,String text,String voice)throws Exception{
        File file=new File(job.folder,"edge.mp3");
        try{
            int result=speak(prepare(job).getPath(),text.getBytes("UTF-8"),voice,file.getPath());
            job.check();
            if(result!=0)throw new IOException("Edge TTS "+result+" • Check network or choose Gemini TTS");
            return decode(job,file);
        }finally{file.delete();}
    }
    static byte[] decode(PhoneJob job,File file)throws Exception{
        MediaExtractor in=new MediaExtractor();
        MediaCodec codec=null;
        try{
            in.setDataSource(file.getPath());
            MediaFormat fmt=PhoneJob.track(in,"audio/");
            codec=MediaCodec.createDecoderByType(fmt.getString(MediaFormat.KEY_MIME));
            codec.configure(fmt,null,null,0);codec.start();
            MediaCodec.BufferInfo info=new MediaCodec.BufferInfo();
            ByteArrayOutputStream out=new ByteArrayOutputStream();
            boolean sent=false;
            long deadline=android.os.SystemClock.elapsedRealtime()+60000;
            while(true){
                job.check();
                if(android.os.SystemClock.elapsedRealtime()>deadline)throw new IOException("Edge audio timeout");
                if(!sent)sent=PhoneJob.feed(in,codec);
                int index=codec.dequeueOutputBuffer(info,10000);
                if(index==MediaCodec.INFO_OUTPUT_FORMAT_CHANGED){
                    MediaFormat f=codec.getOutputFormat();
                    if(f.getInteger(MediaFormat.KEY_CHANNEL_COUNT)!=1||f.getInteger(MediaFormat.KEY_SAMPLE_RATE)!=24000||
                        f.getInteger(MediaFormat.KEY_PCM_ENCODING,2)!=2)throw new IOException("Expected 24 kHz mono PCM");
                }
                if(index<0)continue;
                if(info.size>0){
                    ByteBuffer b=codec.getOutputBuffer(index);
                    b.position(info.offset);b.limit(info.offset+info.size);
                    byte[] data=new byte[info.size];b.get(data);out.write(data);
                }
                codec.releaseOutputBuffer(index,false);
                if(out.size()>12000000)throw new IOException("Edge clip too long");
                if((info.flags&MediaCodec.BUFFER_FLAG_END_OF_STREAM)!=0)break;
            }
            byte[] pcm=out.toByteArray();
            if(!AudioGuard.hasSignal(pcm))throw new IOException("Edge returned silence");
            return pcm;
        }finally{in.release();if(codec!=null)codec.release();}
    }
}
