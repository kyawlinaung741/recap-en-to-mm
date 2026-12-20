# Recap Myanmar Android 0.7

[v0.7 APK နဲ့ မြန်မာအသံသွင်းနည်း](../downloads/v0.7/README.md) • PC Bridge v0.6 နဲ့ တွဲသုံးပါ။
Android 10+ test build. Update both the APK and PC Bridge. The desktop app still launches via RUN.bat.

## Standalone • ဖုန်းတစ်လုံးတည်း

Android 10+ ARM64 စမ်းသပ်ဗားရှင်းပါ။ Realme GT Neo 3 (8/128 GB) မှာ H.264/AAC MP4 အတိုတစ်ခုရွေးပြီး **Standalone → Tiny → 720p** နဲ့ အရင်စမ်းပါ။ ဖိုင်အများကြီးရွေးရင် အစဉ်လိုက်လုပ်ပါတယ်။

- **Whisper → SRT** မူရင်းဘာသာ စာတန်းထုတ်ပါတယ်။ ပထမဆုံးသုံးချိန် Tiny (32 MB ခန့်) သို့မဟုတ် Base (60 MB ခန့်) ကို Hugging Face က ဒေါင်းပြီး နောက်တစ်ခါ offline သုံးနိုင်ပါတယ်။
- **Myanmar SRT** က စာသားကို Google Gemini ဆီပို့ပြီး ဘာသာပြန်ပါတယ်။ **Myanmar Dub + MP4** မှာ Edge TTS သို့မဟုတ် Gemini TTS နဲ့ အသံထုတ်ပြီး ရုပ်သံအချိန်ညှိပါတယ်။ ကိုယ်ပိုင် Gemini API key လိုပါတယ်။ တစ်ကြောင်းစီ အသံထုတ်လို့ quota ကုန်နိုင်ပြီး ငွေကျနိုင်ပါတယ်။ Model နဲ့ မြန်မာအသံရရှိမှုကို အရင်စမ်းပါ။
- **Render + original audio** ကို အင်တာနက်မလိုဘဲ မူရင်း AAC အသံနဲ့သုံးနိုင်ပါတယ်။ ဗီဒီယိုထုတ်တဲ့အခါ Overlay Editor ထဲမှာ စာသား၊ Logo နဲ့ အခြားအရာတွေ နေရာရွှေ့နိုင်ပါတယ်။
- ရလဒ်ကို **Download/Recap Myanmar** မှာကြည့်ပါ။ ဖုန်းပူရင် ခဏနားပါမယ်။ Android က ရပ်လိုက်ရင် မူရင်းဖိုင်နဲ့ ဆက်တင်တူတူ ပြန်ရွေးပါ။ သိမ်းထားတဲ့ စာနဲ့ အသံအပိုင်းတွေ ပြန်သုံးနိုင်ပါတယ်။ Render ကို အစက ပြန်လုပ်ပါတယ်။ ဖုန်းထဲ နေရာလွတ်ချန်ထားပါ။

## PC Boost • ဇာတ်ကားအရှည်

အောက်က AUTO နည်းနဲ့ ချိတ်ပါ။ PC မှာ **PC-Inbox** ဖိုင်တွဲထဲကို MP4, MKV, MOV, M4V, WebM ဖိုင်တွေ တိုက်ရိုက်ထည့်ပါ။ ဖုန်းမှာ ဖိုင်ရွေးစရာမလိုပါ။ PC Boost → dub သို့မဟုတ် split → ဆက်တင်ရွေး → **PC-Inbox** → ၁ ဖိုင်ကနေ ၁၀၀ အထိ ရွေး → **Start** နှိပ်ပါ။

