package mm.recap.studio;

import android.media.*;
import android.view.Surface;
import java.io.*;
import java.nio.ByteBuffer;
import java.util.List;

final class Movie {
    final PhoneJob job;
    final List<Speech.Cue> cues;
    MediaMuxer mux;
    MediaCodec encoder;
    MediaExtractor audio;
    int videoTrack=-1,audioTrack=-1;
    boolean wroteAudio;
    int width,height;
    final MediaCodec.BufferInfo info=new MediaCodec.BufferInfo();
    final ByteBuffer block=ByteBuffer.allocateDirect(1024*1024);
    Movie(PhoneJob j,List<Speech.Cue> list){job=j;cues=list;}
    void audioTo(long until){
        while(audioTrack>=0&&audio.getSampleTime()>=0&&audio.getSampleTime()<=until){
            block.clear();
            int bytes=audio.readSampleData(block,0);
            if(bytes<=0)break;
            MediaCodec.BufferInfo a=new MediaCodec.BufferInfo();
            a.set(0,bytes,audio.getSampleTime(),MediaCodec.BUFFER_FLAG_KEY_FRAME);
            mux.writeSampleData(audioTrack,block,a);wroteAudio=true;audio.advance();
        }
    }
    void drain(boolean finish)throws Exception{
        long start=android.os.SystemClock.elapsedRealtime();
        while(true){
            job.check();
            int i=encoder.dequeueOutputBuffer(info,finish?12000:0);
            if(i==MediaCodec.INFO_TRY_AGAIN_LATER){
                if(!finish)return;
                if(android.os.SystemClock.elapsedRealtime()-start>30000)throw new IOException("H.264 drain timed out");
                continue;
            }
            if(i==MediaCodec.INFO_OUTPUT_FORMAT_CHANGED){
                videoTrack=mux.addTrack(encoder.getOutputFormat());mux.start();continue;
            }
            if(i<0)continue;
            if(info.size>0&&(info.flags&MediaCodec.BUFFER_FLAG_CODEC_CONFIG)==0){
                audioTo(info.presentationTimeUs);
                mux.writeSampleData(videoTrack,encoder.getOutputBuffer(i),info);
            }
            encoder.releaseOutputBuffer(i,false);
            if((info.flags&MediaCodec.BUFFER_FLAG_END_OF_STREAM)!=0)return;
        }
    }
    static int even(double n){return Math.max(32,(int)Math.round(n/2)*2);}
    void render(FileDescriptor output,File voice)throws Exception{
        MediaExtractor video=new MediaExtractor();audio=new MediaExtractor();
        MediaCodec decoder=null;
        Surface input=null;
        FrameGL gl=null;
        try{
            video.setDataSource(job.service,job.uri,null);
            MediaFormat src=PhoneJob.track(video,"video/");
            int w=src.getInteger(MediaFormat.KEY_WIDTH),h=src.getInteger(MediaFormat.KEY_HEIGHT);
            int rotation=src.getInteger(MediaFormat.KEY_ROTATION,0);
            if(rotation%180!=0){int t=w;w=h;h=t;}
            String ratio=job.opt.getString("ratio");
            double aspect=ratio.equals("9:16")?9.0/16:ratio.equals("16:9")?16.0/9:ratio.equals("1:1")?1:w/(double)h;
            int q=job.opt.getInt("quality");
            int max=q==1080?1920:q==720?1280:854;
            width=even(Math.min(max,q*Math.max(1,aspect)));height=even(width/aspect);
            if(height>max){height=even(max);width=even(height*aspect);}
            job.report("H.264  "+width+" × "+height);
            mux=new MediaMuxer(output,MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4);
            if(voice!=null)audio.setDataSource(voice.getAbsolutePath());else audio.setDataSource(job.service,job.uri,null);
            for(int i=0;i<audio.getTrackCount();i++){
                MediaFormat fmt=audio.getTrackFormat(i);
                if(fmt.getString(MediaFormat.KEY_MIME).startsWith("audio/")){
                    if(!fmt.getString(MediaFormat.KEY_MIME).equals("audio/mp4a-latm"))throw new IOException("Original audio must be AAC");
                    audio.selectTrack(i);audioTrack=mux.addTrack(fmt);break;
                }
            }
            MediaFormat format=MediaFormat.createVideoFormat("video/avc",width,height);
            format.setInteger(MediaFormat.KEY_COLOR_FORMAT,MediaCodecInfo.CodecCapabilities.COLOR_FormatSurface);
            format.setInteger(MediaFormat.KEY_FRAME_RATE,30);
            format.setInteger(MediaFormat.KEY_BIT_RATE,q>=1080?7500000:q>=720?4000000:1800000);
            format.setInteger(MediaFormat.KEY_I_FRAME_INTERVAL,2);
            format.setInteger(MediaFormat.KEY_MAX_B_FRAMES,0);
            encoder=MediaCodec.createEncoderByType("video/avc");
            encoder.configure(format,null,null,MediaCodec.CONFIGURE_FLAG_ENCODE);
            if(audioTrack<0)throw new IOException("No audio track");
            AudioGuard.skipPreroll(audio);
            input=encoder.createInputSurface();encoder.start();
            gl=new FrameGL(job,width,height,w/(float)h);
            gl.start(input);
            decoder=MediaCodec.createDecoderByType(src.getString(MediaFormat.KEY_MIME));
            decoder.configure(src,gl.surface,null,0);decoder.start();
            boolean sent=false,done=false;
            MediaCodec.BufferInfo decoded=new MediaCodec.BufferInfo();
            long last=-1,delta=0;
            int line=0,pct=-1;
            while(!done){
                job.check();drain(false);
                if(!sent)sent=PhoneJob.feed(video,decoder);
                int i=decoder.dequeueOutputBuffer(decoded,10000);
                if(i<0)continue;
                done=(decoded.flags&MediaCodec.BUFFER_FLAG_END_OF_STREAM)!=0;
                long ms=Math.max(0,decoded.presentationTimeUs/1000);
                while(line<cues.size()&&ms>=cues.get(line).end){
                    Speech.Cue c=cues.get(line++);delta=c.until-c.end;
                }
                Speech.Cue active=line<cues.size()&&ms>=cues.get(line).start?cues.get(line):null;
                long time=active==null?ms+delta:active.out+(ms-active.start)*(active.until-active.out)/(active.end-active.start);
                boolean show=decoded.size>0&&(last<0||time-last>=31);
                decoder.releaseOutputBuffer(i,show);
                if(!show)continue;
                String caption=active!=null&&time<active.out+active.spoken&&job.opt.optBoolean("subs")?active.text:"";
                gl.draw(time,caption);
                last=time;
                int n=(int)Math.min(99,ms*100/job.duration);
                if(n!=pct){job.report("Render   "+n+"%");pct=n;}
            }
            if(last<0)throw new IOException("No decoded video");
            long target=job.duration+delta;
            if(target-last>65){drain(false);gl.repeat(target-33);}
            encoder.signalEndOfInputStream();drain(true);audioTo(target*1000);
            if(!wroteAudio)throw new IOException("No audio samples. MP4 not saved.");
            mux.stop();
        }finally{
            if(decoder!=null)decoder.release();
            if(gl!=null)gl.close();
            if(encoder!=null)encoder.release();
            if(input!=null)input.release();
            if(mux!=null)mux.release();
            video.release();audio.release();
        }
    }
}
