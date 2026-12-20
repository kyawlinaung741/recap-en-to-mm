#include <jni.h>
#include <whisper.h>
#include <vector>
#include <string>
#include <cstring>

extern "C" JNIEXPORT jlong JNICALL Java_mm_recap_studio_Speech_load(JNIEnv *env,jclass,jstring path){
    auto config=whisper_context_default_params();
    config.use_gpu=false;
    const char *p=env->GetStringUTFChars(path,nullptr);
    if(!p)return 0;
    auto *ctx=whisper_init_from_file_with_params(p,config);
    env->ReleaseStringUTFChars(path,p);
    return reinterpret_cast<jlong>(ctx);
}
extern "C" JNIEXPORT void JNICALL Java_mm_recap_studio_Speech_release(JNIEnv *,jclass,jlong ptr){
    whisper_free(reinterpret_cast<whisper_context*>(ptr));
}
extern "C" JNIEXPORT jbyteArray JNICALL Java_mm_recap_studio_Speech_infer(JNIEnv *env,jclass,jlong ptr,jfloatArray data,jint count,jstring language){
    auto *ctx=reinterpret_cast<whisper_context*>(ptr);
    if(!ctx || count<1 || count>env->GetArrayLength(data))return nullptr;
    std::vector<float> pcm(count);
    env->GetFloatArrayRegion(data,0,count,pcm.data());
    if(env->ExceptionCheck())return nullptr;
    auto opt=whisper_full_default_params(WHISPER_SAMPLING_GREEDY);
    const char *lang=env->GetStringUTFChars(language,nullptr);
    if(!lang)return nullptr;
    opt.language=lang;
    opt.n_threads=3;
    opt.print_progress=opt.print_realtime=opt.print_timestamps=false;
    opt.no_context=true;
    opt.suppress_blank=true;
    opt.greedy.best_of=1;
    int rc=whisper_full(ctx,opt,pcm.data(),count);
    env->ReleaseStringUTFChars(language,lang);
    if(rc)return nullptr;
    std::string out;
    for(int i=0;i<whisper_full_n_segments(ctx);i++){
        auto start=whisper_full_get_segment_t0(ctx,i)*10;
        auto end=whisper_full_get_segment_t1(ctx,i)*10;
        std::string text=whisper_full_get_segment_text(ctx,i);
        for(auto &ch:text)if(ch=='\n'||ch=='\r'||ch=='\t')ch=' ';
        out+=std::to_string(start)+"\t"+std::to_string(end)+"\t"+text+"\n";
    }
    auto result=env->NewByteArray(out.size());
    if(result)env->SetByteArrayRegion(result,0,out.size(),reinterpret_cast<const jbyte*>(out.data()));
    return result;
}
