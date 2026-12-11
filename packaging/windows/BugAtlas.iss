; BugAtlas Windows installer (Inno Setup 6).
; Build: iscc /DAppVersion=<version> /DSourceCommit=<sha> /DBundleDir=<dir> /DOutputDir=<dir> BugAtlas.iss
; The bundle directory holds bundle.json and runtime\ (Python with BugAtlas installed).

#ifndef AppVersion
  #error AppVersion is required
#endif
#ifndef SourceCommit
  #error SourceCommit is required
#endif
#ifndef BundleDir
  #error BundleDir is required
#endif
#ifndef OutputDir
  #define OutputDir "."
#endif

[Setup]
AppId={{6B0C2F7E-3A51-4C8E-9C61-0B6E2E5F4A17}
AppName=BugAtlas
AppVersion={#AppVersion}
AppVerName=BugAtlas {#AppVersion}
AppPublisher=BugAtlas contributors
VersionInfoDescription=BugAtlas {#AppVersion} ({#SourceCommit})
DefaultDirName={localappdata}\Programs\BugAtlas
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#OutputDir}
OutputBaseFilename=BugAtlas-Setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
InfoBeforeFile=before-install.txt
CloseApplications=no
RestartApplications=no
SetupLogging=yes
UninstallDisplayName=BugAtlas
UsedUserAreasWarning=no

[Files]
Source: "{#BundleDir}\*"; DestDir: "{app}\payload"; Flags: ignoreversion recursesubdirs createallsubdirs

[UninstallRun]
Filename: "{app}\payload\runtime\python.exe"; \
  Parameters: "-I -m bugatlas uninstall --root ""{app}"" --yes --windows-uninstaller"; \
  Flags: runhidden waituntilterminated; RunOnceId: "BugAtlasUninstall"

[UninstallDelete]
Type: files; Name: "{app}\.lock"

[Code]
function BugAtlasArgs(): String;
begin
  Result := '-I -m bugatlas install --bundle "' + ExpandConstant('{app}\payload') +
    '" --root "' + ExpandConstant('{app}') + '"';
  if ExpandConstant('{param:BUGATLASYES|0}') = '1' then
    Result := Result + ' --yes'
  else
    Result := Result + ' --pause';
  if ExpandConstant('{param:BUGATLASCODEX|}') <> '' then
    Result := Result + ' --codex ' + ExpandConstant('{param:BUGATLASCODEX|}');
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
  Show: Integer;
begin
  if CurStep <> ssPostInstall then
    Exit;
  if ExpandConstant('{param:BUGATLASYES|0}') = '1' then
    Show := SW_HIDE
  else
    Show := SW_SHOWNORMAL;
  WizardForm.StatusLabel.Caption := 'Configuring BugAtlas (review the console window)...';
  if not Exec(ExpandConstant('{app}\payload\runtime\python.exe'), BugAtlasArgs(),
              ExpandConstant('{app}'), Show, ewWaitUntilTerminated, ResultCode) then
    ResultCode := -1;
  if ResultCode = 3 then
    SuppressibleMsgBox('BugAtlas setup was cancelled. Your previous BugAtlas installation, ' +
      'if any, was not changed. Run BugAtlas-Setup.exe again when you are ready.',
      mbInformation, MB_OK, IDOK)
  else if ResultCode <> 0 then
    SuppressibleMsgBox('BugAtlas could not be configured (code ' + IntToStr(ResultCode) + '). ' +
      'Nothing that was working before was changed. Details are in ' +
      ExpandConstant('{app}\logs\lifecycle.log') + '. Fix the reported problem and run ' +
      'BugAtlas-Setup.exe again.', mbError, MB_OK, IDOK);
end;
