# Recap → Myanmar (+ Splitter + Song Translator)

**English၊ တရုတ်၊ ဟိန္ဒီ၊ ကိုရီးယား … ဘယ်ဘာသာနဲ့ ပြောထားတဲ့ recap / ဇာတ်လမ်းပြော video ကိုမဆို မြန်မာအသံနဲ့ ပြန်ထုတ်ပေးတဲ့ Windows tool**
Full Movie Dub · Whisper + Gemini · Microsoft Edge TTS (Myanmar)
**Splitter** tab — ရှည်တဲ့ video ကို မိနစ်အလိုက် အပိုင်းခွဲ (Ratio + blur နောက်ခံ၊ စာ၊ Part နံပါတ်)

> English: turns a recap/story video narrated in English, Chinese, Hindi, Korean … (detected by itself)
> into the same complete movie with Myanmar (Burmese) dialogue. The original picture timeline is preserved;
> Myanmar TTS is placed at the original speech timestamps, while original music/effects remain outside dialogue.
> The **Splitter** tab cuts long videos into parts; **Song Translator** transcribes and translates user-provided audio into editable Myanmar lyrics and subtitle text.
> See the [English section](#english) below.

---

## Song Translator — နိုင်ငံခြားသီချင်းစာသား မြန်မာလို ဘာသာပြန်ရန်

**Nara SAR မလိုပါ။** ဒီ tab က ကိုယ်တိုင်ထည့်ပေးတဲ့ အသံ/ဗီဒီယိုကို စာသားထုတ်ပြီး မြန်မာလို ပြန်ပေးပါတယ်။ သီချင်းအသံ အသစ်ထုတ်ခြင်း၊ TTS၊ သီချင်း download လုပ်ခြင်း မပါဝင်ပါ။

### စတင်အသုံးပြုပုံ

1. Windows 11 စက်အသစ်တွင် **INSTALL_REQUIREMENTS.bat** ကို တစ်ခါ run ပါ။ ပုံမှန် Song Translator အတွက် FFmpeg, Python, Faster Whisper, Gemini SDK စတဲ့ လိုအပ်သော package တွေကို ရှိပြီးသား setup က တစ်ခါတည်းတပ်ပေးပါတယ်။
2. **RUN.bat → Song Translator** ကိုဖွင့်ပါ။ MP3/WAV/M4A/MP4 စတဲ့ ကိုယ်ပိုင်/ခွင့်ပြုထားတဲ့ဖိုင်ကို အပေါ်ဘက် Source file → Browse ဖြင့် ရွေးပါ။ Output folder မှာ TXT/SRT ထုတ်မည့် folder ကို ရွေးပါ။
3. Source language ကို Auto-detect သို့မဟုတ် သိထားတဲ့ဘာသာ ရွေးပါ။ Target က Myanmar ဖြစ်ပါတယ်။
4. Whisper model ကို medium (multilingual) မှ စတင်စမ်းပါ။ Data သက်သာရန် small တို့ကို ရွေးနိုင်ပါတယ်။ ပထမဆုံး run မှသာ မရှိသေးသော Whisper model ကို download လုပ်ပါမယ်။ GTX 1070 8GB အတွက် Auto GPU / CPU က int8_float32 ကို စမ်းပြီး မကိုက်ညီလျှင် CPU fallback လုပ်ပါတယ်။ CUDA libraries မရှိရင် CPU ကို ကိုယ်တိုင်ရွေးလို့ရပါတယ်။
5. AI engine ကို ရွေးပါ။
   - **Ollama (Local)**: Ollama ဖွင့်ထားပါ။ PowerShell တွင် `ollama list` ရိုက်ပါ။ Refresh installed Ollama models နှိပ်ပြီး ဒေါင်းပြီးသား model ကို ရွေးပါ၊ ဥပမာ `qwen3-local:8b` သို့မဟုတ် `qwen3:8b` (မိမိစာရင်းအတိုင်း နာမည်အတိအကျ)။ Model မရှိလျှင် error ပြပြီး အလိုအလျောက် download မလုပ်ပါ။ Ollama ကို သီးခြားတပ်ရမည်။ [Ollama Windows](https://ollama.com/download/windows)။ GPU အသုံးပြုမှုကို run နေစဉ် `ollama ps` ဖြင့် စစ်ပါ။
   - **Gemini**: Recap ထဲတွင်ရွေးထားသော .env ဖိုင်မှ GEMINI_API_KEY ကိုသုံးပါတယ်။ ကိုယ့် key အတွက် ရနိုင်တဲ့ model အမည်ကို ထည့်ပါ။ ဘာသာပြန်ရန် စာသားကို Gemini သို့ပေးပို့ပြီး အသံဖိုင်ကို local Whisper ကသာ ဖတ်ပါတယ်။ အင်တာနက်/API quota လိုပါတယ်။
6. Literal / Natural / Poetic / Natural + Poetic ထဲမှ နောက်ဆုံးပုံစံကို အရင်စမ်းပါ။ **Start translation** နှိပ်ပါ။ Prepare → Transcribe → Analyze → Translate → Review အဆင့်တွေကို မြင်ရပါမယ်။
7. Waveform နှင့် seek bar ကို နှိပ်၍ အချိန်ရွေးနိုင်ပါတယ်။ ▶/Ⅱ ဖြင့် နားထောင်/ခေတ္တရပ်နိုင်ပြီး Play line ဖြင့် ရွေးထားသော လိုင်းကို နားထောင်ပါ။ Table က လိုင်းကို double-click (သို့) Edit selected line နှိပ်၍ မူရင်းစာသားနှင့် မြန်မာစာသားကို ပြင်ပြီး Apply line edit / mark reviewed နှိပ်ပါ။ ညာဘက် Mood/Theme က AI analysis ရလဒ်ကို ပြသပြီး Review uncertain lines က စစ်ရန်လိုသောလိုင်းသာ ပြပေးမယ်။ View run log နဲ့ အသေးစိတ်ကြည့်ပါ။ လိုင်းအလိုက် မူရင်း start/end timestamp မပြောင်းပါ။
8. **Export TXT / Export SRT** နှိပ်ပါ။ မြန်မာစာဖိုင်နဲ့ `_original` မူရင်းစာဖိုင်ကို အတူထုတ်ပါမယ်။ Flagged သို့မဟုတ် မပြီးသေးသောစာသားအတွက် အတည်ပြုချက်တောင်းမယ်။

### Optional Demucs — နောက်ခံတီးလုံးနှင့် သီဆိုသံခွဲရန်

ပုံမှန်အားဖြင့် မလိုပါ။ အသံဖမ်းမကောင်းမှ **INSTALL_SONG_EXTRAS.bat** ကို run ပြီး ခွင့်ပြုပါ။ ဒီ installer က `.venv-demucs` သီးခြား environment ထဲတွင် CPU PyTorch/Demucs တပ်ဆင်ပေးမည်။ ပထမအကြိမ်အသုံးပြုရာတွင် htdemucs model download လုပ်မည်။ Recap/Splitter environment နှင့် Ollama model ဖိုင်များကို မပြောင်းပါ။ CPU vocal separation က ကြာနိုင်ပြီး Disk/Internet ပိုလိုအပ်သည်။ ပြီးမှ Separate vocals check လုပ်ပါ။ ဖွင့်မထားလျှင် ဒီ dependency မလိုအပ်ပါ။

### ကိုးကားရန် / ပြဿနာဖြေရှင်းရန်

- အကြောင်းအရာ သို့မဟုတ် အချိန်မှားနိုင်သော စာသားများကို review flags ဖြင့် သတိပေးသည်။ သီဆိုသံ ASR အတိအကျမဟုတ်နိုင်၊ အထူးသဖြင့် တီးလုံးကျယ်၊ အသံပေါင်းများသော ဖိုင်များတွင် လူကိုယ်တိုင် ပြန်စစ်ရန် လိုပါသည်။ Flag မရှိခြင်းသည် အမှားမရှိကြောင်း အာမခံချက်မဟုတ်ပါ။
- Song Translator နှင့် Recap/Splitter အလုပ်များကို တပြိုင်နက်စခြင်း မပြုပါ။ GTX 1070 VRAM သက်သာစေရန် Whisper model ကို ဘာသာပြန်မတိုင်မီ release လုပ်ပြီး Ollama API ကို keep_alive=0 သုံးထားသည်။ Ollama က GPU အသုံးပြုခြင်းရှိမရှိကို သီးခြားစစ်ပါ။
- Stop သည် worker နှင့် ၎င်း၏ FFmpeg/Demucs child process များကို ရပ်စေမည်။ Ollama/Gemini server က စပြီးသား request ကို အဆုံးသတ်ချိန်အထိ ဆက်လုပ်နိုင်သည်။
- `jobs/songs/<job-id>/result.json` တွင် တဖြည်းဖြည်းသိမ်းထားသော မူရင်း transcript/ဘာသာပြန်ရလဒ် ရှိမည်။ `reviewed.json` တွင် လက်ဖြင့်ပြင်ထားသောရလဒ် ရှိမည်။ မပြီးသေးသော job ကို အလိုအလျောက် resume မလုပ်သေးပါ။ ဖိုင်များကို လိုအပ်လျှင် backup လုပ်ပြီး မသုံးတော့သော job folder ကို app ပိတ်ထားချိန် ရှင်းနိုင်သည်။

### English quick start

Run INSTALL_REQUIREMENTS.bat, then RUN.bat → Song Translator. Choose a local audio/video file, source language and multilingual Whisper model. Select an installed local Ollama model using Refresh (no automatic Ollama pulls), or Gemini with an API key from the Recap .env. Choose a translation mode and Start. Listen to the original audio, review each timestamped line, apply edits, then export Myanmar and original TXT/SRT. Optional CPU vocal separation is installed separately by INSTALL_SONG_EXTRAS.bat. ASR and translations are estimates; review them before use. No audio generation or online song retrieval.

---

## ဘာလုပ်ပေးလဲ

1. **နားထောင်** — video ထဲက အသံကို စက်ထဲမှာပဲ Whisper နဲ့ စာသားပြောင်းတယ်။ စကားလုံးတိုင်းရဲ့ အချိန်ကို ယူထားတယ်။
   - **Source language** = Auto-detect ဆိုရင် Whisper က ဘယ်ဘာသာလဲ အရင် နားထောင်ကြည့်တယ် (ပထမ ၈ မိနစ်)။ ကိုယ်တိုင်လည်း ရွေးလို့ရတယ်။
   - English ဆို `small.en` (~460 MB)၊ တခြားဘာသာဆို `medium` (~1.5 GB, multilingual) နဲ့ နားထောင်တယ်။ Model တွေကို ပထမဆုံးအကြိမ်ပဲ download လုပ်ရတယ်။
   - ဟိန္ဒီနဲ့ Urdu က အသံတူလို့ Auto-detect မှာ Urdu ထွက်ရင် ဟိန္ဒီအဖြစ် ရေးတယ်။
2. **အပိုင်းခွဲ** — စာကြောင်း၊ အပိုဒ်၊ အသံရပ်တဲ့နေရာတွေမှာ ခွဲပြီး အပိုင်းတိုင်းကို ၄.၂ စက္ကန့်လောက် (အများဆုံး ၅.၆ စက္ကန့်) ထားတယ်။ အပိုင်းများလေ ရုပ်နဲ့ အသံ ပိုကိုက်လေပါ။
3. **ဇာတ်လမ်း မှတ်ဉာဏ်** — Gemini က ဇာတ်လမ်းတစ်ခုလုံးကို အရင်ဖတ်ပြီး ဇာတ်ကောင်နာမည်၊ ဆက်နွယ်မှု၊ နေရာတွေကို မှတ်ထားတယ်။ ဒါကြောင့် နာမည်တွေ တစ်ပုဒ်လုံး တစ်မျိုးတည်း ဖြစ်တယ်။
4. **ဘာသာပြန်** — Gemini က တစ်ခါမှာ အပိုင်း ၄၀ စီ မြန်မာလို ပြန်တယ်။
   - ဇာတ်ကြောင်းပြောသူလို သဘာဝကျတဲ့ စကားပြောပုံစံနဲ့ ပြန်တယ်။
   - အကျဉ်းမချုပ်ဘူး၊ ချန်မထားဘူး။ အပိုင်းတစ်ခုရဲ့ အကြောင်းအရာကို ဘေးအပိုင်းထဲ မရွှေ့ဘူး။
   - ပြန်ပြီးတိုင်း စစ်ဆေးတဲ့အဆင့် (audit) က ချန်ခဲ့တာ၊ နေရာလွဲတာ၊ ထပ်နေတာတွေကို ပြန်ပြင်တယ်။
   - မြန်မာစာလုံးထဲ တခြားဘာသာ စာလုံး ညှပ်ဝင်လာရင် (ဥပမာ "ဧည့်ခန်း" နေရာမှာ "မისခန်း") Gemini ကို ပြန်မေးတယ်။
5. **အသံထုတ်** — Edge TTS မြန်မာအသံ (Thiha ယောက်ျားသံ / Nilar မိန်းမသံ) နဲ့ ထုတ်တယ်။ "Short pauses" ဖွင့်ထားရင် Edge ထည့်တတ်တဲ့ အသံတိတ်ကို ဖြတ်လို့ စာကြောင်းကြားမှာ ~၀.၂၅ စက္ကန့်ပဲ နားတယ်။
6. **Full Movie Dub** — မူရင်း movie ရဲ့ scene/frame အားလုံးကို မဖယ်ဘဲ ထိန်းထားတယ်။ စကားပြောခန်းတစ်ခန်းချင်းမှာ မြန်မာအသံကြာချိန်နဲ့ကိုက်အောင် အဲဒီခန်းကိုပဲ အနည်းငယ်မြန်/နှေးလုပ်ပြီး မူရင်းစကားသံကို လျှော့ထားတယ်။
7. **ဖြည့်စွက်** — Blur box (မူရင်း watermark/စာတန်းဖုံးဖို့)၊ Title၊ Logo၊ Extra text၊ Zoom၊ Flip တွေကို preview ပေါ်မှာ နေရာချပြီး ထည့်လို့ရတယ်။ Video အချိုး (**16:9 / 9:16 / 1:1 / Original**) ကိုလည်း ရွေးလို့ရတယ်။

ထွက်လာတဲ့ video မှာ **မူရင်း movie ပုံရိပ်တစ်ခုလုံး** ပါတယ်။ Dialogue အချိန်မှာ မြန်မာအသံက အစားထိုးဝင်ပြီး dialogue မရှိတဲ့အချိန်မှာ မူရင်း music / sound effects တွေ ဆက်ကြားရပါတယ်။

## Laptop အသစ်မှာ One-click Install (Windows)

| လိုအပ်ချက် | အသေးစိတ် |
|---|---|
| Windows | Windows 10/11 x64 (Intel/AMD) |
| Internet | ပထမဆုံး Setup အတွက် လိုပါတယ်။ Download အကြီးတွေရှိလို့ Wi-Fi တည်ငြိမ်တဲ့နေရာမှာ လုပ်ပါ။ |
| Storage | Setup, FFmpeg archive, Python/Chromium cache နဲ့ နောက်ပိုင်း Whisper model တွေအတွက် အနည်းဆုံး 10 GB လွတ်ထားပါ။ Video/job ဖိုင်တွေက သီးခြားနေရာလိုပါတယ်။ |
| GPU | မဖြစ်မနေ မလိုပါ။ Supported GPU driver ရှိရင် GPU encode လုပ်နိုင်ပါတယ်။ မရရင် CPU သုံးပါတယ်။ |
| Gemini API key | Recap ဘာသာပြန်/အသံအတွက် လိုတဲ့အခါ [Google AI Studio](https://aistudio.google.com/apikey) မှာ ရယူပါ။ **Splitter သာသုံးမယ်ဆိုရင် မလိုပါ။** |

### အဆင့် ၁ — Download & Setup

1. [smart-sync-update branch](https://github.com/kyawlinaung741/recap-en-to-mm/tree/smart-sync-update) ကို ဖွင့်ပါ။ **Code → Download ZIP** နှိပ်ပြီး ZIP ကို အပြည့်အစုံ ဖြည်ပါ။ ZIP ထဲကနေ တိုက်ရိုက်မဖွင့်ပါနဲ့။ ဥပမာ `C:\RecapApp\` လို ကိုယ်ရေးခွင့်ရှိတဲ့ folder ထဲ ထားပါ။
2. App ကို ဖွင့်ထားရင် ပိတ်ပါ။ **`INSTALL_REQUIREMENTS.bat` ကို တစ်ခါပဲ double-click** နှိပ်ပါ။ Windows က Microsoft runtime installer အတွက် UAC အတည်ပြုချက် တောင်းရင် ဆက်လုပ်ဖို့ ခွင့်ပြုပါ။
3. Installer က အောက်ပါအဆင့် ၇ ခုကို အစဉ်လိုက် လုပ်ပေးပါမယ်။

   | Setup step | အလိုအလျောက် လုပ်ပေးမယ့်အရာ |
   |---|---|
   | 1/7 Python | သင့်စက်မှာ Python 3.12 x64 + Tcl/Tk ရှိရင် ပြန်သုံးမယ်။ မရှိရင် python.org ရဲ့ signed Windows installer သွင်းပြီး project ထဲက `.venv\` သီးသန့် environment တည်ဆောက်မယ်။ |
   | 2/7 VC++ | Microsoft Visual C++ x64 Runtime မရှိရင် တရားဝင် Microsoft installer ဖြင့် သွင်းမယ်။ |
   | 3/7 Packages | `requirements.txt` ထဲက Gemini, Whisper, Edge TTS, PyAV, NumPy, Pillow အပါအဝင် Python packages အကုန်သွင်းပြီး dependency consistency စစ်မယ်။ |
   | 4/7 Chromium | မြန်မာ Title/Subtitle/Text Box ပုံထုတ်ဖို့ Playwright Chromium သွင်းမယ်။ |
   | 5/7 FFmpeg | Recap နဲ့ Splitter **နှစ်ခုလုံးသုံးတဲ့ FFmpeg + FFprobe 8.0.1** ကို matching pair အဖြစ် `ffmpeg\` folder ထဲ ပြင်ဆင်မယ်။ |
   | 6/7 Settings | `.env` မရှိမှ `.env.example` ကနေ ကူးမယ်။ ရှိပြီးသား key၊ config နဲ့ job ဖိုင်တွေ မဖျက်ဘူး။ |
   | 7/7 Test | Python imports၊ Tk၊ Chromium၊ FFmpeg/FFprobe version၊ CPU video encoding နဲ့ GPU encoder စမ်းသပ်မှုတွေ စစ်မယ်။ |

4. **`SETUP OK` / `SETUP COMPLETE`** ပြရင် `RUN.bat` ကို double-click ဖွင့်ပါ။ Error ပြရင် စာမျက်နှာအောက်က Troubleshooting ကိုကြည့်ပြီး ပြုပြင်ကာ Installer အတူတူကို ပြန်နှိပ်နိုင်ပါတယ်။

### FFmpeg / Splitter compatibility

- FFmpeg/FFprobe **8.0.1 Windows essentials build** (GTX 1070/Pascal NVENC API 13.0 compatibility အတွက် သတ်မှတ်ထားတဲ့ version) ကို [GyanD 8.0.1 release](https://github.com/GyanD/codexffmpeg/releases/tag/8.0.1) ကနေ ~101 MB download လုပ်မယ်။ ZIP ရဲ့ SHA256 ကို အတည်ပြုပြီးမှ ထည့်မယ်။ FFmpeg/FFprobe နှစ်ခုလုံး version စစ်မယ်။
- Version မှန်တဲ့ standalone pair ရှိပြီးသားဆိုရင် download ပြန်မလုပ်ဘဲ project-local folder ထဲ ပြန်သုံးမယ်။ Download အောင်မြင်ပြီးသား ZIP ကို local setup cache မှာလည်း ပြန်သုံးနိုင်ပါတယ်။ App ထဲက FFmpeg အဟောင်းကို အစားထိုးရရင် `ffmpeg\backup-before-8.0.1-...\` ထဲ backup သိမ်းပေးမယ်။
- **Recap အပါအဝင် Splitter က `ffmpeg\ffmpeg.exe` နဲ့ `ffmpeg\ffprobe.exe` ကို default သုံးပါတယ်။** PATH သတ်မှတ်ဖို့ မလိုပါ။ `config.json` ထဲမှာ `ffmpeg_path` / `ffprobe_path` ကို ကိုယ်တိုင်သတ်မှတ်ထားရင် အဲဒီ override ကိုပဲ အရင်သုံးမှာမို့ မလိုတော့ရင် backup ယူပြီး သက်ဆိုင်ရာ override တွေကို ရှင်းပါ။
- GPU encoder ကို ဗီဒီယိုတိုတစ်ခုနဲ့ စမ်းသပ်ပြီး `h264_nvenc: GPU encoding test OK` စတာတွေ ပြမယ်။ Encoder စာရင်းထဲမှာ ပါနေရုံနဲ့ တကယ် GPU သုံးနိုင်တာ မဟုတ်ပါ။ GPU test မအောင်မြင်ရင် CPU test အောင်မြင်သရွေ့ Setup ဆက်ပြီး App သုံးနိုင်ပါတယ်။
- GTX 1070 အတွက် NVENC video encode နှင့် Whisper CUDA transcription ဟာ သီးခြားစနစ်တွေပါ။ **Driver၊ CUDA 12 cuBLAS / သက်ဆိုင်ရာ cuDNN runtime ကို Setup က အလိုအလျောက် မပြောင်းပါ။** GPU Whisper မရရင် CPU fallback သုံးနိုင်ပါတယ်။ NVIDIA/Intel/AMD driver လိုအပ်ရင် ထုတ်လုပ်သူရဲ့ တရားဝင် driver သွင်းပါ။ Whisper GPU လိုရင် [faster-whisper GPU requirements](https://github.com/SYSTRAN/faster-whisper#gpu) နဲ့ ကိုက်ညီတဲ့ library များ သီးခြားပြင်ဆင်ပါ။

### အဆင့် ၂ — App ဖွင့်ပြီး အသုံးပြုခြင်း

- **Splitter:** `RUN.bat` → **Splitter** tab → **+ Videos** → ကြာချိန်၊ Ratio / Fill၊ Quality၊ Text Box၊ Part Number ရွေးပါ → **START SPLIT**။ ပထမဆုံး ဗီဒီယိုတိုတစ်ခုနဲ့ စမ်းပါ။ Gemini key, Whisper model သို့မဟုတ် TTS internet မလိုပါ။
- **Recap:** Gemini key ကို `.env` ထဲ ဖြည့်ပါ။
   ```ini
   GEMINI_API_KEY=ကိုယ့်_key
   ```
   Key တစ်ခုထက် ပိုထည့်ချင်ရင် App ကိုဖွင့်ပြီး အပေါ်ဘက် **API Keys** ခလုတ်ကို နှိပ်ပါ။ Key 1၊ Key 2၊ Key 3 အကွက်တွေမှာ Google AI Studio က ရထားတဲ့ Key တွေကို ထည့်ပြီး **Save Keys** နှိပ်ပါ။ `.env` ထဲ သိမ်းပေးပြီး နောက်တစ်ကြိမ် **START / RESUME** မှာ သုံးပါတယ်။ Key quota ပြည့်သွားရင် နောက် key ကို ပြောင်းသုံးပါတယ်။
- Recap ပထမဆုံး Transcription စချိန်မှာ ရွေးထားတဲ့ Whisper model ကို Hugging Face ကနေ သီးခြား download လုပ်ပါမယ် (English ~460 MB၊ multilingual medium ~1.5 GB ခန့်)။ Splitter သုံးသူတွေ Data မကုန်စေဖို့ Setup မှာ model ကြီးတွေ ကြိုမဒေါင်းပါ။ Gemini နဲ့ Edge TTS အတွက် သုံးနေချိန် Internet လိုပါတယ်။

### Setup မအောင်မြင်ရင် / စစ်ဆေးချင်ရင်

- `logs\install.log` မှာ အဆင့်လိုက်မှတ်တမ်းကို ကြည့်ပါ။ Error အကြောင်းမသိဘဲ `.venv` / `ffmpeg` folder ကို မဖျက်ပါနဲ့။ Internet ပြန်ကောင်းရင် `INSTALL_REQUIREMENTS.bat` ထပ် run နိုင်ပါတယ်။ အောင်မြင်ပြီးသား package/Chromium/FFmpeg ကို ဖြစ်နိုင်သမျှ ပြန်သုံးမယ်။
- Setup က Python installer၊ VC++ installer နဲ့ FFmpeg ZIP ကို `%LOCALAPPDATA%\RecapMyanmar\setup-cache` မှာ cache ထားပါတယ်။ အောင်မြင်ပြီး App သုံးနိုင်တာ သေချာမှ နေရာလွတ်လိုရင် ဒီ cache ဖိုင်တွေကို ရှင်းနိုင်ပါတယ် (နောက်တစ်ကြိမ် လိုအပ်ရင် ပြန် download ဖြစ်နိုင်ပါတယ်)။
- PowerShell ကို repo folder ထဲမှာ ဖွင့်ပြီး အောက်က commands နဲ့ စစ်နိုင်ပါတယ်။

   ```powershell
   .\.venv\Scripts\python.exe --version
   .\ffmpeg\ffmpeg.exe -version
   .\ffmpeg\ffprobe.exe -version
   .\.venv\Scripts\python.exe .\app\check_install.py
   ```

- Python installer မအောင်မြင်ရင် [Python 3.12.10 x64](https://www.python.org/downloads/release/python-31210/) ကို Tcl/Tk + pip ပါအောင် ကိုယ်တိုင် install လုပ်ပြီး Setup ပြန် run ပါ။ Microsoft runtime တောင်းရင် [Microsoft Visual C++ x64 Redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe) ကို သွင်းပြီး ပြန်စမ်းပါ။ Restart လိုကြောင်း ပြရင် အရင် restart လုပ်ပါ။

> ⚠️ `.env` ထဲမှာ ကိုယ့် key ရှိလို့ ဘယ်သူ့ကိုမှ မပို့ပါနဲ့၊ GitHub ပေါ်လည်း မတင်ပါနဲ့ (`.gitignore` ထဲမှာ ထည့်ထားပြီးသားပါ)။

## သုံးနည်း

**`RUN.bat`** ကို double-click နှိပ်ပါ။ Window မှာ အကွက် ၃ ကွက် ပါပါတယ်။

| နေရာ | လုပ်ရမယ့်အရာ |
|---|---|
| အပေါ် | **Source Video → Browse** နဲ့ video ကို ရွေးပါ။ **Folder** နှိပ်ရင် folder ထဲက video တွေကို တစ်ခုပြီးတစ်ခု လုပ်ပါတယ် (ပြီးပြီးသား video တွေကို ကျော်ပါတယ်)။ **Gemini .env** မှာ `.env` ဖိုင်ကို ရွေးပါ (default က ဒီ folder ထဲက `.env`)။ **Save final to** — folder ရွေးထားရင် ပြီးတဲ့ video ကို `<video နာမည်>_Myanmar.mp4` နဲ့ အဲ့ folder ထဲ ထည့်ပေးပါတယ် (ဗလာထားရင် job folder ထဲမှာပဲ)။ |
| ဘယ်ဘက် | **Source language** (Auto-detect / English / Chinese / Hindi / Korean / …)၊ **Edge TTS Voice** (`my-MM-ThihaNeural` / `my-MM-NilarNeural`) နဲ့ **Edge TTS Speed** (−50% … +100%) ကို ရွေးပါ။ အောက်က **Run Logs** မှာ အလုပ်လုပ်နေတာတွေ ပြပါတယ်။ |
| အလယ် | **Preview** — slider နဲ့ `◀ 5s` / `5s ▶` နဲ့ ကြည့်ချင်တဲ့ အချိန်ကို ရွှေ့ပြီး **Refresh Frame** နှိပ်ပါ။ Title၊ Logo၊ Extra text ကို ဆွဲရွှေ့ပြီး နေရာချလို့ရပါတယ်။ Blur box ကို ဆွဲလို့ရပါတယ်။ |
| ညာဘက် | **Production Tools** — Zoom (1.00–1.25×)၊ Flip (ဘယ်ညာ ပြောင်းပြန်)၊ Voice vol (50–300%)၊ Short pauses၊ **Ratio** (16:9 / 9:16 / 1:1 / Original) နဲ့ **Fill** (Blur background / Black bars / Crop to fill)၊ **+ Draw Blur Box** / Delete Selected၊ Title (စာ၊ အရွယ်)၊ Logo (ဖိုင်၊ အရွယ်၊ အလင်းဖောက်မှု)၊ Extra Text Box။ |
| အောက်ခြေ | **START / RESUME** — စတယ် (ရပ်ထားတာဆိုရင် ဆက်လုပ်တယ်)။ **STOP SAFELY** — အခု လုပ်နေတဲ့ အဆင့်ပြီးမှ ရပ်ပြီး လုပ်ပြီးသမျှ သိမ်းထားတယ်။ **Open Job Folder** — ထွက်လာတဲ့ ဖိုင်တွေ ဖွင့်ကြည့်ဖို့။ **Edit Text** — မြန်မာ narration ကို စာကြောင်းလိုက် ပြင်ဖို့ (အောက်မှာ ကြည့်ပါ)။ |

**ထွက်လာတဲ့ ဖိုင်:** `jobs\<video နာမည်>_<code>\edge_tts_smart_sync\final_edge_tts_smart_sync.mp4`

Job folder ထဲမှာ ကြည့်လို့ရတဲ့ ဖိုင်တွေ:
- `whisper_transcript.txt` — မူရင်းဘာသာ စာသား
- `timestamp_translations.json` — စာပိုင်းတိုင်းရဲ့ မူရင်း နဲ့ မြန်မာ
- `smart_sync_plan.json` — အချိန်ညှိထားတဲ့ plan
- `run.log` — အလုပ်လုပ်သွားတဲ့ မှတ်တမ်း

## Splitter (ဗီဒီယို အပိုင်းခွဲ)

Window ထိပ်က **Splitter** tab ကို နှိပ်ပါ။ ရှည်တဲ့ video ကို မိနစ်အလိုက် အပိုင်းတွေ ခွဲပေးပါတယ် (TikTok / Reels / Facebook အတွက်)။

| | |
|---|---|
| **+ Videos / + Folder** | Video တစ်ခု (သို့) အများကြီး ထည့်ပါ။ အားလုံးကို setting တူတူနဲ့ တစ်ခုပြီးတစ်ခု ခွဲပါတယ်။ |
| **Save to** | ဗလာထားရင် video ဘေးက `<video နာမည်>_parts\` ထဲ သိမ်းပါတယ်။ Folder ရွေးထားရင် `<ရွေးထားတဲ့ folder>\<video နာမည်>_parts\` ထဲ။ ဖိုင်နာမည် `<video နာမည်>_part_01.mp4`, `_part_02.mp4` … |
| **Each part** | အပိုင်းတစ်ပိုင်း ဘယ်နှမိနစ်လဲ (0.5 … 60)။ နောက်ဆုံး အပိုင်းက အရမ်းတိုရင် (အပိုင်းအရှည်ရဲ့ ¼ နဲ့ 20 s အောက်) ရှေ့အပိုင်းထဲ ပေါင်းပါတယ်။ |
| **Smart cut** | ဖွင့်ထားရင် — အချိန်ပြည့်ချိန်မှာ စကားမဆုံးသေးရင် အများဆုံး **N စက္ကန့်** (default 20) အထိ စောင့်ပြီး စကားရပ်တဲ့နေရာ (စာကြောင်းဆုံး ဖြစ်နိုင်ခြေ အများဆုံး) မှာ ဖြတ်ပါတယ်။ ဥပမာ 3 မိနစ် ရွေးထားရင် 3:00 – 3:20 ကြားမှာ ဖြတ်ပါတယ်။ ပိတ်ထားရင် — 3:00 အတိ ဖြတ်ပါတယ်။ နောက်ခံ သီချင်း ရှိရင်လည်း စကားရပ်တာကို ရှာပါတယ်။ |
| **Check cuts** | ရွေးထားတဲ့ video ကို ဘယ်မှာ ဖြတ်မလဲ Parts ဇယားမှာ ကြိုကြည့်ဖို့။ |
| **Ratio / Fill** | **Original** = မူရင်းအတိုင်း။ **16:9 / 9:16 / 1:1** ဆိုရင် ကွက်လပ်ကို **Blur background** (နောက်ခံ ဝါးထားတဲ့ ပုံ) / Black bars / Crop to fill နဲ့ ဖြည့်ပါတယ်။ |
| **Text Box** | အပိုင်းတိုင်းမှာ ပေါ်မယ့် စာ (မြန်မာစာ ရပါတယ်)။ အရွယ်၊ Opacity၊ နောက်ခံ အမည်းကွက်။ Preview ပေါ်မှာ ဆွဲရွှေ့ပါ။ |
| **Part Number** | **Show** ကို ဖွင့်/ပိတ်ပါ။ `{n}` = 1, 2, 3 · `{mm}` = ၁, ၂, ၃ · `{total}` = အပိုင်း စုစုပေါင်း (`{mm}` သုံးရင် မြန်မာဂဏန်းနဲ့)။ ဥပမာ `Part {n}/{total}` → Part 2/5၊ `အပိုင်း {mm}/{total}` → အပိုင်း ၂/၅။ Preview ပေါ်မှာ ဆွဲရွှေ့ပါ။ |
| **START SPLIT / STOP** | STOP ပြီး ပြန် START ရင် ပြီးပြီးသား အပိုင်းတွေကို ချန်ပြီး ကျန်တာပဲ ဆက်လုပ်ပါတယ်။ Setting ပြောင်းရင် အပိုင်းတွေကို ပြန်လုပ်ပါတယ်။ |

**Smart Hybrid Render (GPU + CPU)**

- **Stream Copy** — Original frame၊ 1080p မူရင်း resolution၊ Text Box / Part Number မပါဘဲ ဖြတ်မယ့် start/end နှစ်ခုလုံး keyframe နဲ့ ကိုက်ညီမှသာ သုံးပါတယ်။ ဒီနည်းက video ကို ပြန် encode မလုပ်ဘဲ မြန်မြန်ခွဲပေးနိုင်ပါတယ်။
- အဲဒီအခြေအနေမပြည့်ရင် (ဥပမာ Blur/Crop/Ratio ပြောင်းခြင်း၊ Text Box/Part Number ထည့်ခြင်း၊ 720p/480p ရွေးခြင်း၊ keyframe မကိုက်ခြင်း) ရရှိတဲ့ GPU encoder ကို **NVIDIA NVENC → Intel Quick Sync → AMD AMF** အစဉ်နဲ့ ရွေးပြီး encode လုပ်ပါတယ်။
- GPU encoder အမှားတက်ခြင်း သို့မဟုတ် သတ်မှတ်ထားတဲ့ အချိန်ကျော်ခြင်းဖြစ်ရင် **အဲဒီအပိုင်းတစ်ခုတည်းကို CPU libx264 နဲ့ ပြန်လုပ်ပါတယ်**။ GPU encoder မအောင်မြင်တဲ့ run မှာ ကျန်အပိုင်းတွေကို CPU libx264 နဲ့ တိုက်ရိုက်ဆက်လုပ်ပါတယ်။ နောက် run မှာ GPU ကို ပြန်စမ်းပါတယ်။
- **Sequential Worker = 1** — FFmpeg filter/audio အလုပ်များကြောင့် CPU နှင့် GPU memory မလွန်ကဲစေရန် အပိုင်းများကို တစ်ပိုင်းပြီးမှ နောက်တစ်ပိုင်း render လုပ်ပါတယ်။
- **Resume / Checkpoint** — ပြီးသားအပိုင်းတွေကို သိမ်းထားပြီး ရပ်သွားရင် မပြီးသေးတာကနေ ဆက်လုပ်ပါတယ်။

Stream Copy က keyframe မကိုက်တဲ့အခါ အချိန်တိကျမှုကို မထိခိုက်စေဖို့ အလိုအလျောက် Re-encode ကို ပြောင်းသုံးပါတယ်။

## Gemini TTS အသံ

**Narrator Voice** မှာ Edge (my-MM-Thiha / Nilar) အပြင် `gemini:Charon`, `gemini:Kore` … (ယောက်ျားသံ ၅ မျိုး၊ မိန်းမသံ ၅ မျိုး)
ရွေးလို့ရပါတယ်။ ဘာသာပြန်တဲ့ `.env` ထဲက key တွေကိုပဲ သုံးပါတယ်။
- စာကြောင်းတိုင်းကို တစ်ခါစီ မေးရတာမို့ request တိုင်းမှာ "narrator တစ်ယောက်တည်း — အသံ၊ အသက်၊ pitch၊ အမြန်နှုန်း
  တစ်ကားလုံး မပြောင်းရ၊ dialogue လည်း အဲ့ narrator ပဲ ဖတ်" ဆိုတဲ့ ညွှန်ကြားချက် အတူတူကို ထည့်ပေးပါတယ် (တစ်ကားလုံး
  အသံမပြောင်းအောင်)။
- **Gemini voice style** အကွက်မှာ ပြောပုံ (ဥပမာ calm storyteller) ရေးလို့ရပါတယ် — အသံကိုယ်တိုင်တော့ မပြောင်းပါ။
- Key တစ်ခုရဲ့ ဒီနေ့ quota ကုန်ရင် နောက် key ကို ပြောင်းသုံးပါတယ်။ အကုန်ကုန်ရင် ရပ်ပြီး ပြီးသားစာကြောင်းတွေ သိမ်းထားလို့
  မနက် START/RESUME နှိပ်ရင် ကျန်တာပဲ ဆက်လုပ်ပါတယ်။ VPN လိုပါတယ် (Gemini က မြန်မာကနေ တိုက်ရိုက် မရ)။

## စာတန်း (Narration Subtitle) နဲ့ Video quality

**Narration Subtitle** (ညာဘက် Production Tools အောက်ဆုံး) — အသံပြောနေတဲ့ မြန်မာစာကို video ပေါ်မှာ စာတန်းအဖြစ် ထည့်ပေးပါတယ်။
- Font (စက်ထဲမှာ ရှိတဲ့ မြန်မာ font တွေ)၊ အရွယ်၊ Bold၊ စာလုံးအရောင်၊ အနားကွပ် (Outline)၊ အရိပ်၊ နောက်ခံ box အရောင် / opacity၊ အကျယ်
  ရွေးလို့ရပါတယ်။ Preview ပေါ်မှာ ဆွဲရွှေ့ပြီး နေရာ ချထားပါ။
- စာကြောင်းရှည်ရင် ၂ ကြောင်းစီ ကတ်တွေ ခွဲပြီး အသံနဲ့ အချိန်ကိုက် ပြပါတယ်။ ကွင်းထဲက English (ဥပမာ "(Zombie)") ကို မပြပါ။
- SRT ဖိုင်ကိုလည်း ထုတ်ပေးပါတယ် — `SRT_for_upload\` folder ထဲမှာ (video ဘေးမှာ မထားပါ၊ နာမည်တူ .srt ရှိရင် VLC / PotPlayer က
  စာတန်း ၂ ထပ် ပြလို့ပါ)။ Subtitle ပိတ်ထားလည်း SRT ထုတ်ပေးပါတယ် (upload လုပ်ဖို့)။

**Quality** (Ratio အောက်) — စက်နိမ့်ရင် video ထုတ်တာ အရမ်းကြာတဲ့ ပြဿနာအတွက်:

| Quality | ဘာလဲ | 20 စက္ကန့် video (CPU, NVIDIA မပါ) |
|---|---|---|
| 1080p — best | အရင်အတိုင်း | ~52 စက္ကန့် |
| 720p — faster | Facebook Reel / TikTok အတွက် လုံလောက် | ~9 စက္ကန့် (~၅.၆ ဆ မြန်) |
| 480p — fastest | စက်နိမ့်အတွက် (ဖုန်းမှာ နည်းနည်း ဝါး) | ~3.6 စက္ကန့် (~၁၄ ဆ မြန်) |

Title / Logo / စာ / စာတန်း အရွယ်တွေကို frame နဲ့ အချိုးကျ လျှော့ပေးလို့ ဘယ် quality မှာမဆို ပုံစံတူပါတယ်။ Quality ပြောင်းရင် video
အပိုင်းတွေပဲ ပြန်လုပ်ပြီး ဘာသာပြန်တာ / အသံ ပြန်မလုပ်ပါ။ Splitter tab မှာလည်း Quality ရွေးလို့ရပါတယ်။

## Full Movie Dub ဘယ်လိုအလုပ်လုပ်လဲ

- မူရင်း video stream ကို scene အဖြစ် မဖယ်ရှားပါ။ မူရင်း movie ရဲ့ ပထမ frame ကနေ နောက်ဆုံး frame အထိ visual story အားလုံးကို ဆက်ထားပါတယ်။
- Whisper ရဲ့ မူရင်း speech timestamps ကို အခြေခံပြီး မြန်မာ TTS ကြာချိန်ကို တိုင်းပါတယ်။ TTS ပိုရှည်ရင် အဲဒီ dialogue window ကိုပဲ နှေးပေးပြီး ပိုတိုရင် အဲဒီ window ကိုပဲ မြန်ပေးပါတယ်။
- Dialogue မဟုတ်တဲ့ gap/scene တွေကို မူရင်း speed နဲ့ ဆက်ထားပါတယ်။ ဒါကြောင့် movie တစ်ခုလုံး မဖြတ်ဘဲ စကားပြောခန်းမှာပဲ အသံနဲ့ရုပ် ပိုကိုက်ပါတယ်။
- မြန်မာအသံဝင်နေတဲ့ dialogue window အတွင်း မူရင်း audio ကို mute/duck လုပ်ပြီး dialogue မရှိတဲ့အချိန်မှာ မူရင်း background music နှင့် sound effects ကို ဆက်ထားပါတယ်။
- ထို့ကြောင့် movie scene တွေ မဖြတ်သွားဘဲ မူရင်းဇာတ်လမ်း flow အတိုင်း ကြည့်ရပြီး စကားပြောနေရာမှာ မြန်မာလို ကြားရပါတယ်။

`full_movie_dub` ကို `false` ထားလျှင် အောက်က legacy Smart Sync mode ကို ပြန်သုံးနိုင်ပါတယ်။

## Legacy Smart Sync ဘယ်လိုအလုပ်လုပ်လဲ

- **ရုပ်ကို အပိုင်းခွဲ** — စာပိုင်းတိုင်းက မူရင်း video ရဲ့ ရုပ်တစ်ပိုင်းကို ပိုင်တယ်။ စာပိုင်း ၂ ခုကြားက အသံတိတ်နေရာကို အလယ်ကနေ ခွဲပြီး ဘေးက စာပိုင်း ၂ ခုကို ဝေပေးတယ်။ Video ရဲ့ ပထမ frame ကနေ နောက်ဆုံး frame အထိ ဘာမှ မကျန်ပါဘူး (V2 full coverage)။
- **အရှည်ကို အသံနဲ့ ညှိ** — ရုပ်တစ်ပိုင်းစီကို မြန်မာအသံ အရှည်အတိုင်း ဖြစ်အောင် နှေးတာ / မြန်တာ (`setpts`) လုပ်တယ်။
- **အမြန်ဆုံး ၁.၂၅ ဆ** — ရုပ်ကို ၁.၂၅ ဆထက် ပိုမမြန်စေဘူး (`max_video_speed`)။ အသံက ဒီထက်တိုနေသေးရင် အဲ့အပိုင်းရဲ့ နောက်ဆုံးက ရုပ်နည်းနည်းကို ဖြတ်တယ်။ အသံက ပိုရှည်ရင် ရုပ်ကို နှေးပေးတယ်။
- **Frame ကို တွဲတွက်** — အပိုင်းတိုင်းရဲ့ frame အရေအတွက်ကို အသံရဲ့ စုစုပေါင်း အချိန်နဲ့ တွက်တယ် (30 fps)။ အပိုင်း ရာနဲ့ချီ ရှိနေတောင် ရုပ်နဲ့ အသံ frame တစ်ဝက်ထက် ပိုမကွာဘူး။ အဆုံးမှာ log က `SYNC OK: picture=… narration=… diff=…` လို့ ပြပါတယ်။
- **ပုံစံ (Ratio / Fill)** — ရရှိတဲ့ GPU encoder ကို NVIDIA NVENC (`h264_nvenc`) → Intel Quick Sync (`h264_qsv`) → AMD AMF (`h264_amf`) အစဉ်နဲ့ သုံးပြီး မရရင် CPU (`libx264`) ကို fallback လုပ်တယ်။

  | Ratio | Video အရွယ် |
  |---|---|
  | 16:9 (default) | 1920×1080 |
  | 9:16 (TikTok / Reels / Shorts) | 1080×1920 |
  | 1:1 | 1080×1080 |
  | Original | မူရင်း video ရဲ့ ပုံစံအတိုင်း (အရှည်ဘက် အများဆုံး 1920) |

  မူရင်းနဲ့ ပုံစံမတူရင် (ဥပမာ 16:9 video ကို 9:16 လုပ်ရင်) **Fill** နဲ့ ရွေးပါ:
  - **Blur background** — ပုံတစ်ခုလုံး မြင်ရပြီး ဘေးကွက်လပ်မှာ အဲ့ပုံကိုပဲ ဝါးပြီး ဖြည့်တယ်။
  - **Black bars** — ဘေးကွက်လပ်ကို အမည်းနဲ့ ဖြည့်တယ်။
  - **Crop to fill** — ပုံကို ချဲ့ပြီး frame ပြည့်အောင် လုပ်တယ်။ ဘေးက ပိုတဲ့အပိုင်းကို ဖြတ်တယ်။

  Zoom / Flip နဲ့ Title၊ Logo၊ Blur box တွေက ရွေးထားတဲ့ Ratio အတိုင်း ထွက်ပြီး preview မှာလည်း ဒီအတိုင်း ပြတယ်။

## Narrator အသံနဲ့ Video Render တစ်ပြိုင်နက်လုပ်ဆောင်ပုံ

Smart Sync အဆင့်မှာ **Producer / Consumer Pipeline** သုံးထားတယ်။ Producer က Narrator TTS အပိုင်းတစ်ခုချင်းကို အစဉ်လိုက် ထုတ်နေချိန် Consumer thread တစ်ခုက ရရှိပြီးသားအပိုင်းရဲ့ Video ကို FFmpeg နဲ့ တစ်ပြိုင်နက် render လုပ်တယ်။ Pending queue ကို **၂ ပိုင်း (`max_pending=2`)** အထိပဲ ကန့်သတ်ထားလို့ အလုပ်များလာတဲ့အခါ memory မတိုးပွားအောင် ထိန်းပေးတယ်။

- Segment အစီအစဉ် မပြောင်းဘူး။ Smart Sync timing နဲ့ checkpoint ကို ဆက်ထိန်းထားပြီး ပြီးပြီးသား Audio / Video အပိုင်းတွေကို ပြန်သုံးနိုင်တယ်။
- STOP တောင်းဆိုမှုနဲ့ render error တွေကို main worker ဆီ ပြန်ပို့တယ်။
- Pipeline ပြီးမှ Audio / Video ကို ပေါင်းစပ်ပြီး နောက်ဆုံး narrator-only audio ကို mux လုပ်တယ်။
- Queue နဲ့ Threading အတွက် Python standard library ကိုပဲ သုံးထားလို့ ဒီ feature ကြောင့် package အသစ် ထပ်သွင်းစရာ မလိုဘူး။

## Gemini key နဲ့ ကန့်သတ်ချက်

- Gemini ကို **ဘာသာပြန်ဖို့ပဲ** သုံးတယ်။ English ကို စာသားပြောင်းတာက စက်ထဲမှာ Whisper နဲ့ လုပ်တယ်။
- အခမဲ့ key မှာ တစ်ရက်ကို သုံးလို့ရတဲ့ အကြိမ်ရေ ကန့်သတ်ထားတယ် (Google project တစ်ခုချင်းစီ အလိုက်)။ ပြည့်ရင်:
  - နောက် key ကို အလိုလို ပြောင်းတယ်။
  - Key တွေ အကုန်ပြည့်ရင် နောက် model ကို ပြောင်းတယ် (`gemini-4-hydrogen → gemini-3.8-flash → gemini-3.5-flash-lite → gemini-3.6-flash → gemini-3.1-flash-lite → gemini-2.5-flash-lite`)။
  - အကုန်ပြည့်သွားရင် ရပ်သွားပေမဲ့ ပြီးသမျှ မပျောက်ဘူး။ နောက်နေ့ (သို့) key အသစ်ထည့်ပြီး **START / RESUME** နှိပ်ရင် ရပ်ခဲ့တဲ့နေရာကနေ ဆက်တယ်။
- Gemini ကို VPN / proxy နဲ့မှ သုံးလို့ရတဲ့ စက်ဆိုရင် `.env` ထဲမှာ `GEMINI_PROXY=http://127.0.0.1:10808` (ကိုယ့် proxy လိပ်စာ) ထည့်ပါ။ `127.0.0.1:10808` (v2rayN) ဖွင့်ထားရင် အလိုလို သုံးပါတယ်။ အမြဲ တိုက်ရိုက်ပဲ သုံးချင်ရင် `GEMINI_PROXY=none` ထည့်ပါ။ Edge TTS ကတော့ proxy မသုံးဘဲ တိုက်ရိုက် အရင်စမ်းပါတယ်။

## အဆင့်မြင့် ပြင်ဆင်ချက် (`config.json`)

Tool ဖွင့်ပြီး START နှိပ်လိုက်ရင် `config.json` ကို အလိုလို ဖန်တီးပေးပါတယ် (UI မှာ ရွေးထားတာတွေ သိမ်းဖို့ပါ)။ လိုမှပဲ ပြင်ပါ:

| Key | Default | အဓိပ္ပာယ် |
|---|---|---|
| `ffmpeg_path`, `ffprobe_path` | (အလိုလို ရှာ) | FFmpeg ဖိုင် လမ်းကြောင်း |
| `python_path` | (အလိုလို ရှာ) | `RUN.bat` သုံးမယ့် Python |
| `max_video_speed` | `1.25` | ရုပ်ကို မြန်စေနိုင်တဲ့ အများဆုံး ဆ |
| `translation_batch_max_items` | `40` | Gemini တစ်ခါမေးရင် ပါမယ့် စာပိုင်းအရေအတွက် |
| `atomic_target_duration`, `atomic_max_duration` | `4.2`, `5.6` | စာပိုင်းတစ်ပိုင်းရဲ့ အရှည် (စက္ကန့်) |
| `translation_audit` | `true` | ပြန်ပြီးတိုင်း စစ်ဆေးတဲ့ အဆင့် |
| `title_font_path` | `C:\Windows\Fonts\mmrtext.ttf` | Title / Extra text ဖောင့် |
| `overlay_blur_strength` | `18` | Blur box ရဲ့ ဝါးအား |
| `whisper_model_other` | `medium` | English မဟုတ်တဲ့ ဘာသာအတွက် Whisper model (NVIDIA GPU မရှိတဲ့ စက်မှာ `small` က ပိုမြန်တယ်) |

## စာကြောင်း ခွဲပုံ

English စာကို **စာကြောင်း (sentence) တစ်ကြောင်းချင်း** ခွဲပြီး ဘာသာပြန်ပါတယ် (VoxCPM recap လိုပါပဲ)။ စာကြောင်း တစ်ဝက်ကနေ မဖြတ်တော့လို့ Gemini က စာကြောင်းတစ်ကြောင်းကို နှစ်ခါ မပြောတော့ပါဘူး။ စာကြောင်းရှည်ရင် ကော်မာ (သို့) အသက်ရှူတဲ့ နေရာမှာ ဖြတ်ပါတယ် (အများဆုံး ၂၄ စက္ကန့်)။ Version အဟောင်းနဲ့ ဘာသာပြန်ပြီးသား job ကို resume လုပ်ရင်တော့ ဖြတ်ပုံဟောင်း (၄–၆ စက္ကန့်) နဲ့ပဲ ဆက်လုပ်ပါတယ် — ဘာသာပြန်ပြီးသားနဲ့ အသံတွေ မပျက်အောင်ပါ။

## စာသား ပြင်နည်း (Edit Text)

ဘာသာပြန်ပြီးသွားရင် **Edit Text** နှိပ်ပြီး စာကြောင်းတိုင်းရဲ့ English မူရင်းနဲ့ မြန်မာ narration ကို ဘေးချင်းယှဉ် ကြည့်ပြီး ပြင်လို့ရပါတယ်။
- **Prev / Next / Go** — စာကြောင်း ရွှေ့ကြည့်ပါ။ **Next problem** — English စာလုံး၊ တခြားဘာသာ စာလုံး ရောနေတဲ့ စာကြောင်းကို ရှာပေးပါတယ်။
- ပြင်ပြီး **Save** နှိပ်ပါ → **START / RESUME** နှိပ်ရင် ပြင်ထားတဲ့ စာကြောင်းကိုပဲ အသံ အသစ်ထုတ်ပြီး ကျန်တာ ပြန်သုံးပါတယ်။
- Render လုပ်နေရင်း စာကြောင်းတစ်ကြောင်း အသံထွက်မလာလို့ ရပ်သွားရင် (ဥပမာ English နဲ့ မြန်မာ ရောနေလို့) ဘယ်စာကြောင်းမှာ ရပ်လဲ ပြပြီး Edit Text ကို အဲ့စာကြောင်းမှာ ဖွင့်ပေးပါတယ်။

## ပြဿနာ ဖြေရှင်းနည်း

| တွေ့ရတာ | လုပ်ရမယ့်အရာ |
|---|---|
| `Python with the required packages was not found` | `INSTALL_REQUIREMENTS.bat` ကို ပြန် run ပါ။ Installer က `.venv` ကို ပြင်ဆင်ပေးပါတယ်။ `logs\install.log` ကို စစ်ပါ။ |
| `Gemini API key မတွေ့ပါ` | `.env` ရှိမရှိ၊ `GEMINI_API_KEY=` နောက်မှာ key ပါမပါ စစ်ပါ။ UI ရဲ့ **Gemini .env** မှာ မှန်ကန်တဲ့ ဖိုင်ကို ရွေးပါ။ |
| `key pool exhausted` / 429 | ဒီနေ့ ကန့်သတ်ချက် ပြည့်သွားလို့ပါ။ Key ထပ်ထည့်ပါ (သို့) နောက်နေ့ **START / RESUME** နှိပ်ပါ။ |
| `open() got an unexpected keyword argument 'metadata_errors'` | `av` version အသစ် (19) ကြောင့်ပါ။ Repo အသစ်ကို ပြန် download လုပ်ပြီး `INSTALL_REQUIREMENTS.bat` ကို ပြန် run ပါ (`av==18.0.0` ကို သွင်းပေးပါမယ်)။ |
| Log မှာ `GPU Whisper failed … using the CPU instead` | NVIDIA GPU ရှိပေမဲ့ CUDA 12 library (cuBLAS/cuDNN) မရှိလို့ CPU နဲ့ ဆက်လုပ်တာပါ။ အလုပ်ပြီးပါတယ်၊ နည်းနည်းပဲ ပိုကြာပါတယ်။ |
| `You are sending unauthenticated requests to the HF Hub. Please set a HF_TOKEN…` ပြပြီး ရပ်နေသလို ဖြစ်နေတယ် | HF token **မလိုပါဘူး**။ Warning သက်သက်ပါ။ ပထမဆုံးအကြိမ်မှာ Whisper model (English ~460 MB၊ တခြားဘာသာ ~1.5 GB) ကို download လုပ်နေတာပါ။ Log မှာ `⬇️ Whisper model: … MB downloaded` လို့ ၅ စက္ကန့်တစ်ခါ ပြပါတယ်။ တစ်ခါပဲ download လုပ်ရပါတယ်။ huggingface.co မဖွင့်ရတဲ့ စက်ဆိုရင် VPN သုံးပါ (သို့) `.env` ထဲမှာ `HF_ENDPOINT=https://hf-mirror.com` ထည့်ပါ။ |
| Edge TTS `NoAudioReceived` | Internet ကို စစ်ပါ။ Tool က တိုက်ရိုက် ၂ ကြိမ်၊ system proxy နဲ့ ၂ ကြိမ် ပြန်စမ်းပါတယ်။ English စာလုံး ရောနေတဲ့ စာကြောင်းဆိုရင် English စာလုံးတွေ ချန်ပြီး တစ်ခါ ထပ်စမ်းပါတယ်။ |
| `403, message='Invalid response status'` (`WSServerHandshakeError`) | Microsoft ရဲ့ အသံ service က ချိတ်ဆက်မှုကို ငြင်းတာပါ — VPN / proxy server တော်တော်များများကို ငြင်းပါတယ်။ **VPN ဖွင့်ထားရင် ပိတ်ပါ** (သို့) server ပြောင်းပါ။ ကွန်ပျူတာ နာရီ/Time zone ကို Settings → Time & language → Set time automatically နဲ့ မှန်အောင်ထားပါ။ မရသေးရင် `INSTALL_REQUIREMENTS.bat` ကို ပြန် run ပါ (edge-tts ကို update လုပ်ပါတယ်)။ ပြီးရင် **START / RESUME**။ VPN မပါရင် မရတဲ့ network ဆိုရင် `.env` ထဲမှာ `EDGE_TTS_PROXY=http://127.0.0.1:<port>` ထည့်ပါ။ |
| `Whisper က … စကားကို ကောင်းကောင်း မကြားရပါဘူး` (သို့) `whisper_transcript.txt` ထဲမှာ "I'm not going to do it." လို စာကြောင်း တူတူတွေ ထပ်ခါထပ်ခါ ရေးထားတယ် | Whisper က ဘာသာ မှားပြီး နားထောင်နေတာပါ (ဥပမာ ဟိန္ဒီ video ကို English လို)။ **Source language** မှာ မှန်တဲ့ ဘာသာကို ရွေးပြီး (သို့) Auto-detect နဲ့ **START / RESUME** ပြန်နှိပ်ပါ။ ဘာသာ မှန်ပါလျက် ဒီ error တက်ရင် `whisper_transcript.txt` ကို စစ်ပါ (သီချင်း / ဆူညံသံ များတာ ဖြစ်နိုင်ပါတယ်)။ ဘာသာပြန်မစခင် ရပ်တာမို့ Gemini quota မကုန်ပါဘူး။ |
| `The video already speaks Burmese` | Auto-detect က မြန်မာစကားလို့ ကြားတာပါ။ မှားရင် Source language မှာ ရွေးပါ။ |
| Gemini `User location is not supported for the API use` | Gemini က ကိုယ့် internet (VPN server) ရဲ့ နိုင်ငံကို လက်မခံတာပါ။ VPN server (နိုင်ငံ) ပြောင်းပြီး **START / RESUME** ပြန်နှိပ်ပါ။ |
| `Edge TTS FAILED at segment 123` | အဲ့စာကြောင်းမှာ အသံ မထွက်လို့ ရပ်တာပါ။ **Yes** နှိပ်ရင် Edit Text ပွင့်လာပါမယ် — မြန်မာလို ပြင်ပြီး Save → **START / RESUME**။ |
| `Gemini JSON response failed after 3 attempts` | Gemini ရဲ့ အဖြေ ပျက်နေတာပါ။ **START / RESUME** ပြန်နှိပ်ရင် ဆက်လုပ်ပါတယ်။ (Story context အဆင့်မှာဆိုရင် အခု version က အဲ့အပိုင်းကို ချန်ပြီး ဆက်သွားလို့ မရပ်တော့ပါ။) |
| `[WinError 2] The system cannot find the file specified` (သို့) `ffmpeg.exe မတွေ့ပါ` (Preview မှာ `00:00 / 00:00`) | FFmpeg မရှိလို့ပါ။ `INSTALL_REQUIREMENTS.bat` ကို ပြန် run ပါ (FFmpeg ကို `ffmpeg\` ထဲ ထည့်ပေးပါမယ်)။ (သို့) [pinned 8.0.1 build](https://github.com/GyanD/codexffmpeg/releases/tag/8.0.1) ကနေ download လုပ်ပြီး `ffmpeg.exe`၊ `ffprobe.exe` ကို `RUN.bat` ဘေးက `ffmpeg` folder ထဲ ထည့်ပါ။ |
| Title မြန်မာစာ မပေါ်ဘူး | `.\.venv\Scripts\python.exe -m playwright install chromium` ကို run ပါ။ ဖောင့်ကို `RECAP_MM_FONT` (environment variable) (သို့) `title_font_path` နဲ့ ပြောင်းလို့ရပါတယ်။ |
| Log မှာ `⚠️ ID 00012: removed letters of another script` | Gemini က မြန်မာစာထဲ တခြားဘာသာ စာလုံး ထည့်ခဲ့လို့ ဖယ်ထားတာပါ။ အဲ့စာကြောင်းကို `timestamp_translations.json` ထဲမှာ ကြည့်ပါ။ |

## Folder ဖွဲ့စည်းပုံ

```
RUN.bat                    UI ဖွင့်ဖို့
INSTALL_REQUIREMENTS.bat   One-click Setup (Python, VC++, packages, Chromium, FFmpeg, checks)
.venv/                     App Python packages (Setup က ဖန်တီးပေး)
ffmpeg/                    FFmpeg 8.0.1 + FFprobe (Recap + Splitter)
logs/install.log           Setup မှတ်တမ်း
.env.example               Gemini key ပုံစံ (.env လို့ copy ကူးပါ)
requirements.txt
app/
  controller.py            UI (tkinter): preview၊ overlay၊ job တွေ စီမံတာ
  planner_worker.py        အဆင့် ၁: Whisper → story context → ဘာသာပြန် → Smart Sync plan
  recap_planner.py         Planner (စာပိုင်းခွဲ၊ Gemini prompt၊ audit၊ ID စစ်တာ)
  render_worker.py         အဆင့် ၂: Edge TTS → Smart Sync render
  core.py                  Edge TTS, parallel Smart Sync render, overlay, mux
  parallel_pipeline.py     bounded TTS producer / FFmpeg video consumer
  preview_tools.py         Preview frame / logo
  splitter.py              Splitter: ဘယ်မှာ ဖြတ်မလဲ (smart cut)၊ အပိုင်း render
  splitter_tab.py          Splitter tab UI
  subtitle_png.py          Narration subtitle: Chromium နဲ့ စာတန်းပုံ (PNG) ထုတ်၊ အချိန်ကိုက်၊ SRT
  subtitle_fonts.py        စက်ထဲက မြန်မာ font စာရင်း
  recap_subtitles.py       Narration Subtitle UI (font / အရောင် / box …)
  gemini_tts.py            Gemini TTS narrator (တစ်ကားလုံး narrator တစ်ယောက်တည်း)
  install.ps1              One-click setup workflow
  get_ffmpeg.ps1           SHA256-verified FFmpeg/FFprobe installer
  check_install.py         Offline setup smoke check
  launch.ps1               Project Python ရှာပြီး UI ဖွင့်တာ
recap_runtime/services/
  whisper_service.py       faster-whisper (GPU / CPU)
  ai_service.py            Gemini client (proxy option)
services/
  text_overlay_service.py  မြန်မာ title စာကို Chromium နဲ့ ပုံထုတ်တာ
tests/                     python -m unittest discover -s tests
```

## Test

```bat
py -3.12 -m unittest discover -s tests
```
Internet မလိုပါဘူး။ Gemini ကို အတုနဲ့ အစားထိုး စမ်းပါတယ်။

## သတိပြုရန်

- Edge TTS က Microsoft ရဲ့ online ဝန်ဆောင်မှုပါ။ Gemini ကတော့ Google ရဲ့ API ပါ။ သူတို့ရဲ့ စည်းကမ်းချက်တွေကို လိုက်နာပါ။
- သုံးမယ့် video ရဲ့ မူပိုင်ခွင့်ကို ကိုယ်တိုင် တာဝန်ယူပါ။

---

## English

**Recap → Myanmar** turns a recap/story video narrated in any language Whisper knows (English, Chinese,
Hindi, Korean, Japanese, Thai, …) into a Myanmar-narrated one on Windows. The **Splitter** tab cuts long
videos into parts.

### How it works
1. **Listen** — local Whisper (faster-whisper; NVIDIA GPU or CPU) writes the speech with word timestamps.
   **Source language** = Auto-detect lets the multilingual `base` model listen to the first 8 minutes
   first; English is heard by `small.en` (~460 MB), any other language by the multilingual `medium`
   (~1.5 GB; `"whisper_model_other": "small"` in config.json is faster on a PC without an NVIDIA GPU).
   Hindi and Urdu sound alike, so an Auto-detected "Urdu" is written as Hindi (choose Urdu to keep Urdu
   letters). Where Whisper writes few sentence marks, the end of a Whisper segment counts as a sentence end.
2. **Split** — sentence/clause/pause boundaries give short sync units (about 4.2 s, at most 5.6 s);
   more units = more sync anchors.
3. **Story memory** — Gemini reads the whole transcript first and keeps names, relationships and
   places consistent.
4. **Translate** — Gemini translates 40 units per request into natural spoken Burmese narration
   (no summary, no shortening, every unit keeps its own content), then an audit pass repairs
   omissions/shifts/duplicates. Letters of another script inside the Burmese (e.g. Georgian "მის"
   inside "ဧည့်ခန်း") are asked again, and if still there removed and logged.
5. **Voice** — Microsoft Edge TTS Myanmar voices (Thiha / Nilar). "Short pauses" trims the silence
   Edge puts around each clip (~0.25 s between lines instead of ~1 s).
6. **Smart Sync** — every unit owns a window of the original picture (the silence between two units
   is split at its middle, so the whole video is used). Each window is slowed down or sped up to the
   length of its Myanmar voice; it never plays faster than 1.25× (`max_video_speed`), and when the
   voice is shorter still the end of that window is cut. Frame counts are cumulative at 30 fps, so
   even hundreds of parts stay within half a frame of the voice (`SYNC OK … diff=…` in the log).
   Output ratio **16:9** (1920×1080), **9:16** (1080×1920), **1:1** (1080×1080) or **Original**
   (the source shape, long side at most 1920); when the source has another shape, **Fill** decides:
   Blur background, Black bars or Crop to fill. Optional zoom/flip; NVENC or libx264.
7. **Production tools** — blur boxes, title, logo and an extra text box placed on the preview.

The output has only the Myanmar voice (no original audio or music).

### Requirements
Windows 10/11 x64 (Intel/AMD), internet and free disk space (at least 10 GB recommended
for setup and model/cache files, plus space for videos). NVIDIA/Intel/AMD GPU drivers
are optional for video encoding; CUDA/cuBLAS and compatible cuDNN libraries for NVIDIA
Whisper GPU inference must be configured separately. The app can fall back to CPU.

### One-click install
1. Download the [smart-sync-update branch](https://github.com/kyawlinaung741/recap-en-to-mm/tree/smart-sync-update) (Code → Download ZIP), then extract the entire ZIP into a writable folder.
2. Close the app and double-click **`INSTALL_REQUIREMENTS.bat`**. It reuses or installs
   Python 3.12 x64 with Tk, installs the required Microsoft VC++ runtime when missing,
   creates/reuses the project `.venv`, installs pip packages and Chromium, and installs
   the SHA256-verified FFmpeg/FFprobe **8.0.1** pair in `ffmpeg\`. This pinned build is
   intended for GTX 1070/NVENC compatibility. Existing compatible pairs and cached
   downloads are reused; replaced project-local FFmpeg files are backed up.
   Existing `.env`, jobs and config are preserved. Windows may ask for UAC approval.
   Setup runs actual import, Chromium, CPU encode/FFprobe and advisory GPU encoder checks.
   Wait for **SETUP OK**, then double-click **`RUN.bat`**. If setup fails, check
   `logs\install.log` and rerun the same installer. Explicit `python_path` / `ffmpeg_path` /
   `ffprobe_path` settings still override defaults, so check those if using an older config.
   **Splitter works offline after setup and needs no API key or Whisper model.**
   For Recap only:
3. Open the automatically created **`.env`** and set `GEMINI_API_KEY=`. More keys
   (`GEMINI_IMAGE_PROJECT_1_KEY`, `GEMINI_IMAGE_PROJECT_2_KEY`, …) are used in turn when one is used
   up; after all keys the next model is tried
   (`gemini-4-hydrogen → gemini-3.8-flash → gemini-3.5-flash-lite → gemini-3.6-flash → gemini-3.1-flash-lite → gemini-2.5-flash-lite`).
   If Gemini needs a proxy, add `GEMINI_PROXY=http://host:port` (a running v2rayN on
   `127.0.0.1:10808` is used automatically; `GEMINI_PROXY=none` forces direct).

Never share or commit your `.env` (it is in `.gitignore`).

The first run downloads the Whisper model (~460 MB for English, ~1.5 GB for other languages) from
huggingface.co; the log shows
`⬇️ Whisper model: … MB downloaded`. No account or HF_TOKEN is needed — the "unauthenticated
requests" line is only a warning. If huggingface.co does not open, use a VPN or set
`HF_ENDPOINT=https://hf-mirror.com` in `.env`.

### Use
Double-click **`RUN.bat`**:
- **Source Video** → Browse (or **Folder** for a batch; finished videos are skipped).
- **Save final to** — when a folder is chosen, each finished video is also saved there as
  `<video name>_Myanmar.mp4`.
- **Source language** (Auto-detect, English, Chinese, Hindi, …), **Edge TTS Voice / Speed** on the left.
- **Preview** in the middle: seek, Refresh Frame, drag the title/logo/text, draw blur boxes.
- **Production Tools** on the right: Zoom, Flip, Voice vol, Short pauses, Ratio + Fill, blur,
  title, logo, extra text.
- **START / RESUME** — starts or continues; **STOP SAFELY** — stops at a safe point and keeps
  everything; **Open Job Folder**; **Edit Text** — read each English line next to its Burmese narration,
  fix the Burmese and Save; START / RESUME then re-voices only the edited lines. When a line gets no
  audio (e.g. English and Burmese mixed), the error names the line and offers to open Edit Text on it.
- Lines are whole English sentences (like the VoxCPM recap tool), so a sentence is never cut in two and told
  twice; a long sentence ends at a comma or a breath (24 s at most). A job translated with an older version
  keeps its 4-6 s lines when resumed.
- When Whisper listens for the wrong language it writes a few phrases again and again ("I'm not going to do
  it." ×40); when a quarter of the Whisper lines repeat, the job stops before translating (no Gemini quota
  used) — choose the right Source language (or Auto-detect) and start again.
- Gemini `User location is not supported for the API use`: Gemini refuses the country of your internet /
  VPN server — change the VPN server and START / RESUME.

### Splitter tab
- **+ Videos / + Folder**, **Save to** (empty = `<video folder>\<name>_parts\`; files `<name>_part_01.mp4` …).
- **Each part** N minutes. **Smart cut** on: when the time is up in the middle of speech, it waits up to
  20 s (adjustable) and cuts in the pause most likely to end a sentence (also under background music); off:
  exact cuts. A last piece shorter than a quarter part (and 20 s) joins the part before it.
  **Check cuts** lists where the selected video will be cut.
- **Ratio** Original / 16:9 / 9:16 / 1:1 with **Fill** Blur background / Black bars / Crop to fill.
- **Text Box** and **Part Number** (`{n}` 1 2 3, `{mm}` ၁ ၂ ၃, `{total}` — in Myanmar digits too when `{mm}` is
  used), size / opacity / dark box, dragged on the preview.
- **START SPLIT / STOP**: a stopped split goes on from the first unfinished part; changed settings remake
  the parts. Every part is re-encoded so cuts are exact (NVENC when available).
- Edge TTS `403 Invalid response status`: Microsoft refuses many VPN / proxy servers — turn the VPN off (or
  change server), set the Windows clock automatically, or run INSTALL_REQUIREMENTS.bat again; on a network that
  needs a proxy put `EDGE_TTS_PROXY=http://127.0.0.1:<port>` in the .env.

Result: `jobs\<name>_<code>\edge_tts_smart_sync\final_edge_tts_smart_sync.mp4`
(plus `whisper_transcript.txt`, `timestamp_translations.json`, `smart_sync_plan.json`, `run.log`).

### Gemini TTS voice
**Narrator Voice** also lists `gemini:Charon`, `gemini:Kore`, … (5 male, 5 female) next to the Edge voices; they use the
keys of the same `.env`. Every line is its own request, so each one carries the same "one continuous narrator"
direction (same voice, age, pitch and pace for the whole video; dialogue read by that narrator). **Gemini voice
style** adds a delivery preference (e.g. calm storyteller) without changing the voice. A key whose daily quota is
used up is skipped; when all are, the run stops and finished lines are kept for START/RESUME. Needs a VPN in
Myanmar.

### Narration subtitles and video quality
**Narration Subtitle** (bottom of Production Tools): the spoken Burmese is burned in as subtitles — installed
Myanmar font, size, bold, text / outline colour, outline width, shadow, box colour and opacity, width; drag it on
the preview. Long lines become two-line cards timed on the voice; English glosses in ( ) are not shown. An SRT is
always written to `SRT_for_upload\` (not next to the video, where players would show it twice).

**Quality** (under Ratio): 1080p (as before) / 720p / 480p. Measured on 4 CPU threads without an NVIDIA card,
20 s of video: 1080p 52 s, 720p 9 s, 480p 3.6 s. Title, logo, text and subtitle sizes are scaled so the look is
the same; changing it re-renders only the video parts (translation and voice are kept). Splitter has it too.

### Parallel narrator TTS + video rendering

Smart Sync runs a bounded producer/consumer pipeline: the producer creates narration clips in segment order while one FFmpeg consumer renders each ready video segment concurrently. The queue holds at most **2 pending segments**, limiting buffered work. Segment order, Smart Sync timing and reusable audio/video checkpoints are preserved. STOP requests and render errors are propagated to the worker. Audio/video concatenation and final narrator-only audio muxing happen after the pipeline completes. This uses Python's standard-library queue/threading modules; no extra package is required.


### Advanced (`config.json`, created on the first START)
`ffmpeg_path`, `ffprobe_path`, `python_path`, `max_video_speed` (1.25),
`translation_batch_max_items` (40), `atomic_target_duration` / `atomic_max_duration` (4.2 / 5.6),
`translation_audit` (true), `title_font_path`, `overlay_blur_strength` (18),
`whisper_model_other` ("medium"; the Whisper model for languages other than English).

### Tests
`py -3.12 -m unittest discover -s tests` (offline; Gemini is mocked).

### Notes
Edge TTS is a Microsoft online service and Gemini is a Google API — follow their terms. You are
responsible for the rights to the videos you process.

