package mm.recap.studio;

import android.media.*;
import java.io.*;
import java.nio.ByteBuffer;
import java.util.List;

/** Gemini mono PCM at 24000 Hz, streamed into an AAC track with gaps at their mapped times. */
final class Narration {
    final PhoneJob job;
    final List<Speech.Cue> cues;
    int index=0;
    long pos=0;
    InputStream clip;
    final byte[] buf=new byte[4096];
    Narration(PhoneJob j,List<Speech.Cue> list){job=j;cues=list;}
    void read(ByteBuffer b,int count)throws Exception{
        while(count>0){
            Speech.Cue cue=index<cues.size()?cues.get(index):null;
            long gap=cue==null?count:cue.out*48-pos;
            int take;
            if(gap>0){
                take=(int)Math.min(Math.min(count,buf.length),gap);
                java.util.Arrays.fill(buf,0,take,(byte)0);
            }else{
                if(clip==null)clip=new FileInputStream(cue.pcm);
                take=clip.read(buf,0,Math.min(count,buf.length));
                if(take<0){clip.close();clip=null;index++;continue;}
            }
            b.put(buf,0,take);pos+=take;count-=take;
        }
    }
    void encode(File out)throws Exception{
        Speech.Cue last=cues.get(cues.size()-1);
        long bytes=(job.duration+last.until-last.end)*48;
        MediaCodec c=MediaCodec.createEncoderByType("audio/mp4a-latm");
        MediaMuxer mux=null;
        try{
            mux=new MediaMuxer(out.getAbsolutePath(),MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4);
            MediaFormat f=MediaFormat.createAudioFormat("audio/mp4a-latm",24000,1);
            f.setInteger(MediaFormat.KEY_AAC_PROFILE,MediaCodecInfo.CodecProfileLevel.AACObjectLC);
            f.setInteger(MediaFormat.KEY_BIT_RATE,64000);
            c.configure(f,null,null,MediaCodec.CONFIGURE_FLAG_ENCODE);c.start();
            int track=-1;
            boolean finished=false;
            MediaCodec.BufferInfo info=new MediaCodec.BufferInfo();
            while(true){
                job.check();
                int i=finished?-1:c.dequeueInputBuffer(2000);
                if(i>=0){
                    ByteBuffer input=c.getInputBuffer(i);input.clear();
                    long stamp=pos*1000/48;
                    int n=(int)Math.min(Math.min(4096,input.remaining()&~1),bytes-pos);
                    if(n>0)read(input,n);else finished=true;
                    c.queueInputBuffer(i,0,n,stamp,finished?MediaCodec.BUFFER_FLAG_END_OF_STREAM:0);
                }
                int o=c.dequeueOutputBuffer(info,finished?10000:1000);
                if(o==MediaCodec.INFO_OUTPUT_FORMAT_CHANGED){track=mux.addTrack(c.getOutputFormat());mux.start();}
                if(o<0)continue;
                if(info.size>0&&(info.flags&MediaCodec.BUFFER_FLAG_CODEC_CONFIG)==0&&info.presentationTimeUs>=0)
                    mux.writeSampleData(track,c.getOutputBuffer(o),info);
                c.releaseOutputBuffer(o,false);
                if((info.flags&MediaCodec.BUFFER_FLAG_END_OF_STREAM)!=0)break;
            }
            mux.stop();
        }finally{
            if(clip!=null)clip.close();
            c.release();if(mux!=null)mux.release();
        }
    }
}