PC ပေါ်က မူရင်းဗီဒီယိုကို desktop planner နဲ့ renderer က တိုက်ရိုက်သုံးပါတယ်။ ဖုန်းကနေ ဗီဒီယိုတစ်ကားလုံး ပို့စရာမလိုပါ။ **အသံမထုတ်ခင် စာပြင်မယ်** ကို အမှန်ခြစ်ထားရင် စာစစ်ပြီး Render နှိပ်ပေးရပါမယ်။ အလိုအလျောက်ပြီးစေချင်ရင် မစခင် ဖြုတ်ပါ။ PC က အလုပ်လက်ခံပြီးရင် ဖုန်းလိုင်းပြတ်လည်း PC မှာ ဆက်လုပ်ပါတယ်။ Bridge ဖွင့်ထားပြီး PC ကို Sleep မဝင်အောင်ထားပါ။

ရလဒ်တွေကို PC ရဲ့ **jobs/mobile/boost-…** မှာ ရယူနိုင်ပါတယ်။ မူရင်းဖိုင်ကို မပြောင်းပါနဲ့။ PC ပြန်စရင် တူညီတဲ့ဖိုင်၊ ဘာသာနဲ့ mode ကို ပြန်ရွေးပြီး သုံးလို့ရသေးတဲ့ အလုပ်မှတ်တမ်းတွေ ပြန်သုံးနိုင်ပါတယ်။ တူညီတဲ့အလုပ်ကို ပြန်လုပ်ရင် ရလဒ်တွေ အစားထိုးနိုင်လို့ အရင်ရလဒ်ကို သီးသန့်ကူးထားပါ။

## v0.6 • AUTO တစ်ကြိမ်ချိတ်နည်း

1. ဖုန်းမှာ v0.7 APK ထည့်ပြီး PC မှာ v0.6 ZIP ကို သီးသန့်ဖြည်ပါ။ ပထမဆုံးဆို Python 3.12၊ INSTALL_REQUIREMENTS.bat နဲ့ FFmpeg တပ်ဆင်ပါ။ Dub အတွက် .env ကို ပြင်ပါ။ အရင် Bridge တွေကို ပိတ်ထားပါ။
2. PC မှာ **START-AUTO.bat** တစ်ခုပဲ ဖွင့်ပါ။ Internet အတွက် cloudflared ထည့်မလား မေးရင် Y နှိပ်ပါ။ Enable Internet fallback မှာ Y နဲ့ Enter နှိပ်ပါ။ LAN ပဲသုံးချင်ရင် Enter ပဲနှိပ်ပါ။ Firewall က မေးရင် Private network မှာ TCP 8765 ကို ကိုယ့်ဖုန်းကနေ ခွင့်ပြုပါ။
3. LAN + Internet ready ပေါ်လာရင် QR ကို ဖုန်းကင်မရာနဲ့ ဖတ်ပါ။ **AUTO** နဲ့စတဲ့ စာကြောင်းတစ်ခုလုံးကို ကူးပါ။ APK → PC Boost မှာ ကုဒ်ထည့်ပြီး Refresh နှိပ်ပါ။ VPN မလိုပါ။ “LAN only” ဆိုရင် Internet မရသေးပါ။ နောက်ကျပြီး လိပ်စာအသစ် ရလာရင် Wi-Fi တူနေတုန်း Refresh ထပ်နှိပ်ပါ။
4. AUTO • LAN သို့မဟုတ် AUTO • Internet ပေါ်လာရင် နောက်တစ်ခါ အက်ပ်ဖွင့်တာနဲ့ သိမ်းထားတဲ့ကုဒ်ကို သုံးပြီး ချိတ်ပါမယ်။ LAN ကို အရင်စမ်းပါတယ်။ Wi-Fi တူနေလည်း PC မရောက်နိုင်ရင် Internet ကနေ သွားနိုင်ပါတယ်။ Mobile Data ကုန်နိုင်ပါတယ်။ အလုပ်လုပ်နေချိန် ဖုန်းမှာ အက်ပ်ကိုဖွင့်ထားပြီး PC မှာ Bridge ဖွင့်ထားပါ။ PC ကို sleep မဝင်အောင်ထားပါ။
5. Upload ကို 2 MiB၊ download ကို 4 MiB စီ ခွဲထားပါတယ်။ တစ်ပိုင်းမအောင်မြင်ရင် လမ်းကြောင်း ပြန်စစ်ပြီး နှစ်ကြိမ်အထိ ထပ်စမ်းပါတယ်။ ဖုန်းအက်ပ် သို့မဟုတ် Bridge ပိတ်ပြီးမှ ဖိုင်တစ်ဝက်ကနေ ပြန်စလို့မရပါ။ PC မှာ ပြီးထားတဲ့ဖိုင်တွေ jobs/mobile မှာ ရှိပါတယ်။
6. PC Bridge ပြန်ဖွင့်ရင် Cloudflare လိပ်စာပြောင်းပါတယ်။ PC ရဲ့ LAN IP မပြောင်းရင် အိမ် Wi-Fi ပေါ်မှာ အက်ပ်ပြန်ဖွင့်တာနဲ့ အသစ်ကို သိမ်းပေးပါတယ်။ အဝေးမှာရှိစဉ် PC ပြန်စတာ၊ LAN IP ပြောင်းတာ၊ ဖုန်းဒေတာရှင်းတာတို့မှာ AUTO ကုဒ်အသစ် ပြန်ထည့်ရနိုင်ပါတယ်။ LAN IP မပြောင်းအောင် router မှာ DHCP reservation သုံးနိုင်ပါတယ်။
7. ဖုန်းဘက်က သိမ်းထားတဲ့ကုဒ် ဖျက်ချင်ရင် **Forget** သုံးပါ။ ကုဒ်ပေါက်ကြားရင် PC Bridge အားလုံးပိတ်ပြီး PC ဖိုင်တွဲထဲက Command Prompt မှာ `START-AUTO.bat --reset` လုပ်ပြီး Y နှိပ်ပါ။ ထို့နောက် ပြန်ချိတ်ပါ။

