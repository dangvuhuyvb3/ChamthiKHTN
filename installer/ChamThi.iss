; Script Inno Setup 6 tạo file cài đặt ChamThi-Setup.exe cho Windows 64-bit
; Có thể chạy tự động trên GitHub Actions (.github/workflows/exe.yml) hoặc cục bộ qua build_setup.bat

#define MyAppName "Chấm thi trắc nghiệm"
#define MyAppVersion "1.0"
#define MyAppPublisher "ChamThi"
#define MyAppExeName "ChamThi.exe"

[Setup]
AppId={{8E3C2F71-9D4A-4B61-A5E8-2190B7C4D302}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\ChamThi
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=ChamThi-Setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Messages]
SetupWindowTitle=Cài đặt - %1
WelcomeLabel1=Chào mừng đến với trình cài đặt [name]
WelcomeLabel2=Trình cài đặt sẽ cài đặt [name/ver] lên máy tính này.%n%nDữ liệu đợt chấm (đáp án, kết quả) được lưu an toàn tại thư mục ChamThi trong hồ sơ người dùng và không bị mất khi cập nhật hay gỡ cài đặt.
SelectDirLabel3=Trình cài đặt sẽ cài [name] vào thư mục sau:
SelectTasksLabel2=Chọn các tùy chọn bổ sung khi cài đặt [name], sau đó nhấn Next:
ReadyLabel1=Trình cài đặt đã sẵn sàng cài đặt [name] lên máy tính của bạn.
FinishedHeadingLabel=Hoàn tất cài đặt [name]
FinishedLabelNoIcons=Đã cài đặt xong [name] trên máy tính của bạn.
FinishedLabel=Đã cài đặt xong [name]. Bạn có thể mở phần mềm từ biểu tượng ngoài màn hình Desktop hoặc Start Menu.
ButtonNext=Tiếp tục >
ButtonBack=< Quay lại
ButtonInstall=Cài đặt
ButtonFinish=Hoàn tất
ButtonCancel=Hủy

[Tasks]
Name: "desktopicon"; Description: "Tạo biểu tượng ngoài màn hình Desktop"; GroupDescription: "Tùy chọn bổ sung:"

[Files]
Source: "..\dist\ChamThi\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autoprograms}\{#MyAppName}\Gỡ cài đặt {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Mở {#MyAppName} ngay bây giờ"; Flags: nowait postinstall skipifsilent
