# Recap Myanmar Android 0.1
Standalone offline splitter. Build with JDK 17+, Android SDK Platform 35 and build tools 35.0.0. Set ANDROID_HOME and run bash build.sh. Uses a local debug key, unsuitable for distribution.
Test on Android 10+ with a 90 second H.264/AAC MP4 with frequent keyframes. Select 30 s, export, check Movies/Recap Myanmar for playable clips, orientation and audio sync. Repeat with a silent video and cancel mid-export. Keep app foregrounded. Completed parts remain. Only first supported video and first audio track are used. No subtitles, overlays or AI dubbing yet.
