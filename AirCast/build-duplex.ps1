$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
Set-Location $PSScriptRoot
if(!(Test-Path deps/zxing.jar)){Invoke-WebRequest https://repo.maven.apache.org/maven2/com/google/zxing/core/3.5.3/core-3.5.3.jar -OutFile deps/zxing.jar}
if((Get-FileHash deps/zxing.jar).Hash -ne '8D8064C1636FDAEF7189DD9055C7D59950A8940A12F2293956446EC3C109FD82'){throw 'ZXing checksum mismatch'}
javac -encoding UTF-8 --release 8 -classpath "android-35/android.jar;deps/*" -d classes Main.java LiveScan.java Cast.java Remote.java UsbDesktop.java UsbVideoPackets.java VirtualMouse.java CastPanels.java DesktopPointer.java CursorView.java CursorTheme.java CursorSet.java CursorImport.java CursorColor.java Control.java
jar cf app.jar -C classes .
java -cp android-15/lib/d8.jar com.android.tools.r8.D8 --lib android-35/android.jar --min-api 26 app.jar deps/classes.jar deps/okhttp.jar deps/okio.jar deps/zxing.jar
$dir=Join-Path $env:LOCALAPPDATA 'SmartCast\DuplexSigning'
New-Item -ItemType Directory -Force $dir,rtc-build | Out-Null
$key=Join-Path $dir duplex.p12
$pass=Join-Path $dir password.xml
if(!(Test-Path $pass)){
 if(Test-Path $key){throw 'Missing signing password backup'}
 ConvertTo-SecureString ([Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))) -AsPlainText -Force | Export-Clixml $pass
}
$env:DUPLEX_SIGN=[Net.NetworkCredential]::new('',(Import-Clixml $pass)).Password
try {
 if(!(Test-Path $key)){keytool -genkeypair -keystore $key -storepass:env DUPLEX_SIGN -alias duplex -keyalg RSA -validity 10000 -dname CN=SmartCastDuplex}
 (Get-Content AndroidManifest.xml -Raw -Encoding utf8).Replace('package="local.aircast"','package="local.aircast.duplex"').Replace('android:name=".','android:name="local.aircast.').Replace('轻投屏','轻投屏双向版') | Set-Content rtc-build/AndroidManifest.xml -Encoding utf8
 New-Item -ItemType Directory -Force rtc-build/public-assets | Out-Null
 Copy-Item assets/home.webp rtc-build/public-assets/home.webp -Force
 if((Get-ChildItem rtc-build/public-assets -Force).Count -ne 1){throw 'Unexpected APK assets'}
 .\android-15\aapt.exe package -f -M rtc-build/AndroidManifest.xml -A rtc-build/public-assets -S res -I android-35/android.jar -F rtc-build/base.apk
 .\android-15\aapt.exe add rtc-build/base.apk classes.dex lib/arm64-v8a/libjingle_peerconnection_so.so lib/armeabi-v7a/libjingle_peerconnection_so.so lib/x86_64/libjingle_peerconnection_so.so
 .\android-15\zipalign.exe -f 4 rtc-build/base.apk rtc-build/aligned.apk
 java -jar android-15/lib/apksigner.jar sign --ks $key --ks-pass env:DUPLEX_SIGN --out Public.apk rtc-build/aligned.apk
 java -jar android-15/lib/apksigner.jar verify Public.apk
}finally{Remove-Item Env:DUPLEX_SIGN}
