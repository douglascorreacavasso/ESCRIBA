#define MyAppName "ESCRIBA"
#define MyAppVersion "2.4.13"
#define MyAppPublisher "Douglas Corrêa Cavasso"
[Setup]
AppId={{DD7F92D2-E375-482A-9B3D-085AC93AA2B7}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL=https://github.com/douglascorreacavasso/ESCRIBA
DefaultDirName={localappdata}\Programs\ESCRIBA
DefaultGroupName=ESCRIBA
DisableProgramGroupPage=yes
UsePreviousAppDir=yes
UsePreviousTasks=yes
AppMutex=ESCRIBA.Desktop.Main
VersionInfoVersion=2.4.13.0
VersionInfoDescription=Instalador ESCRIBA
VersionInfoCompany=Douglas Corrêa Cavasso
OutputDir=..\dist\installer
OutputBaseFilename=ESCRIBA-Setup-Windows-x64
SetupIconFile=escriba.ico
UninstallDisplayIcon={app}\ESCRIBA.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no
SetupLogging=yes
[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"
[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Atalhos:"
[Files]
#include "arquivos_incrementais.iss"
[Icons]
Name: "{autoprograms}\ESCRIBA"; Filename: "{app}\ESCRIBA.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\ESCRIBA"; Filename: "{app}\ESCRIBA.exe"; WorkingDir: "{app}"; Tasks: desktopicon
[Run]
Filename: "{app}\ESCRIBA.exe"; Description: "Abrir ESCRIBA"; Flags: nowait postinstall skipifsilent

[Code]
var
  VersaoAnterior: String;
  PastaAnterior: String;
  Modo: String;
  ContagemCopiados: Integer;
  ContagemIguais: Integer;
  Verificados: TStringList;

function InitializeSetup(): Boolean;
var
  Chave: String;
  Versao: Cardinal;
  Atual: Cardinal;
  P: Integer;
  S: String;
begin
  Result := True;
  Modo := 'Instalacao nova';
  Chave := 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{DD7F92D2-E375-482A-9B3D-085AC93AA2B7}_is1';
  if RegQueryStringValue(HKCU, Chave, 'DisplayVersion', VersaoAnterior) then begin
    RegQueryStringValue(HKCU, Chave, 'InstallLocation', PastaAnterior);
    if (PastaAnterior <> '') and FileExists(AddBackslash(PastaAnterior) + 'ESCRIBA.exe') then begin
      if VersaoAnterior = '{#MyAppVersion}' then
        Modo := 'Verificacao e reparo da versao atual'
      else
        Modo := 'Atualizacao da versao ' + VersaoAnterior;
      S := VersaoAnterior;
      P := Pos('.', S);
      if P > 0 then begin
        Versao := StrToIntDef(Copy(S, 1, P-1),0)*10000;
        Delete(S,1,P);
        P := Pos('.',S);
        if P > 0 then begin
          Versao := Versao + StrToIntDef(Copy(S,1,P-1),0)*100;
          Delete(S,1,P);
          Versao := Versao + StrToIntDef(S,0);
          Atual := 20413;
          if Versao > Atual then begin
            MsgBox('Uma versao mais recente do ESCRIBA ja esta instalada. A instalacao antiga foi bloqueada para preservar o programa e os dados.',mbInformation,MB_OK);
            Result := False;
          end;
        end;
      end;
    end;
  end;
  Log('Modo ESCRIBA: '+Modo);
end;

procedure InitializeWizard();
begin
  if (PastaAnterior <> '') and FileExists(AddBackslash(PastaAnterior) + 'ESCRIBA.exe') then
    WizardForm.DirEdit.Text := PastaAnterior;
  Verificados := TStringList.Create;
  Verificados.CaseSensitive := False;
  WizardForm.WelcomeLabel2.Caption := Modo + #13#10#13#10 +
    'O instalador verifica o SHA-256 dos arquivos existentes e copia somente arquivos novos ou diferentes. O acervo e os dados de investigacao permanecem na pasta do usuario.';
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := (PageID = wpSelectDir) and (PastaAnterior <> '') and
    FileExists(AddBackslash(PastaAnterior) + 'ESCRIBA.exe');
end;

function PrecisaCopiar(Destino, Esperado, Tipo: String): Boolean;
var
  F, H, Linha: String;
  Indice: Integer;
begin
  F := ExpandConstant(Destino);
  Result := True;
  { Não alterar acervos personalizados, apenas a base oficial dedicada. }
  if FileExists(F) then begin
    try
      H := GetSHA256OfFile(F);
      Result := CompareText(H, Esperado) <> 0;
    except
      Log('Nao foi possivel verificar: '+F);
    end;
  end;
  if Verificados <> nil then begin
    Indice := Verificados.IndexOf(F);
    if Indice < 0 then begin
      Verificados.Add(F);
      if Result then begin
        ContagemCopiados := ContagemCopiados + 1;
        Log('ESCRIBA COPIAR: '+F);
      end else begin
        ContagemIguais := ContagemIguais + 1;
        Log('ESCRIBA IGUAL: '+F);
      end;
    end;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Pasta, Resumo: String;
begin
  if CurStep = ssDone then begin
    Pasta := ExpandConstant('{localappdata}\ESCRIBA\logs');
    ForceDirectories(Pasta);
    Resumo := 'versao={#MyAppVersion}' + #13#10 + 'modo='+Modo+#13#10+
      'arquivos_a_copiar='+IntToStr(ContagemCopiados)+#13#10+
      'arquivos_iguais='+IntToStr(ContagemIguais)+#13#10;
    SaveStringToFile(AddBackslash(Pasta)+'instalacao-2.4.13.txt',Resumo,False);
    Log(Resumo);
  end;
end;

procedure DeinitializeSetup();
begin
  if Verificados <> nil then Verificados.Free;
end;
