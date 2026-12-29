# PCB Analyzer

*[Português](README.md) · [English](README.en.md)*

**Fehler auf der Leiterplatte finden, bevor sie in die Fertigung geht.**

**[Für Windows herunterladen](https://github.com/Salasario20/AnalisadorPCB/releases/latest)** · [Handbuch (PDF)](docs/PCB%20Analyzer%20-%20Handbuch%20%28Deutsch%29.pdf)

Der DRC meldet keinen Fehler. Die Leiterplatte kommt an, alles wird bestückt, und dann startet sie von selbst neu, wird heiß oder verliert die Verbindung.

Der Grund: Der DRC prüft, ob sich die Leiterplatte *fertigen lässt*, also Abstände, Bohrungen und fehlende Verbindungen. Er meldet nicht, dass ein Kondensator zu weit vom IC entfernt ist, dass das USB-Signal eine Lücke in der GND-Fläche kreuzt oder dass der Spannungsregler zu heiß wird. Solche Fehler zeigen sich meist erst am Labortisch, wenn die Korrektur schon eine neue Bestellung und Wochen Wartezeit bedeutet.

Von Hand lässt sich das alles prüfen. Dafür muss man jedes Datenblatt öffnen, den Strom jedes Netzes addieren, Leiterbahn für Leiterbahn messen, Temperatur und Impedanz in getrennten Werkzeugen berechnen und danach den Bericht schreiben. Bei knapper Zeit fällt diese Prüfung als Erstes weg.

**PCB Analyzer übernimmt diese Prüfung direkt aus der Leiterplattendatei.** Das Programm zeigt auf der 3D-Leiterplatte, wo ein Problem liegt, warum es eines ist und wie man es behebt. Am Ende steht ein technischer Bericht als PDF für Kunden oder Vorgesetzte.

![Ergebnis der Analyse auf Deutsch](docs/img/39-idioma-de.jpg)

> **Der Entwurf wird nie geändert.** Die Datei wird nur zum Lesen geöffnet. Weder das Programm noch die KI greift in die Leiterplatte ein: Sie zeigen die Stelle, die Korrektur machen Sie.

## Ein echtes Beispiel

Eine reale Leiterplatte, eine CAN-USB-Schnittstelle mit 41 Bauteilen. Der Kondensator C4 ist im Schaltplan, liegt am richtigen Netz und scheint nah am U2 zu sein. Entlang des Kupfers sind es jedoch **11,2 mm Leiterbahn** bis zum Versorgungspin, empfohlen sind höchstens 5 mm. Der DRC meldet das nicht, denn die Verbindung ist vorhanden.

![Zu korrigierender Punkt: Die Leiterbahn zwischen Pin 3 von U2 und C4 ist hervorgehoben](docs/figuras/de-item.jpg)

Das Programm hat den Weg gemessen, die Leiterbahn hervorgehoben und die Auswirkung und die Korrektur erklärt.

## Was sich bei der Arbeit ändert

| Was man wissen muss | Von Hand | Mit PCB Analyzer |
|---|---|---|
| Wie viel Strom jede Versorgung liefert | Datenblätter öffnen und IC für IC addieren | Addiert den Höchstwert der Bauteile und verfolgt die Regler bis zum Eingang |
| Ob der Kondensator nah am Pin liegt | Jede Leiterbahn im Editor messen | Misst entlang des Kupfers, für jedes IC |
| Ob der Rückweg über GND durchgängig ist | Lagen wechseln und nach Lücken suchen | Zeigt den genauen Abschnitt ohne GND |
| Wo ein Bauteil des Schaltplans auf der Leiterplatte liegt | Zwischen zwei Fenstern wechseln und suchen | Ein Klick zeigt es auf beiden Seiten |
| Ob ein Bauteil heiß wird | Einzeln berechnen oder simulieren | Wärmekarte der ganzen Leiterplatte |
| Ob die Leiterbahn den Strom trägt | Engste Stelle suchen und nachrechnen | Findet die engste Stelle und vergleicht sie mit dem Strom des Netzes |
| Impedanz und Spannungsabfall | Leiterbahn für Leiterbahn berechnen | Karten mit dem Wert jedes Abschnitts |
| Das Dokument zur Übergabe | Schreiben und Bilder vorbereiten | PDF mit Befund, Karten, Begründungen und Prüfplan |

## So funktioniert es

1. **Leiterplatte öffnen.** KiCad, Altium, Eagle, Fusion, ODB++ oder IPC-2581.
2. **Analyse abwarten.** Das Programm misst und berechnet. Danach untersucht Claude mit Ihrem eigenen Konto die Schaltung, liest Datenblätter und schließt jeden Punkt ab.
3. **Korrekturen ansehen.** Ein Klick auf einen Punkt führt die Kamera an die Stelle. Der Schaltplan daneben zeigt dasselbe Element.
4. **Bericht ausstellen.** Ein formales PDF mit Befund, Karten, Begründungen und Prüfplan.

**Die Berechnung hängt nicht von der Meinung der KI ab.** Abstand, Strom, Temperatur und Impedanz stammen aus der Geometrie der Datei. Wird ein Grenzwert aus Norm oder Datenblatt überschritten, bleibt der Punkt zu korrigieren, auch wenn Claude anderer Meinung ist.

## Schaltplan neben der Leiterplatte

Der Schaltplan öffnet sich neben der 3D-Ansicht. Ein Klick auf ein Bauteil oder eine Leitung hebt dasselbe Element auf der anderen Seite hervor. Das funktioniert mit Schaltplänen aus KiCad, Altium und Eagle, auch mit mehreren Blättern.

![Schaltplan links, 3D-Leiterplatte rechts, mit U2, C4 und ihrer Verbindung hervorgehoben](docs/figuras/de-esquema.jpg)

## Die Karten

| Wärmekarte | Stromschleifen |
|---|---|
| ![Wärmekarte](docs/figuras/de-calor.jpg) | ![Stromschleife: Hinweg in Orange, Rückweg in Blau](docs/figuras/de-laco.jpg) |

Dazu kommen Karten für Impedanz und Spannungsabfall.

## Voraussetzungen

| | |
|---|---|
| **System** | Windows 10 und 11, 64 Bit. Unter Linux aus dem Quellcode |
| **Voraussetzung** | Ein Claude-Konto mit Claude Code (kostenpflichtiger Tarif oder API) |
| **Öffnet** | KiCad, Altium, Eagle, Fusion, ODB++ und IPC-2581. Allegro, PADS, P-CAD und CADSTAR mit installiertem KiCad 10 |
| **Sprachen** | Portugiesisch, Englisch und Deutsch: Oberfläche, Bericht, Handbuch und Installationsprogramm |
| **Stand** | Version 0.10.1, in Entwicklung ([Verlauf](CHANGELOG.md), auf Portugiesisch). In einem realen Projekt eingesetzt und mit 193 öffentlichen Dateien getestet |
| **Lizenz** | [GPL-3.0 oder neuer](LICENSE) |

> Die Claude zugeschriebenen Texte in den Bildern sind **von Hand geschriebene Beispielantworten** ([tools/exemplo](tools/exemplo)). Messwerte, 3D-Ansicht, Karten und PDF berechnet das Programm.

## Installieren

1. `AnalisadorPCB-Setup-X.Y.Z.zip` aus der [neuesten Version](https://github.com/Salasario20/AnalisadorPCB/releases/latest) herunterladen und entpacken.
2. Das Installationsprogramm starten. Es enthält alles, auch Python, und benötigt keine Administratorrechte. Die Sprache richtet sich nach Windows.
3. Beim ersten Start das Claude-Konto verbinden. Das Programm führt durch diesen Schritt.

Das Installationsprogramm ist nicht digital signiert. Falls Windows vor einem unbekannten Herausgeber warnt: **Weitere Informationen** und dann **Trotzdem ausführen** wählen.

Fehler gefunden? [Meldung eröffnen](https://github.com/Salasario20/AnalisadorPCB/issues).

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
