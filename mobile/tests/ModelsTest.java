package mm.recap.studio;

import java.io.*;
import java.util.*;

public class ModelsTest {
    static String read(String text)throws Exception{
        return Models.keys(new ByteArrayInputStream(text.getBytes("UTF-8")));
    }
    public static void main(String[] args)throws Exception{
        assert read("\uFEFFexport GEMINI_API_KEY = 'example_1' # ignored\r\n").equals("example_1");
        assert read("GEMINI_API_KEY=unused\nGEMINI_IMAGE_PROJECT_10_KEY=test10\nGEMINI_IMAGE_PROJECT_2_KEY=\"test2\"\nGEMINI_IMAGE_PROJECT_3_KEY=test2").equals("test2\ntest10");
        assert read("GEMINI_PROXY=invalid\nGEMINI_API_KEY=A-b\nGEMINI_IMAGE_PROJECT_1_KEY=").equals("A-b");
        try{read("GEMINI_API_KEY=\n# GEMINI_IMAGE_PROJECT_2_KEY=none");throw new AssertionError();}catch(IOException ok){}
        try{read("GEMINI_API_KEY=bad\n"+new String(new char[65536]));throw new AssertionError();}catch(IOException ok){}
        assert Models.chain(Models.TEXT[0],false).equals(Arrays.asList(Models.TEXT));
        assert Models.chain(Models.TTS[0],true).equals(Arrays.asList(Models.TTS));
        assert Models.chain("custom",false).size()==6;
        try{Models.chain("../bad",true);throw new AssertionError();}catch(IllegalArgumentException ok){}
        System.out.println("9 settings checks passed");
    }
}
