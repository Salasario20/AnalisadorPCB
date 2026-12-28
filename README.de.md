# PCB Analyzer

*[Português](README.md) · [English](README.en.md)*

Ein Windows-Programm, das eine Leiterplattendatei öffnet, in 3D zeigt, das Layout vermisst, Stromaufnahme, Wärme, Stromschleifen, Impedanz und Spannungsabfall berechnet, jeden Punkt mit dem eigenen Claude-Konto des Benutzers abschließt und einen technischen Bericht als PDF ausstellt.

**Die Leiterplattendatei wird nur zum Lesen geöffnet. Weder das Programm noch die KI ändert den Entwurf.**

![Ergebnis der Analyse auf Deutsch](docs/img/39-idioma-de.jpg)

| | |
|---|---|
| **Version** | 0.9.4 ([Verlauf](CHANGELOG.md), auf Portugiesisch) |
| **Sprachen** | Portugiesisch, Englisch und Deutsch: Oberfläche, Bericht, Handbuch und Installationsprogramm |
| **Öffnet** | KiCad, Altium, Eagle, Fusion, ODB++ und IPC-2581. Allegro, PADS, P-CAD und CADSTAR mit installiertem KiCad 10 |
| **System** | Windows 10 und 11, 64 Bit. Unter Linux aus dem Quellcode |
| **Voraussetzung** | Ein Claude-Konto mit Claude Code (kostenpflichtiger Tarif oder API) |
| **Lizenz** | [GPL-3.0 oder neuer](LICENSE) |

> Die Claude zugeschriebenen Texte in den Bildern sind **von Hand geschriebene Beispielantworten** ([tools/exemplo](tools/exemplo)). Messwerte, 3D-Ansicht, Karten und PDF berechnet das Programm.

## Aus dem Quellcode starten

Benötigt Python 3.10 oder neuer und [Rust](https://rustup.rs).

```bash
git clone https://github.com/Salasario20/AnalisadorPCB.git
cd AnalisadorPCB
pip install -r requirements.txt
python tools/compilar_nucleo.py
python main.py testes/Sniffer-CAN.kicad_pcb
```

## Dokumentation

- [Handbuch auf Deutsch (PDF)](docs/PCB%20Analyzer%20-%20Handbuch%20%28Deutsch%29.pdf)
- Die technische Dokumentation liegt auf Portugiesisch vor: [Inhaltsverzeichnis](docs/README.md)

## Grenzen

Das Programm ersetzt weder den DRC noch die Messung am Prototyp oder Zertifizierungsprüfungen. Die Analyse von Claude kann Fehler enthalten: Die verantwortliche Person muss die Begründungen vor der Unterschrift lesen.

## Lizenz

Copyright (C) 2026 Salasario20. Freie Software unter der [GPL-3.0 oder neuer](LICENSE), ohne Gewährleistung. Teile von Dritten behalten ihre Lizenzen: [AVISOS-DE-TERCEIROS.md](AVISOS-DE-TERCEIROS.md). Dieses Projekt steht in keiner Verbindung zu Anthropic.
