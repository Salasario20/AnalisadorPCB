; Executável pequeno que chama o Python embutido, sem console.
Unicode true
Name "Analisador de PCB"
OutFile "${PALCO}/Analisador de PCB.exe"
Icon "${FONTE}/analisador/web/icone.ico"
RequestExecutionLevel user
SilentInstall silent
AutoCloseWindow true
!include "FileFunc.nsh"
Section
  ${GetParameters} $R0
  SetOutPath "$EXEDIR\app"
  Exec '"$EXEDIR\runtime\pythonw.exe" -I -X utf8 "$EXEDIR\app\main.py" $R0'
SectionEnd
