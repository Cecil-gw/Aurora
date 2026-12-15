$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
New-Item -ItemType Directory -Force classes | Out-Null
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force deps | Out-Null
function Get-BuildDependency($name,$url,$hash) {
    if(!(Test-Path $name)){Invoke-WebRequest "https://repo.maven.apache.org/maven2/$url" -OutFile $name}
    if((Get-FileHash $name).Hash -ne $hash){throw "Invalid dependency: $name"}
}
Get-BuildDependency deps/rtc.aar io/github/webrtc-sdk/android/125.6422.07/android-125.6422.07.aar A0AE793A4539F0DA6FC9B71806ACE876E50B008C30C66FD2EC5EEE38EE030474
Get-BuildDependency deps/okhttp.jar com/squareup/okhttp3/okhttp/3.14.9/okhttp-3.14.9.jar 2570FAB55515CBF881D7A4CEEF49FC515490BC027057E666776A2832465AECA0
Get-BuildDependency deps/okio.jar com/squareup/okio/okio/1.17.2/okio-1.17.2.jar F80CE42D2FFAC47AD4C47E1D6F980D604D247CEB1A886705CF4581AB0C9FE2B8
Push-Location deps
try { jar xf rtc.aar classes.jar jni } finally { Pop-Location }
foreach($abi in @('arm64-v8a','armeabi-v7a','x86_64')) {
 New-Item -ItemType Directory -Force "lib/$abi" | Out-Null
 Copy-Item "deps/jni/$abi/libjingle_peerconnection_so.so" "lib/$abi/"
}
& ./build-duplex.ps1
