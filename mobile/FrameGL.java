package mm.recap.studio;

import android.graphics.*;
import android.opengl.*;
import android.os.*;
import android.text.*;
import android.view.Surface;
import static android.opengl.GLES20.*;
import static android.opengl.EGL14.*;
import java.io.IOException;
import java.nio.*;
import java.util.concurrent.*;
import org.json.*;

/** Android decoder surface -> GLES transform/overlay -> encoder surface. No frame readback. */
final class FrameGL {
    static final String VERT="attribute vec2 xy;varying vec2 uv;void main(){gl_Position=vec4(xy,0.,1.);uv=vec2(xy.x+1.,1.-xy.y)*.5;}";
    static final String FRAG="#extension GL_OES_EGL_image_external : require\n"+
        "precision mediump float;varying vec2 uv;uniform samplerExternalOES frame;uniform sampler2D art;"+
        "uniform mat4 transform;uniform vec2 fit,cover;uniform float flip,back,radius;uniform vec4 boxes[16];uniform int count;"+
        "vec3 pixel(vec2 p){p=clamp(p,0.,1.);return texture2D(frame,(transform*vec4(p.x,1.-p.y,0.,1.)).xy).rgb;}"+
        "vec3 blurred(vec2 p,float s){vec3 a=vec3(0.);for(int i=-1;i<=1;i++){for(int j=-1;j<=1;j++){a+=pixel(p+vec2(float(i),float(j))*s);}}return a/9.;}"+
        "void main(){vec2 d=(uv-.5)*vec2(flip,1.);vec2 p=d*fit+.5;bool mask=false;"+
        "for(int i=0;i<16;i++){if(i<count){vec4 b=boxes[i];if(all(greaterThanEqual(uv,b.xy))&&all(lessThanEqual(uv,b.zw)))mask=true;}}"+
        "vec3 c;if(any(lessThan(p,vec2(0.)))||any(greaterThan(p,vec2(1.)))){c=back>.5?blurred(d*cover+.5,.027)*.7:vec3(0.);}"+
        "else if(mask)c=blurred(p,radius);else c=pixel(p);vec4 a=texture2D(art,uv);gl_FragColor=vec4(a.rgb+c*(1.-a.a),1.);}";
    final PhoneJob job;
    final JSONObject opt;
    final int w,h;
    final float aspect,scale;
    final int[] tex=new int[2];
    final float[] matrix=new float[16];
    final Semaphore available=new Semaphore(0);
    final FloatBuffer vertices=ByteBuffer.allocateDirect(32).order(ByteOrder.nativeOrder()).asFloatBuffer();
    final HandlerThread events=new HandlerThread("DecoderEvents");
    EGLDisplay display=EGL_NO_DISPLAY;
    EGLSurface window=EGL_NO_SURFACE;
    EGLContext context=EGL_NO_CONTEXT;
    Surface surface;
    SurfaceTexture stream;
    int program;
    Bitmap bitmap;
    String last;
    FrameGL(PhoneJob j,int width,int height,float inputAspect){
        job=j;opt=j.opt;w=width;h=height;aspect=inputAspect;scale=Math.min(w,h)/1080f;
    }
    static int shader(int type,String src)throws Exception{
        int id=glCreateShader(type);glShaderSource(id,src);glCompileShader(id);
        int[] ok=new int[1];glGetShaderiv(id,GL_COMPILE_STATUS,ok,0);
        if(ok[0]==0)throw new IOException(glGetShaderInfoLog(id));
        return id;
    }
    int u(String name){return glGetUniformLocation(program,name);}
    void start(Surface encoder)throws Exception{
        display=eglGetDisplay(EGL_DEFAULT_DISPLAY);
        int[] n=new int[2];
        if(!eglInitialize(display,n,0,n,1))throw new IOException("EGL initialize");
        EGLConfig[] config=new EGLConfig[1];
        int[] attr={EGL_RED_SIZE,8,EGL_GREEN_SIZE,8,EGL_BLUE_SIZE,8,EGL_RENDERABLE_TYPE,EGL_OPENGL_ES2_BIT,
                    EGL_SURFACE_TYPE,EGL_WINDOW_BIT,0x3142,1,EGL_NONE};
        if(!eglChooseConfig(display,attr,0,config,0,1,n,0)||n[0]==0)throw new IOException("Recordable EGL surface unavailable");
        context=eglCreateContext(display,config[0],EGL_NO_CONTEXT,new int[]{EGL_CONTEXT_CLIENT_VERSION,2,EGL_NONE},0);
        window=eglCreateWindowSurface(display,config[0],encoder,new int[]{EGL_NONE},0);
        if(!eglMakeCurrent(display,window,window,context))throw new IOException("EGL make current");
        program=glCreateProgram();
        glAttachShader(program,shader(GL_VERTEX_SHADER,VERT));glAttachShader(program,shader(GL_FRAGMENT_SHADER,FRAG));
        glLinkProgram(program);glGetProgramiv(program,GL_LINK_STATUS,n,0);
        if(n[0]==0)throw new IOException(glGetProgramInfoLog(program));
        glUseProgram(program);glViewport(0,0,w,h);
        int loc=glGetAttribLocation(program,"xy");
        vertices.put(new float[]{-1,-1,1,-1,-1,1,1,1}).position(0);
        glEnableVertexAttribArray(loc);glVertexAttribPointer(loc,2,GL_FLOAT,false,0,vertices);
        glGenTextures(2,tex,0);
        for(int i=0;i<2;i++){
            int target=i==0?GLES11Ext.GL_TEXTURE_EXTERNAL_OES:GL_TEXTURE_2D;
            glActiveTexture(GL_TEXTURE0+i);glBindTexture(target,tex[i]);
            glTexParameteri(target,GL_TEXTURE_MIN_FILTER,GL_LINEAR);glTexParameteri(target,GL_TEXTURE_MAG_FILTER,GL_LINEAR);
            glTexParameteri(target,GL_TEXTURE_WRAP_S,GL_CLAMP_TO_EDGE);glTexParameteri(target,GL_TEXTURE_WRAP_T,GL_CLAMP_TO_EDGE);
        }
        glUniform1i(u("frame"),0);glUniform1i(u("art"),1);
        float r=(w/(float)h)/aspect;
        float cx=Math.min(1,r),cy=Math.min(1,1/r);
        glUniform2f(u("cover"),cx,cy);
        boolean crop="crop".equals(opt.getString("fill"));
        glUniform2f(u("fit"),crop?cx:Math.max(1,r),crop?cy:Math.max(1,1/r));
        glUniform1f(u("flip"),opt.optBoolean("mirror")?-1:1);
        glUniform1f(u("back"),"blur".equals(opt.getString("fill"))?1:0);
        JSONArray masks=opt.optJSONArray("boxes");
        int count=masks==null?0:Math.min(16,masks.length());
        glUniform1i(u("count"),count);glUniform1f(u("radius"),opt.optInt("strength",6)*.001f);
        for(int i=0;i<count;i++){
            JSONArray b=masks.getJSONArray(i);float x=(float)b.getDouble(0),y=(float)b.getDouble(1);
            glUniform4f(u("boxes["+i+"]"),x,y,x+(float)b.getDouble(2),y+(float)b.getDouble(3));
        }
        glActiveTexture(GL_TEXTURE0);
        stream=new SurfaceTexture(tex[0]);events.start();
        stream.setOnFrameAvailableListener(t->available.release(),new Handler(events.getLooper()));
        surface=new Surface(stream);
        bitmap=Bitmap.createBitmap(w,h,Bitmap.Config.ARGB_8888);
    }
    float coord(String key,int i,float def){
        JSONArray p=opt.optJSONArray(key+"Pos");return p==null?def:(float)p.optDouble(i,def);
    }
    void text(Canvas c,String k,String value,float y,int size,int color){
        if(value.isEmpty())return;
        boolean sub=k.equals("sub");
        int width=(int)(w*(sub?opt.optInt("subWidth",86):82)/100f);
        TextPaint p=new TextPaint(Paint.ANTI_ALIAS_FLAG);
        p.setColor(color);p.setTextSize(Math.max(11,size*scale));
        p.setAlpha(opt.optInt(k+"Alpha",100)*255/100);
        p.setShadowLayer(3,1,2,Color.BLACK);
        StaticLayout layout=StaticLayout.Builder.obtain(value,0,value.length(),p,width)
            .setAlignment(Layout.Alignment.ALIGN_CENTER).setIncludePad(true).build();
        float left=Math.max(0,Math.min(w-width,w*coord(k,0,.5f)-width/2));
        float top=Math.max(0,Math.min(h-layout.getHeight(),h*coord(k,1,y)-layout.getHeight()*(sub?1:.5f)));
        c.save();c.translate(left,top);
        if(sub){
            Paint bg=new Paint();bg.setColor(Color.BLACK);bg.setAlpha(opt.optInt("subAlpha",62)*255/100);
            c.drawRoundRect(-4,0,width+4,layout.getHeight(),6,6,bg);
        }
        layout.draw(c);c.restore();
    }
    void overlay(String caption){
        bitmap.eraseColor(Color.TRANSPARENT);
        Canvas c=new Canvas(bitmap);
        if(opt.optBoolean("logo")&&job.logo!=null){
            Bitmap b=job.logo;
            float x=w*coord("logo",0,.80f),y=h*coord("logo",1,.06f),lw=w*opt.optInt("logoSize",16)/100f;
            Paint p=new Paint(Paint.FILTER_BITMAP_FLAG);p.setAlpha(opt.optInt("logoAlpha",65)*255/100);
            c.drawBitmap(b,null,new RectF(x,y,x+lw,y+lw*b.getHeight()/b.getWidth()),p);
        }
        text(c,"title",opt.optString("title"),.12f,opt.optInt("titleSize",54),Color.WHITE);
        text(c,"extra",opt.optString("text"),.84f,opt.optInt("extraSize",42),Color.WHITE);
        text(c,"sub",caption,.92f,opt.optInt("size",48),Color.parseColor(opt.optString("color","#FFFFFF")));
        glActiveTexture(GL_TEXTURE1);glBindTexture(GL_TEXTURE_2D,tex[1]);GLUtils.texImage2D(GL_TEXTURE_2D,0,bitmap,0);
        glActiveTexture(GL_TEXTURE0);last=caption;
    }
    void draw(long time,String caption)throws Exception{
        if(!available.tryAcquire(10,TimeUnit.SECONDS))throw new IOException("Frame timeout");
        glActiveTexture(GL_TEXTURE0);stream.updateTexImage();stream.getTransformMatrix(matrix);
        glUniformMatrix4fv(u("transform"),1,false,matrix,0);
        if(!caption.equals(last))overlay(caption);
        repeat(time);
    }
    void repeat(long time)throws Exception{
        glDrawArrays(GL_TRIANGLE_STRIP,0,4);
        if(glGetError()!=GL_NO_ERROR||!EGLExt.eglPresentationTimeANDROID(display,window,time*1000000L)||!eglSwapBuffers(display,window))
            throw new IOException("GPU render failed");
    }
    void close(){
        if(surface!=null)surface.release();
        if(stream!=null)stream.release();
        if(bitmap!=null)bitmap.recycle();
        if(events.isAlive())events.quitSafely();
        if(display!=EGL_NO_DISPLAY){
            eglMakeCurrent(display,EGL_NO_SURFACE,EGL_NO_SURFACE,EGL_NO_CONTEXT);
            if(window!=EGL_NO_SURFACE)eglDestroySurface(display,window);
            if(context!=EGL_NO_CONTEXT)eglDestroyContext(display,context);
            eglReleaseThread();eglTerminate(display);
        }
    }
}
