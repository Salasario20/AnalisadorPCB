Unicode true
!include "MUI2.nsh"
!define NOME "Analisador de PCB"
!define CHAVE "Software\Microsoft\Windows\CurrentVersion\Uninstall\AnalisadorPCB"
Name "${NOME}"
OutFile "${SAIDA}\AnalisadorPCB-Setup-${VERSAO}.exe"
InstallDir "$LOCALAPPDATA\Programs\AnalisadorPCB"
RequestExecutionLevel user
SetCompressor /SOLID lzma
SetCompressorDictSize 64
VIProductVersion "${VERSAO}.0"
VIAddVersionKey "ProductName" "${NOME}"
VIAddVersionKey "FileDescription" "Instalador do ${NOME}"
VIAddVersionKey "FileVersion" "${VERSAO}"
VIAddVersionKey "LegalCopyright" "Salasario20"
!define MUI_ICON "${FONTE}/analisador/web/icone.ico"
!define MUI_UNICON "${FONTE}/analisador/web/icone.ico"
!define MUI_WELCOMEPAGE_TEXT "$(BEMVINDO)"
!define MUI_FINISHPAGE_RUN "$INSTDIR\Analisador de PCB.exe"
!define MUI_FINISHPAGE_RUN_TEXT "$(ABRIR)"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
; o primeiro vale quando o idioma do Windows não é nenhum dos três
!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "PortugueseBR"
!insertmacro MUI_LANGUAGE "Portuguese"
!insertmacro MUI_LANGUAGE "German"
!macro TEXTO nome en pt de
  LangString ${nome} ${LANG_ENGLISH} "${en}"
  LangString ${nome} ${LANG_PORTUGUESEBR} "${pt}"
  LangString ${nome} ${LANG_PORTUGUESE} "${pt}"
  LangString ${nome} ${LANG_GERMAN} "${de}"
!macroend
!insertmacro TEXTO BEMVINDO "This program opens the board file, shows it in 3D, verifies the design and issues a technical report in PDF.$\r$\n$\r$\nThe board file is opened read-only and is never changed.$\r$\n$\r$\nAdministrator rights are not required." "Este programa abre o arquivo da placa, mostra em 3D, verifica o projeto e emite um relatório técnico em PDF.$\r$\n$\r$\nO arquivo da placa é aberto somente para leitura e nunca é alterado.$\r$\n$\r$\nNão é necessário ser administrador." "Dieses Programm öffnet die Leiterplattendatei, zeigt sie in 3D, prüft den Entwurf und stellt einen technischen Bericht als PDF aus.$\r$\n$\r$\nDie Leiterplattendatei wird nur zum Lesen geöffnet und nie verändert.$\r$\n$\r$\nAdministratorrechte sind nicht erforderlich."
!insertmacro TEXTO ABRIR "Open ${NOME}" "Abrir o ${NOME}" "${NOME} öffnen"
!insertmacro TEXTO PROGRAMA "Program" "Programa" "Programm"
!insertmacro TEXTO ATALHO "Desktop shortcut" "Atalho na área de trabalho" "Desktopverknüpfung"
!insertmacro TEXTO MANUAL "Manual (English).pdf" "Manual.pdf" "Handbuch (Deutsch).pdf"

Section "$(PROGRAMA)" S1
  SectionIn RO
  SetOutPath "$INSTDIR"
  RMDir /r "$INSTDIR\app"
  RMDir /r "$INSTDIR\runtime"
  File /r "${PALCO}/app"
  File /r "${RUNTIME}"
  File "${PALCO}/Analisador de PCB.exe"
  File "${PALCO}/Manual.pdf"
  File "${PALCO}/Manual (English).pdf"
  File "${PALCO}/Handbuch (Deutsch).pdf"
  CreateDirectory "$SMPROGRAMS\${NOME}"
  CreateShortcut "$SMPROGRAMS\${NOME}\${NOME}.lnk" "$INSTDIR\Analisador de PCB.exe"
  CreateShortcut "$SMPROGRAMS\${NOME}\Manual.lnk" "$INSTDIR\$(MANUAL)"
  WriteUninstaller "$INSTDIR\Desinstalar.exe"
  WriteRegStr HKCU "${CHAVE}" "DisplayName" "${NOME}"
  WriteRegStr HKCU "${CHAVE}" "DisplayVersion" "${VERSAO}"
  WriteRegStr HKCU "${CHAVE}" "DisplayIcon" "$INSTDIR\Analisador de PCB.exe"
  WriteRegStr HKCU "${CHAVE}" "UninstallString" '"$INSTDIR\Desinstalar.exe"'
  WriteRegDWORD HKCU "${CHAVE}" "NoModify" 1
  WriteRegDWORD HKCU "${CHAVE}" "NoRepair" 1
SectionEnd
Section "$(ATALHO)" S2
  CreateShortcut "$DESKTOP\${NOME}.lnk" "$INSTDIR\Analisador de PCB.exe"
SectionEnd

Section "Uninstall"
  RMDir /r "$INSTDIR\app"
  RMDir /r "$INSTDIR\runtime"
  Delete "$INSTDIR\Analisador de PCB.exe"
  Delete "$INSTDIR\Manual.pdf"
  Delete "$INSTDIR\Manual (English).pdf"
  Delete "$INSTDIR\Handbuch (Deutsch).pdf"
  Delete "$INSTDIR\Desinstalar.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\${NOME}\${NOME}.lnk"
  Delete "$SMPROGRAMS\${NOME}\Manual.lnk"
  RMDir "$SMPROGRAMS\${NOME}"
  Delete "$DESKTOP\${NOME}.lnk"
  DeleteRegKey HKCU "${CHAVE}"
SectionEnd
