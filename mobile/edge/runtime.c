#include <Python.h>
#include <jni.h>

static int ready;
static int initialize(const char *path){
    PyConfig cfg;
    PyConfig_InitIsolatedConfig(&cfg);
    cfg.site_import=0;
    cfg.write_bytecode=0;
    cfg.install_signal_handlers=0;
    cfg.module_search_paths_set=1;
    wchar_t *p=Py_DecodeLocale(path,NULL);
    if(!p)return 0;
    PyStatus status=PyWideStringList_Append(&cfg.module_search_paths,p);
    PyMem_RawFree(p);
    if(!PyStatus_Exception(status))status=PyConfig_SetBytesString(&cfg,&cfg.home,path);
    if(!PyStatus_Exception(status))status=PyConfig_SetString(&cfg,&cfg.program_name,L"recap");
    if(!PyStatus_Exception(status))status=Py_InitializeFromConfig(&cfg);
    PyConfig_Clear(&cfg);
    if(PyStatus_Exception(status))return 0;
    PyEval_SaveThread();
    return 1;
}
JNIEXPORT jint JNICALL Java_mm_recap_studio_Edge_speak(JNIEnv *e,jclass cls,jstring home,jbyteArray msg,jstring name,jstring file){
    if(!ready){
        const char *path=(*e)->GetStringUTFChars(e,home,NULL);
        ready=initialize(path)?1:-1;
        (*e)->ReleaseStringUTFChars(e,home,path);
    }
    if(ready!=1)return 1;
    PyGILState_STATE g=PyGILState_Ensure();
    PyObject *mod=PyImport_ImportModule("voice");
    int result=2;
    if(mod){
        jbyte *text=(*e)->GetByteArrayElements(e,msg,NULL);
        const char *voice=(*e)->GetStringUTFChars(e,name,NULL);
        const char *dest=(*e)->GetStringUTFChars(e,file,NULL);
        PyObject *out=PyObject_CallMethod(mod,"speak","y#yy",text,(Py_ssize_t)(*e)->GetArrayLength(e,msg),voice,dest);
        result=out?0:3;
        Py_XDECREF(out);
        Py_DECREF(mod);
        (*e)->ReleaseStringUTFChars(e,name,voice);
        (*e)->ReleaseStringUTFChars(e,file,dest);
        (*e)->ReleaseByteArrayElements(e,msg,text,JNI_ABORT);
    }
    PyErr_Clear();
    PyGILState_Release(g);
    return result;
}