**လုံခြုံရေး** AUTO ကုဒ်ကို ဖုန်းမှာ Android Keystore သုံးပြီး သိမ်းပါတယ်။ PC ရဲ့ ကိုယ်ရေးဖိုင် `%LOCALAPPDATA%/RecapMyanmar/auto-private.json` ကို မမျှဝေပါနဲ့။ Cloudflare ဘက်က Internet လမ်းကြောင်းရဲ့ ဖိုင်နဲ့ ယာယီကုဒ်ကို မြင်နိုင်ပါတယ်။ အရေးကြီးဖိုင်ဆို Internet fallback ကို ပိတ်ပါ။ AUTO ကုဒ်နဲ့ QR ကို မျှဝေပါနဲ့။ အလုပ်ပြီးရင် Ctrl+C နဲ့ ပိတ်ပါ။

## တစ်လမ်းချင်း သီးသန့်သုံးနည်း (AUTO နဲ့ တွဲဖွင့်ဖို့ မလိုပါ)

- **Wi-Fi တူရင်** VPN ပိတ်ပြီး `mobile/PC-Bridge.bat` မှာ PC ရဲ့ LAN IPv4 ကို ရွေးပါ။ Internet Bridge မလိုပါ။
- **Wi-Fi မတူရင်** အောက်က Internet Bridge ကို စမ်းနိုင်ပါတယ်။ ဖုန်းမှာ Tailscale မလိုပါ။ PC နဲ့ ဖုန်းနှစ်ခုလုံး အင်တာနက်ရဖို့ လိုပါတယ်။

