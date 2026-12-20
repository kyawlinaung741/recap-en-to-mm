package mm.recap.studio;

import android.media.MediaExtractor;

final class AudioGuard {
    // AAC encoder priming may have a negative timestamp. Track index distinguishes it from EOF.
    static void skipPreroll(MediaExtractor audio){
        while(audio.getSampleTrackIndex()>=0&&audio.getSampleTime()<0){
            if(!audio.advance())break;
        }
    }
    static boolean hasSignal(byte[] pcm){
        int count=0;
        for(int i=0;i+1<pcm.length;i+=2){
            int sample=(pcm[i]&255)|(pcm[i+1]<<8);
            if(Math.abs(sample)>32&&++count>=24)return true;
        }
        return false;
    }
}
