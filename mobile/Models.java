package mm.recap.studio;

import java.io.*;
import java.util.*;
import java.util.regex.*;

final class Models {
    static final String[] TEXT={"gemini-3.5-flash","gemini-3.5-flash-lite","gemini-3.6-flash","gemini-3.7-flash","gemini-3.1-flash-lite"};
    static final String[] TTS={"gemini-3.1-flash-tts-preview","gemini-2.5-flash-preview-tts"};
    static List<String> chain(String first,boolean voice){
        if(!first.matches("[a-zA-Z0-9._-]+"))throw new IllegalArgumentException("Check Gemini model");
        Set<String> order=new LinkedHashSet<>();
        order.add(first);Collections.addAll(order,voice?TTS:TEXT);
        return new ArrayList<>(order);
    }
    static String keys(InputStream in)throws IOException{
        ByteArrayOutputStream buf=new ByteArrayOutputStream();
        byte[] chunk=new byte[4096];int n;
        while((n=in.read(chunk))!=-1){
            if(buf.size()+n>65536)throw new IOException("Use a small .env file");
            buf.write(chunk,0,n);
        }
        TreeMap<Integer,String> pool=new TreeMap<>();
        String single="";
        Pattern p=Pattern.compile("GEMINI_IMAGE_PROJECT_([0-9]{1,8})_KEY");
        for(String row:buf.toString("UTF-8").replace("\uFEFF","").split("\n")){
            String[] pair=row.trim().replaceFirst("^export\\s+","").split("=",2);
            if(pair.length!=2)continue;
            String key=pair[0].trim(),v=pair[1].split("#",2)[0].trim();
            if(v.length()>1&&((v.startsWith("\"")&&v.endsWith("\""))||(v.startsWith("'")&&v.endsWith("'"))))
                v=v.substring(1,v.length()-1).trim();
            if(!v.matches("[a-zA-Z0-9_-]{1,256}"))continue;
            Matcher m=p.matcher(key);
            if(m.matches())pool.put(Integer.valueOf(m.group(1)),v);
            else if(key.equals("GEMINI_API_KEY"))single=v;
        }
        if(pool.isEmpty()&&single.isEmpty())throw new IOException("No Gemini keys");
        return pool.isEmpty()?single:String.join("\n",new LinkedHashSet<>(pool.values()));
    }
}