1. v0.4 APK နဲ့ PC ZIP နှစ်ခုလုံး သုံးပါ။ ZIP ကို ဖိုင်တွဲသစ်မှာ ဖြည်ပါ။ ပထမဆုံး PC တပ်ဆင်ခြင်းအတွက် Python 3.12 နဲ့ `INSTALL_REQUIREMENTS.bat` လိုပါတယ်။ Dub အတွက် .env ထည့်ပါ။
2. ZIP ဖြည်ထားတဲ့ ဖိုင်တွဲထဲက **START-INTERNET.bat** ကို ဖွင့်ပါ။ Windows မှာ cloudflared မရှိသေးရင် ထည့်မလားမေးပါမယ်။ ထည့်မယ်ဆို Y ရွေးပါ။ winget မရှိရင် [Cloudflare](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/) မှ Windows cloudflared ထည့်ပြီး ပြန်ဖွင့်ပါ။
3. ချိတ်ဆက်မှု စဖို့ သဘောတူရင် Start Internet Bridge မှာ Y နဲ့ Enter နှိပ်ပါ။ PC ပေါ်က QR ကို ဖုန်းကင်မရာနဲ့ ဖတ်ပြီး WEB နဲ့စတဲ့ စာကြောင်းတစ်ခုလုံးကို ကူးပါ။ Website သွားစရာမလိုပါ။
4. APK → PC Boost မှာ ကုဒ်ထည့်ပြီး Refresh နှိပ်ပါ။ အရင်ဆုံး အရေးမကြီးတဲ့ MP4 အတိုနဲ့ Split စမ်းပါ။ PC ကို ဖွင့်ထားပါ။ ပြီးရင် PC မှာ Ctrl+C နှိပ်ပိတ်ပါ။ နောက်တစ်ခါဖွင့်ရင် ကုဒ်အသစ် သုံးပါ။
5. မရရင် PC ရဲ့ outbound TCP 7844 ခွင့်ပြုထားမထားနဲ့ ဖုန်းက trycloudflare.com ကို ချိတ်နိုင်မနိုင် စစ်ပါ။ Router port forwarding မလိုပါ။ Quick Tunnel က စမ်းသပ်သုံးဖို့ဖြစ်ပြီး လိုင်းအမြဲရဖို့ အာမခံမရှိပါ။ PC မှာ .cloudflared/config.yaml ရှိရင် Quick Tunnel နဲ့ မကိုက်နိုင်ပါ။

**ကိုယ်ရေးလုံခြုံမှု** Internet Bridge သည် Cloudflare မှတစ်ဆင့် ယာယီ public address တစ်ခု ထုတ်ပေးပါတယ်။ ကုဒ်ရှိသူတိုင်းက လက်ရှိအလုပ်၊ ဖိုင်နဲ့ API quota ကို သုံးနိုင်ပါတယ်။ Cloudflare က HTTPS ဖြည်ပေးတာကြောင့် ဖိုင်နဲ့ token ကို မြင်နိုင်ပါတယ်။ ကိုယ်ရေးကိုယ်တာဗီဒီယို၊ အရေးကြီးဖိုင်တွေ မပို့ပါနဲ့။ ကုဒ်နဲ့ QR ကို မမျှဝေပါနဲ့။

Internet upload ကို 2 MiB စီခွဲပြီး မအောင်မြင်တဲ့အပိုင်းကို နောက်ထပ်နှစ်ကြိမ် စမ်းပါတယ်။ အပြီးတိုင်ပျက်ရင် Batch ကို အရင်စစ်ပြီး မရောက်သေးတဲ့ ဖိုင်ပြန်တင်ပါ။ App သို့မဟုတ် PC ပိတ်ပြီးရင် အပိုင်းကနေ ပြန်စလို့မရပါ။ LAN နဲ့ Internet launcher ကို သီးသန့် session တွေအဖြစ် သုံးပါတယ်။

## Batch နှင့် Overlay Editor

