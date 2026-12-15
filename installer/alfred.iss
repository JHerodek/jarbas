; Instalador do Alfred para Windows (F7-T12). Por usuário, sem administrador.
; Gerado pelo CI (.github/workflows/release.yml) a partir da pasta "stage" montada por montar.ps1.
; Uso local: iscc /DAppVersion=0.1.0 installer\alfred.iss (depois de installer\montar.ps1).

#ifndef AppVersion
  #define AppVersion "0.0.0-dev"
#endif

[Setup]
AppId={{6F1B0C2E-4A7D-4E8B-9C3F-2D5A7B9E1F40}
AppName=Alfred
AppVersion={#AppVersion}
AppPublisher=JHerodek
DefaultDirName={localappdata}\Programs\Alfred
DefaultGroupName=Alfred
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=Alfred-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName=Alfred

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Files]
Source: "..\stage\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
; Os atalhos abrem o aplicativo (o install.ps1 também os cria, apontando para o mesmo Alfred.exe).
Name: "{autoprograms}\Alfred"; Filename: "{app}\desktop\Alfred.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\Alfred"; Filename: "{app}\desktop\Alfred.exe"; WorkingDir: "{app}"
; Atalho de desinstalação no Menu Iniciar: abre o mesmo desinstalador de Configurações > Aplicativos.
Name: "{autoprograms}\Desinstalar o Alfred"; Filename: "{uninstallexe}"

[Registry]
; Iniciar com o Windows já na instalação (sobe direto na bandeja, sem janela). É a mesma entrada que o
; menu da bandeja liga e desliga; o desinstalador a remove.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "Alfred"; ValueType: string; ValueData: """{app}\desktop\Alfred.exe"" --minimizado"; Flags: uninsdeletevalue

[Run]
Filename: "{app}\desktop\Alfred.exe"; Description: "Abrir o Alfred"; Flags: postinstall nowait skipifsilent

[UninstallDelete]
; A pasta inteira: o install.ps1 cria arquivos que o Inno não conhece (ambiente Python, cache, ponte).
Type: filesandordirs; Name: "{app}"
; Log da instalação e a ponte do WhatsApp que o install.ps1 copia para a pasta do OpenJarvis.
Type: filesandordirs; Name: "{localappdata}\Alfred"
Type: filesandordirs; Name: "{%USERPROFILE}\.openjarvis\whatsapp_baileys_bridge"
Type: filesandordirs; Name: "{app}\.venv"
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\cache-uv"
Type: filesandordirs; Name: "{app}\frontend\node_modules"

[Code]
// Fecha o Alfred (aplicativo, servidor e filhos) antes de instalar por cima ou desinstalar.
procedure FecharAlfred;
var
  Codigo: Integer;
begin
  Exec('taskkill.exe', '/IM Alfred.exe /T /F', '', SW_HIDE, ewWaitUntilTerminated, Codigo);
end;

// Caminho do desinstalador da instalação anterior (a chave é a do AppId acima, por usuário).
function InstalacaoAnterior(var Desinstalador: String): Boolean;
begin
  Result := RegQueryStringValue(HKCU,
    'Software\Microsoft\Windows\CurrentVersion\Uninstall\{6F1B0C2E-4A7D-4E8B-9C3F-2D5A7B9E1F40}_is1',
    'UninstallString', Desinstalador);
end;

// Se o Alfred já está instalado, deixa escolher entre atualizar e desinstalar.
// A instalação silenciosa (/SILENT, /VERYSILENT) não pergunta e atualiza.
function InitializeSetup: Boolean;
var
  Desinstalador: String;
  Codigo: Integer;
begin
  Result := True;
  FecharAlfred;
  if (not WizardSilent) and InstalacaoAnterior(Desinstalador) then
  begin
    case SuppressibleMsgBox(
        'O Alfred já está instalado neste computador.' + #13#10 + #13#10 +
        'Sim: atualizar (instalar por cima, mantendo seus dados)' + #13#10 +
        'Não: desinstalar o Alfred' + #13#10 +
        'Cancelar: sair sem mudar nada',
        mbConfirmation, MB_YESNOCANCEL, IDYES) of
      IDNO:
        begin
          Exec(RemoveQuotes(Desinstalador), '', '', SW_SHOW, ewNoWait, Codigo);
          Result := False;
        end;
      IDCANCEL:
        Result := False;
    end;
  end;
end;

function InitializeUninstall: Boolean;
begin
  FecharAlfred;
  Result := True;
end;

// Roda o passo final (install.ps1) numa janela visível e avisa se ele falhar, com o caminho do log.
// SuppressibleMsgBox (e não MsgBox): com /SUPPRESSMSGBOXES o aviso não aparece e a instalação silenciosa termina.
procedure CurStepChanged(CurStep: TSetupStep);
var
  CodigoSaida: Integer;
  Parametros: String;
  CaminhoLog: String;
begin
  if CurStep = ssPostInstall then
  begin
    Parametros := '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}') + '\scripts\instalar-embutido.ps1" -Pasta "' + ExpandConstant('{app}') + '"';
    if WizardSilent then Parametros := Parametros + ' -Silencioso';
    CaminhoLog := ExpandConstant('{localappdata}\Alfred\instalacao.log');
    if not Exec('powershell.exe', Parametros, '', SW_SHOW, ewWaitUntilTerminated, CodigoSaida) then
      SuppressibleMsgBox('Não consegui iniciar a instalação das dependências do Alfred.', mbError, MB_OK, IDOK)
    else if CodigoSaida <> 0 then
      SuppressibleMsgBox('A instalação das dependências do Alfred não terminou (código ' + IntToStr(CodigoSaida) + ').' + #13#10 + 'Veja o log em:' + #13#10 + CaminhoLog, mbError, MB_OK, IDOK);
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Dados: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    { Atalhos criados pelo install.ps1 (o Inno não conhece esses arquivos). }
    DeleteFile(ExpandConstant('{userprograms}\Alfred.lnk'));
    DeleteFile(ExpandConstant('{userdesktop}\Alfred.lnk'));
    { Dados do usuário: só apaga com confirmação. }
    Dados := ExpandConstant('{userappdata}\Alfred');
    if DirExists(Dados) then
      { Desinstalação silenciosa (/SUPPRESSMSGBOXES) não pergunta e mantém os dados (IDNO). }
      if SuppressibleMsgBox('Apagar também os dados do Alfred (banco, perfil do navegador e sessão do WhatsApp) em' + #13#10 + Dados + '?', mbConfirmation, MB_YESNO, IDNO) = IDYES then
        DelTree(Dados, True, True, True);
  end;
end;
