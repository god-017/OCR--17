; Inno Setup Script for OpenNotebook AI
; Standalone Windows Installer: OpenNotebookAI_Setup.exe
; Bundles: Frontend, Backend, Python Runtime, Ollama Runtime, Llama 3.2 3B, all-minilm, Tesseract OCR

#define MyAppName "OpenNotebook AI"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "OpenNotebook AI Team"
#define MyAppURL "https://github.com/opennotebook-ai"
#define MyAppExeName "OpenNotebookAI.exe"

[Setup]
; Basic Application Info
AppId={{5E79F32B-981D-4C67-B9B2-378E29CF95B1}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}

; Destination Directories
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

; Output Settings
OutputDir=D:\ocrllm\FINAL_RELEASE
OutputBaseFilename=OpenNotebookAI_Setup
SetupIconFile=D:\ocrllm\app_icon.ico
UninstallDisplayIcon={app}\app_icon.ico

; Compression Settings (LZMA2 provides optimal compression for 1.9GB AI model weights)
Compression=lzma2/fast
SolidCompression=yes

; Visual & UI Customization
WizardStyle=modern
WizardSizePercent=100
LicenseFile=D:\ocrllm\LICENSES\LICENSE_OPENNOTEBOOK_AI.txt
ArchitecturesInstallIn64BitMode=x64
ArchitecturesAllowed=x64

; Version Information in Executable Properties
VersionInfoVersion={#MyAppVersion}
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppName} Setup
VersionInfoCopyright=Copyright (C) 2026 {#MyAppPublisher}
VersionInfoProductName={#MyAppName}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkedonce

[Files]
; 1. Application Binary & Internal Runtime
Source: "D:\ocrllm\installer_staging\app\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

; 2. Bundled Ollama Windows Runtime
Source: "D:\ocrllm\installer_staging\runtime\ollama\*"; DestDir: "{app}\runtime\ollama"; Flags: ignoreversion recursesubdirs createallsubdirs

; 3. Bundled Tesseract OCR Engine & Language Data
Source: "D:\ocrllm\installer_staging\runtime\tesseract\*"; DestDir: "{app}\runtime\tesseract"; Flags: ignoreversion recursesubdirs createallsubdirs

; 4. Bundled AI Model Weights & Manifests (Llama 3.2 3B + all-minilm)
Source: "D:\ocrllm\installer_staging\models\*"; DestDir: "{app}\models"; Flags: ignoreversion recursesubdirs createallsubdirs

; 5. Complete Component Licenses
Source: "D:\ocrllm\installer_staging\LICENSES\*"; DestDir: "{app}\LICENSES"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\app_icon.ico"; Comment: "Privacy-First Document Intelligence"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"; IconFilename: "{app}\app_icon.ico"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\app_icon.ico"; Tasks: desktopicon; Comment: "Privacy-First Document Intelligence"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Clean up runtime logs and temporary directories on uninstall, but preserve user data
Type: filesandordirs; Name: "{app}\runtime\ollama\*.log"

[Code]
// Custom Pascal Script to handle process termination during install/uninstall
function InitializeSetup(): Boolean;
begin
  Result := True;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  ErrorCode: Integer;
begin
  if CurUninstallStep = usUninstall then
  begin
    // Safely stop background Ollama or OpenNotebook processes before uninstalling files
    Exec('taskkill.exe', '/f /im OpenNotebookAI.exe', '', SW_HIDE, ewWaitUntilTerminated, ErrorCode);
    Exec('taskkill.exe', '/f /im ollama.exe', '', SW_HIDE, ewWaitUntilTerminated, ErrorCode);
  end;
end;