- MP4 ရွေးတဲ့အခါ တစ်ဖိုင်ကို ဖိထားပြီး တခြားဖိုင်တွေကို လိုက်ရွေးပါ။ Offline မှာ ပထမဖိုင်၊ PC Boost မှာ ရွေးထားတဲ့ဖိုင်အားလုံး သုံးပါတယ်။
- PC Boost မှာ dub သို့မဟုတ် split ရွေးပါ။ အလုပ်အားလုံး အလိုအလျောက် ပြီးစေချင်ရင် dub ရဲ့ စာပြင်မယ် (Review) ကို ပိတ်ပါ။ ဖွင့်ထားရင် ဖိုင်တစ်ခုစီကို စာစစ်ပြီး Render နှိပ်ရပါမယ်။
- Overlay Editor မဖွင့်ခင် လိုချင်တဲ့စာကို ရိုက်ပါ၊ လိုဂိုပုံရွေးပြီး သုံးမယ့် layer တွေကို ဖွင့်ပါ။ ဖုန်းထဲကပုံကို အရွယ်လျှော့ပြီး PC ကိုပို့ပါတယ်။ ဖုန်းမှာ မရွေးရင် PC က mobile/logo.png ကို သုံးနိုင်ပါတယ်။
- Editor မှာ layer နာမည်ရွေးပြီး ပုံပေါ် လက်နဲ့ဆွဲပါ။ dub အတွက် title / extra / logo / sub၊ split အတွက် split စာနဲ့ part နံပါတ်ကို ရွှေ့နိုင်ပါတယ်။ အောက်က slider တွေနဲ့ အရွယ်၊ အလင်းဖောက်နှုန်း စတာတွေ ပြင်ပါ။ စာတန်းအရွယ်နဲ့ အရောင်ကို PC Boost မှာ သတ်မှတ်ပါ။
- + Blur နဲ့ ဘောင် ၁၆ ခုအထိ ထည့်ပါ။ ရွေးထားတဲ့ဘောင်ရဲ့ ညာအောက်ထောင့်ကနေ အရွယ်ပြောင်းပြီး ဘောင်ထဲကနေ နေရာရွှေ့ပါ။ Apply နှိပ်မှ layout ကို လက်ရှိ session မှာ မှတ်ထားပါတယ်။ စိတ်ကြိုက်နေရာတွေက preset ကို အစားထိုးပါတယ်။ ပြန်စဖို့ Reset နှိပ်ပါ။
- Next MP4 နဲ့ ဖိုင်ပြောင်းကြည့်ပါ။ Preview က နေရာချဖို့ နမူနာဖြစ်လို့ စာသား၊ အရောင်၊ blur နဲ့ အရွယ်အစားတွေဟာ PC နောက်ဆုံးရလဒ်နဲ့ ကွာနိုင်ပါတယ်။ ရာခိုင်နှုန်းအလိုက် တူညီတဲ့ layout ကို batch တစ်ခုလုံး သုံးပါတယ်။
- Start နှိပ်ပြီး ဖိုင်ပို့ချိန်မှာ ဖုန်းကိုဖွင့်ထားပါ။ Batch စာရင်းကနေ ဖိုင်တစ်ခုချင်း ရပ်၊ ပြန်စ၊ စာပြင်၊ ဒေါင်းလုပ်လုပ်နိုင်ပါတယ်။ ပြီးတဲ့ဖိုင်အားလုံးကို Batch download နဲ့ ယူနိုင်ပါတယ်။ လက်ရှိဆက်တင်နဲ့ ပြန်ထုတ်မယ် ခလုတ်က ရွေးထားတဲ့ အလုပ်တစ်ခုအတွက်ပဲ ဖြစ်ပါတယ်။

## Tailscale သုံးချင်သူများအတွက်သာ

