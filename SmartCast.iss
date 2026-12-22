; Aurora Windows 安装包脚本 (Inno Setup 7)

#define MyAppName "Aurora"
#define MyAppVersion "1.6.0"
#define MyAppPublisher "Aurora"
#define MyAppExeName "Aurora.exe"

[Setup]
AppId={{8E6F3A12-9C4B-4E8D-A1D5-5C8B21A9F042}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
UninstallDisplayName={#MyAppName} 卸载
UninstallDisplayIcon={app}\{#MyAppExeName}
LicenseFile=build\LICENSE.txt
SetupIconFile=resources\assets\app-icon.ico
OutputDir=dist
OutputBaseFilename=AuroraSetup
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
PrivilegesRequiredOverridesAllowed=dialog commandline
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "chinese"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"
Name: "japanese"; MessagesFile: "compiler:Languages\Japanese.isl"
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务:";

[Files]
Source: "installer\prepare-upgrade.ps1"; Flags: dontcopy
Source: "dist\Aurora\*"; DestDir: "{app}"; Excludes: "resources\picture\*"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\_internal\resources\assets\app-icon.ico"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\_internal\resources\assets\app-icon.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "立即运行 {#MyAppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\config"
Type: filesandordirs; Name: "{app}\logs"



[Code]
procedure RegisterExtraCloseApplicationsResources;
begin
  RegisterExtraCloseApplicationsResource(False, ExpandConstant('{app}\_internal\resources\adb\AdbWinApi.dll'));
  RegisterExtraCloseApplicationsResource(False, ExpandConstant('{app}\_internal\resources\adb\AdbWinUsbApi.dll'));
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ExitCode: Integer;
  PowerShell: String;
  Arguments: String;
begin
  Result := '';
  if not DirExists(ExpandConstant('{app}')) then
    Exit;
  try
    ExtractTemporaryFile('prepare-upgrade.ps1');
    PowerShell := ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe');
    Arguments := '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' +
      ExpandConstant('{tmp}\prepare-upgrade.ps1') + '" -InstallRoot "' +
      ExpandConstant('{app}') + '"';
    if not Exec(PowerShell, Arguments, '', SW_HIDE, ewWaitUntilTerminated, ExitCode) then
      Result := '无法执行升级前检查。请关闭 Aurora 及其投屏窗口后重试。'
    else if ExitCode <> 0 then
      Result := '旧版 Aurora 或其文件仍被占用，或当前账户无权更新。安装尚未开始，请关闭投屏和相关程序后重试；安装在 Program Files 时请使用管理员权限。';
  except
    Result := '升级前检查失败，安装尚未开始。请关闭 Aurora 后重试。';
  end;
end;
