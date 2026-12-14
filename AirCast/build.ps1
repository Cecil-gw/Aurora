$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
New-Item -ItemType Directory -Force classes | Out-Null
javac -encoding UTF-8 --release 8 -classpath android-35/android.jar -d classes Main.java Cast.java
jar cf app.jar -C classes .
java -cp android-15/lib/d8.jar com.android.tools.r8.D8 --lib android-35/android.jar --min-api 26 app.jar
.\android-15\aapt.exe package -f -M AndroidManifest.xml -S res -I android-35/android.jar -F base.apk
.\android-15\aapt.exe add base.apk classes.dex
.\android-15\zipalign.exe -f 4 base.apk aligned.apk
if(!(Test-Path app.jks)){keytool -genkeypair -keystore app.jks -alias cast -keyalg RSA -validity 10000 -dname CN=AirCast}
java -jar android-15/lib/apksigner.jar sign --ks app.jks --out AirCast.apk aligned.apk
java -jar android-15/lib/apksigner.jar verify --verbose AirCast.apk