1. PC နဲ့ Android နှစ်ခုစလုံးမှာ [Tailscale](https://tailscale.com/download) ထည့်ပြီး တူညီတဲ့ private tailnet ထဲ ဝင်ထားပါ။ PC နဲ့ ဖုန်းမှာ VPN ချိတ်ထားပါ။
2. PC-Bridge.bat ဖွင့်ပြီး PC ရဲ့ Tailscale IPv4 (100.x.x.x) ကို ရွေးပါ။ LAN ရော VPN ပါ တစ်ပြိုင်တည်း လက်ခံချင်ရင် PC ရဲ့ IP နှစ်ခုကို space ခြားပြီး ရိုက်ပါ။ ဥပမာ `192.168.1.15 100.88.12.4` နေရာမှာ ကိုယ့်စက်ရဲ့ IP တွေ အစားထိုးပါ။ Enter ပဲနှိပ်ရင် ပထမ IP တစ်ခုတည်း သုံးပါတယ်။
3. VPN လိပ်စာ ခလုတ်ကိုနှိပ်ပြီး QR မှ စာကူးပါ။ အပြင်ထွက်မယ့်အချိန် ကြိုပြီး ကုဒ်ကူးထားပါ။ VPN ကုဒ်နဲ့ Wi-Fi တူချိန်လည်း သုံးနိုင်ပါတယ်။ ကုဒ်ပြောင်းရင် Refresh နှိပ်ပါ။ အလုပ်တန်းက တစ်ခုတည်းပါ။
4. PC ကို sleep မဝင်အောင်ထားပါ။ Windows firewall နဲ့ tailnet access rules မှာ ဖုန်းကနေ PC သို့ TCP 8765 ခွင့်ပြုထားရပါမယ်။ ဖုန်းရဲ့ VPN IP ကိုသာ ခွင့်ပြုတာ အကောင်းဆုံးပါ။ Router port forwarding မလုပ်ပါနဲ့။
5. ဖိုင်ပို့နေချိန် ချိတ်ဆက်မှုပြတ်ရင် စာရင်းကို Refresh လုပ်ပြီး မရောက်သေးတဲ့ဖိုင်တွေ ပြန်တင်ပါ။ PC ရောက်ပြီးသားအလုပ်တွေ ဆက်လုပ်နိုင်ပါတယ်။

## ဖုန်းမှာ အမြန်ဖြတ်တောက်မယ်

MP4 ရွေးပါ။ ကြာချိန်၊ အစနဲ့အဆုံးကို စက္ကန့်နဲ့ထည့်ပါ။ အချိန်မဖြည့်ရင် ဗီဒီယိုအစကနေ အဆုံးထိ သုံးပါတယ်။
တစ်ဖိုင်တည်းသိမ်းတာ၊ အပိုင်းခွဲတာ၊ အသံပိတ်တာ၊ AAC ပါတဲ့ M4A အသံဖိုင်နဲ့ အစားထိုးတာ ရွေးနိုင်ပါတယ်။
Movies/Recap Myanmar မှာ သိမ်းပါတယ်။ App ကို ဖွင့်ထားပါ။

Offline stream copy uses H.264/HEVC and the first AAC track. Start and split move forward to keyframes.
The replacement starts at the trimmed clip's beginning and stops at its end. A short recording leaves silence.
Mute takes precedence. No automatic speed correction in offline mode. Share acts on the last completed clip.

## PC Boost သုံးမယ်

1. ZIP တစ်ခုလုံးဖြည်ပါ။ Windows PC မှာ Python 3.12 (64-bit) သွင်းထားပါ။
   ပထမဆုံးအကြိမ် INSTALL_REQUIREMENTS.bat ဖွင့်ပါ။ FFmpeg၊ FFprobe နဲ့ Chromium လိုပါတယ်။
2. Dub အတွက် .env.example ကို .env အဖြစ် ကူးပြီး GEMINI_API_KEY ထည့်ပါ။ Split အတွက် key မလိုပါ။
   လိုဂိုသုံးရင် mobile/logo.png အဖြစ် ကိုယ့်ပုံကို ထည့်ပါ။
3. LAN သုံးရင် PC နဲ့ ဖုန်းကို ကိုယ်ပိုင် Wi-Fi တစ်ခုတည်း ချိတ်ပါ။ VPN သုံးရင် အပေါ်က နည်းလမ်းအတိုင်း လုပ်ပါ။ mobile/PC-Bridge.bat ဖွင့်ပါ။
   ပထမအကြိမ်မှာ cryptography နဲ့ qrcode ကို သွင်းပေးပါတယ်။ LAN အတွက် PC ရဲ့ Wi-Fi IPv4 ကိုရွေးပါ။
   Firewall မှာ လိုအပ်ရင် Private network အတွက်သာ TCP 8765 ခွင့်ပြုပါ။
4. PC ပေါ်က QR ကို ဖုန်းကင်မရာနဲ့ဖတ်ပြီး စာသားကို ကူးပါ။ QR မပေါ်ရင် IP PIN TOKEN စာကြောင်းကို ကူးပါ။
   APK မှာ MP4 ရွေး၊ PC Boost နှိပ်၊ ကုဒ်ထည့်ပြီး Refresh နှိပ်ပါ။ ကုဒ်ကို အခြားသူဆီ မပေးပါနဲ့။
5. dub သို့မဟုတ် split ရွေးပြီး ပို့ပါ။ မူရင်း MP4 အပြည့်ကို PC ဆီ ပို့ပါတယ်။
   Split ကြာချိန်ကို ပင်မစာမျက်နှာမှာ ရွေးပါ။ Offline အသံနဲ့ ဖြတ်ချိန်ဆက်တင်တွေကို PC ဆီ မပို့ပါ။
6. Review ဖွင့်ထားရင် ဘာသာပြန်ပြီးချိန်မှာ Edit narration နှိပ်ပါ။ တစ်ကြောင်းစီ Save နှိပ်ပြီးမှ စာကြောင်းပြောင်းပါ။
   Render နှိပ်ရင် အသံနဲ့ ဗီဒီယို ထုတ်ပါတယ်။ Download ခလုတ်နဲ့ ဖုန်းရဲ့ Download/Recap Myanmar ထဲ သိမ်းပါ။
7. PC window ကို အလုပ်ပြီးတဲ့အထိ ဖွင့်ထားပါ။ ချိတ်ဆက်မှုပြတ်ရင် တူညီတဲ့ကုဒ်နဲ့ Refresh ပြန်နှိပ်ပါ။
   ပြီးချိန်မှာ Ctrl+C နဲ့ PC Bridge ကို ပိတ်ပါ။ ဖိုင်တွေက PC ရဲ့ jobs/mobile မှာ ကျန်ပါတယ်။

### Scope and privacy

Single operator, one render worker shared across listeners. Sessions retain all uploaded jobs until the server exits. Review, stopped and failed jobs let the next queued job run. Stop/resume is
within the same PC session. A restart creates a fresh code. Do not port forward. LAN/VPN mode uses an ephemeral TLS certificate, a 128-bit certificate fingerprint prefix and a random
session token. Use trusted files only. Only local MP4 files with known size up to 8 GiB can upload.
Anyone with the pairing string and network access can use this session and its API quota.
Whisper runs on PC (model download on first use); transcript and narration may go to Google/Microsoft.
Gemini quotas and charges can apply. No free GPU service, shared backend or public release signing.
Delete jobs manually when no longer needed. Manual modes use separate pairing codes. AUTO shares the queue and transfers across LAN and Internet; avoid changing launcher during a job. In-progress uploads are not resumable. The PC must remain running. Only allow trusted devices. No separate user accounts.

### Build and verification

For the Android Python runtime use Linux x86_64, Python 3.12 with pip and run `bash mobile/edge/build.sh` with ANDROID_NDK_HOME set. This downloads the official ARM64 CPython 3.14.2 archive and packages pure Python sources including [edge-tts](https://github.com/rany2/edge-tts) 7.4.2 (LGPL v3, MIT for srt.py). Source and license files are in assets/edge.zip. To replace a library, set EDGE_DEPS to your own installed source tree and rebuild the runtime and APK. Run `javac -d /tmp/settings mobile/Models.java mobile/tests/ModelsTest.java && java -ea -cp /tmp/settings mm.recap.studio.ModelsTest` for config checks.

On Linux set ANDROID_NDK_HOME to NDK r27d and install CMake, Ninja, curl and zip. Run `bash mobile/native/build-native.sh` to rebuild the arm64 library after native edits. Use JDK 17+, SDK platform 35 and build-tools 35.0.0. Set ANDROID_HOME and run
`bash mobile/build.sh`. It creates a debug-signed APK. Keep signing keys private.
With the PC dependencies plus cryptography installed, run `python mobile/test_boost.py`, `python mobile/test_auto.py`, `python mobile/test_bridge.py` and `python mobile/test_internet.py`, then `python -m unittest discover -s tests` from the repository root.
The bridge tests exercise HTTPS, auth denial, real FFmpeg splitting, editing, and the render
worker with a synthetic cached WAV. They do not call paid services.

On device, try a short non-sensitive H.264/AAC clip first. Check rotation, trim, replacement
audio, cancel, share, Wi-Fi pairing, split and download before testing a short narrated dub.
