; Gheed's Gear installer (Inno Setup 6). Built by .github/workflows/build.yml:
;   ISCC /DAppVersion=1.2.3 installer\gheeds-gear.iss
; It installs the app for the current user (no admin needed), then puts the screen reader
; file in the Diablo IV folder, which does need admin, so Windows asks just for that step.
; Updates run this same installer silently (/SILENT /UPDATE=1); the screen reader file is
; only reinstalled when it has changed.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "Gheed's Gear"
#define AppExe "GheedsGear.exe"
#define ReaderDir "{app}\_internal\screen-reader"

[Setup]
AppId={{8C2B7A4E-5D1F-4C6B-9E3A-6F0D2B9C4A71}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=O&U Studio
AppPublisherURL=https://gheeds.framework.ou.studio
AppSupportURL=https://github.com/OU-Studio/d4-gear
DefaultDirName={localappdata}\Programs\Gheeds Gear
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=GheedsGear-Setup-{#AppVersion}
SetupIconFile=..\assets\gheeds-gear.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
; No AppMutex here: in a silent update Inno's own "app is running" check answers Cancel and
; quits without a word if the app hasn't finished closing yet. InitializeSetup waits instead.
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: desktopicon; Description: "Put a shortcut on the desktop"

[Files]
Source: "..\dist\GheedsGear\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[InstallDelete]
; Old app files from the previous version (your builds and settings are in Documents\Gheed's Gear).
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Open {#AppName} now"; Flags: nowait postinstall skipifsilent
Filename: "{app}\{#AppExe}"; Flags: nowait; Check: WizardSilent

[Code]
const
  RegKey = 'Software\GheedsGear';
  AppMutexName = 'D4GearHelper';   // internal name, kept so old and new versions see each other

var
  AboutPage: TOutputMsgWizardPage;
  DiabloPage: TInputDirWizardPage;
  SettingsPage: TOutputMsgMemoWizardPage;
  ReaderBox: TNewCheckBox;
  ReaderOutcome: String;

function IsUpdate(): Boolean;
begin
  Result := ExpandConstant('{param:UPDATE|0}') = '1';
end;

// The app quits a moment after starting an update, so give it time to close.
function WaitForAppToClose(Seconds: Integer): Boolean;
var
  Waited: Integer;
begin
  Waited := 0;
  while CheckForMutexes(AppMutexName) and (Waited < Seconds * 1000) do begin
    Sleep(250);
    Waited := Waited + 250;
  end;
  Result := not CheckForMutexes(AppMutexName);
end;

function InitializeSetup(): Boolean;
begin
  Result := True;
  if WizardSilent() then begin
    // Never give up on a silent update: if the app is still open after the wait, the
    // Restart Manager (CloseApplications) closes it before files are replaced.
    WaitForAppToClose(30);
    exit;
  end;
  while not WaitForAppToClose(2) do
    if MsgBox('Gheed''s Gear is open. Close it (Quit app in its panel), then click OK.',
              mbError, MB_OKCANCEL) <> IDOK then begin
      Result := False;
      exit;
    end;
end;

function InitializeUninstall(): Boolean;
begin
  Result := True;
  while CheckForMutexes(AppMutexName) do
    if MsgBox('Gheed''s Gear is open. Close it (Quit app in its panel), then click OK.',
              mbError, MB_OKCANCEL) <> IDOK then begin
      Result := False;
      exit;
    end;
end;

function HasGame(Folder: String): Boolean;
begin
  Result := (Folder <> '') and FileExists(AddBackslash(Folder) + 'Diablo IV.exe');
end;

function FindDiablo(): String;
var
  Folder: String;
begin
  Result := '';
  if RegQueryStringValue(HKCU, RegKey, 'DiabloPath', Folder) and DirExists(Folder) then begin
    Result := Folder;
    exit;
  end;
  if RegQueryStringValue(HKLM32, 'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Diablo IV', 'InstallLocation', Folder) and HasGame(Folder) then begin
    Result := Folder;
    exit;
  end;
  if RegQueryStringValue(HKLM64, 'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Diablo IV', 'InstallLocation', Folder) and HasGame(Folder) then begin
    Result := Folder;
    exit;
  end;
  if HasGame('C:\Program Files (x86)\Diablo IV') then Result := 'C:\Program Files (x86)\Diablo IV'
  else if HasGame('C:\Program Files\Diablo IV') then Result := 'C:\Program Files\Diablo IV'
  else if HasGame('C:\Program Files (x86)\Steam\steamapps\common\Diablo IV') then Result := 'C:\Program Files (x86)\Steam\steamapps\common\Diablo IV';
end;

procedure InitializeWizard();
begin
  AboutPage := CreateOutputMsgPage(wpWelcome,
    'How Gheed''s Gear works', 'Please read before installing.',
    'Gheed''s Gear reads items from the text Diablo IV sends to screen readers (its accessibility ' +
    'option), and looks at your screen to place its tooltips. It never reads the game''s memory, ' +
    'never presses keys or clicks for you, and never changes the game''s own files.' + #13#10#13#10 +
    'To receive that text, one small file (SAAPI64.dll) goes in your Diablo IV folder, where the ' +
    'game looks for screen readers. Diablo IV only loads it if it''s signed, so the installer signs ' +
    'it on this PC with a certificate it makes just for that.' + #13#10#13#10 +
    'Blizzard hasn''t approved this or any third-party tool. Using one is at your own risk.' + #13#10#13#10 +
    'Your builds and settings are kept in Documents\Gheed''s Gear.');

  DiabloPage := CreateInputDirPage(wpSelectDir,
    'Diablo IV folder', 'Where is Diablo IV installed?',
    'Choose the folder with "Diablo IV.exe" in it. In Battle.net: the gear icon next to Play, then ' +
    'Show in Explorer. In Steam: right-click the game, Manage, Browse local files.',
    False, '');
  DiabloPage.Add('');
  DiabloPage.Values[0] := FindDiablo();

  ReaderBox := TNewCheckBox.Create(DiabloPage);
  ReaderBox.Parent := DiabloPage.Surface;
  ReaderBox.Top := DiabloPage.Edits[0].Top + DiabloPage.Edits[0].Height + ScaleY(16);
  ReaderBox.Width := DiabloPage.SurfaceWidth;
  ReaderBox.Height := ScaleY(20);
  ReaderBox.Caption := 'Put the screen reader file in this folder (Windows will ask permission)';
  ReaderBox.Checked := True;

  SettingsPage := CreateOutputMsgMemoPage(wpInstalling,
    'Settings in Diablo IV', 'Almost done: set these in the game.',
    'Then open your inventory and hover an item: Gheed''s Gear shows what to do with it.',
    '');
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if (CurPageID = DiabloPage.ID) and ReaderBox.Checked and not HasGame(DiabloPage.Values[0]) then
    Result := MsgBox('There''s no "Diablo IV.exe" in that folder. Use it anyway?',
                     mbConfirmation, MB_YESNO) = IDYES;
end;

function ReaderHash(): String;
begin
  Result := GetSHA256OfFile(ExpandConstant('{#ReaderDir}\SAAPI64.dll'));
end;

// Signs the screen reader file and copies it into the game folder, as administrator.
function InstallReader(Folder: String; Remove: Boolean): String;
var
  Params, Outcome: String;
  ResultFile: String;
  Code: Integer;
  Lines: TArrayOfString;
begin
  ResultFile := ExpandConstant('{tmp}\reader-result.txt');
  DeleteFile(ResultFile);
  Params := '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{#ReaderDir}\install-dll.ps1') +
    '" -D4Path "' + RemoveBackslashUnlessRoot(Folder) + '" -DllPath "' + ExpandConstant('{#ReaderDir}\SAAPI64.dll') +
    '" -Result "' + ResultFile + '"';
  if Remove then Params := Params + ' -Remove';
  if not ShellExec('runas', 'powershell.exe', Params, '', SW_HIDE, ewWaitUntilTerminated, Code) then begin
    Result := 'Windows didn''t give permission, so the screen reader file wasn''t installed. ' +
      'Open the app later and use Setup, Install or repair.';
    exit;
  end;
  if LoadStringsFromFile(ResultFile, Lines) and (GetArrayLength(Lines) > 0) then Outcome := Trim(Lines[0])
  else Outcome := 'ERROR: no answer from the install step';
  if Outcome = 'OK' then Result := ''
  else Result := Outcome;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Folder, Known, Problem: String;
  Wanted: Boolean;
begin
  if CurStep <> ssPostInstall then exit;
  Folder := RemoveBackslashUnlessRoot(DiabloPage.Values[0]);
  if Folder <> '' then RegWriteStringValue(HKCU, RegKey, 'DiabloPath', Folder);
  // A normal install does what the checkbox says; an update only when the file changed.
  if WizardSilent() then begin
    Wanted := HasGame(Folder) and (not RegQueryStringValue(HKCU, RegKey, 'ReaderHash', Known) or (Known <> ReaderHash()));
    if Known = '' then Wanted := False;   // never set up before: leave it to Setup in the app
  end else
    Wanted := ReaderBox.Checked and (Folder <> '');
  ReaderOutcome := '';
  if Wanted then begin
    Problem := InstallReader(Folder, False);
    if Problem = '' then begin
      RegWriteStringValue(HKCU, RegKey, 'ReaderHash', ReaderHash());
      ReaderOutcome := 'The screen reader file is in ' + Folder + '.';
    end else
      ReaderOutcome := 'The screen reader file wasn''t installed: ' + Problem;
  end;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = SettingsPage.ID then
    SettingsPage.RichEditViewer.Lines.Text :=
      ReaderOutcome + #13#10#13#10 +
      'Options > Accessibility' + #13#10 +
      '   - Use Screen Reader: ON' + #13#10 +
      '   - 3rd Party Screen Reader: ON (the voice goes quiet once the file is in place)' + #13#10#13#10 +
      'Options > Graphics' + #13#10 +
      '   - Display Mode: Windowed (the app can''t draw over Fullscreen)' + #13#10 +
      '   - HDR: off' + #13#10 +
      '   - Font Scale: Small or Medium' + #13#10#13#10 +
      'Language: English' + #13#10#13#10 +
      'Keys: F6 shows or hides the build panel.' + #13#10 +
      'If items still aren''t read, open the app''s Setup button for a live check.';
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := IsUpdate() and ((PageID = AboutPage.ID) or (PageID = DiabloPage.ID) or (PageID = SettingsPage.ID));
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Folder: String;
  Code: Integer;
begin
  if CurUninstallStep = usUninstall then begin
    if RegQueryStringValue(HKCU, RegKey, 'DiabloPath', Folder) and FileExists(AddBackslash(Folder) + 'SAAPI64.dll') then
      if MsgBox('Also remove the screen reader file (SAAPI64.dll) from your Diablo IV folder?',
                mbConfirmation, MB_YESNO) = IDYES then
        ShellExec('runas', 'powershell.exe',
          '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{#ReaderDir}\install-dll.ps1') +
          '" -D4Path "' + Folder + '" -Remove', '', SW_HIDE, ewWaitUntilTerminated, Code);
  end;
  if CurUninstallStep = usPostUninstall then
    RegDeleteKeyIncludingSubkeys(HKCU, RegKey);
end;
