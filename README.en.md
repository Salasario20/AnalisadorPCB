# PCB Analyzer

*[Português](README.md) · [Deutsch](README.de.md)*

**Find the mistakes on your board before you send it to the fab.**

**[Download for Windows](https://github.com/Salasario20/AnalisadorPCB/releases/latest)** · [User manual (PDF)](docs/PCB%20Analyzer%20-%20Manual%20%28English%29.pdf)

The DRC came back clean. The board arrives, you solder everything, and it resets on its own, runs hot or drops the connection.

That happens because the DRC checks whether the board *can be manufactured*: clearance, hole size, missing connections. It does not tell you that a capacitor ended up far from its IC, that the USB signal crosses a gap in the GND plane or that the regulator will run too hot. Those mistakes usually show up on the bench, when fixing them already means another order, more shipping and weeks of waiting.

You can check all of this by hand. It means opening every datasheet, adding up the current of each net, measuring trace by trace, working out temperature and impedance in separate tools and then writing the report. When the deadline is short, this review is the first thing to be cut.

**PCB Analyzer does that review from the board file itself.** You open the design, and it shows on the 3D board where each problem is, why it matters and how to fix it. At the end it issues a technical report in PDF for your client or your manager.

![Analysis result in English](docs/img/38-idioma-en.jpg)

> **Your design is never changed.** The file is opened read-only. Neither the program nor the AI touches the board: they point, and you make the fix.

## A real example

This is a real board, a CAN to USB interface with 41 components. Capacitor C4 is in the schematic, is on the right net and looks close to U2. Along the copper, however, it is **11.2 mm of trace** away from the supply pin, and the recommended maximum is 5 mm. The DRC does not report that, because the connection exists.

![Item to correct: the trace between pin 3 of U2 and capacitor C4 is highlighted](docs/figuras/en-item.jpg)

The program measured the path, highlighted the trace and explained the effect and the fix.

## What changes in your work

| What you need to know | By hand | With PCB Analyzer |
|---|---|---|
| How much each supply draws | Open the datasheets and add IC by IC | Adds the maximum of the components and follows the regulators back to the input |
| Whether the capacitor is close to the pin | Measure each trace in the editor | Measures along the copper, for every IC |
| Whether the GND return path is unbroken | Switch layers and look for gaps | Shows the exact section without GND |
| Where a schematic part is on the board | Switch between two windows and search by name | One click shows it in both |
| Whether a component will run hot | Calculate one by one or use a simulator | Thermal map of the whole board |
| Whether the trace can carry the current | Find the narrowest point and use a calculator | Finds the narrowest point and compares it with the net current |
| Impedance and voltage drop | Another calculator, trace by trace | Maps with the value of each section |
| The document to hand over | Write it and prepare the figures | PDF with verdict, maps, justifications and test plan |

## How it works

1. **Open the board.** KiCad, Altium, Eagle, Fusion, ODB++ or IPC-2581.
2. **Wait for the analysis.** The program measures and calculates. Then Claude, on your own account, studies the circuit, consults datasheets and concludes each point.
3. **See what to fix.** Click an item, and the camera goes to that spot on the board. The schematic, open next to it, shows the same item.
4. **Issue the report.** A formal PDF, with the person responsible and the design revision.

**The calculation does not depend on the AI's opinion.** Distance, current, temperature and impedance come from the geometry in the file. If a standard or datasheet limit is exceeded, the item stays as *To correct*, even if Claude disagrees.

## The schematic next to the board

The schematic opens beside the 3D view. Click a component or a wire on one side, and the same item lights up on the other. It works with KiCad, Altium and Eagle schematics, including multiple sheets.

![Schematic on the left and 3D board on the right, with U2, C4 and the connection between them highlighted](docs/figuras/en-esquema.jpg)

## The maps

| Thermal map | Current loops |
|---|---|
| ![Thermal map](docs/figuras/en-calor.jpg) | ![Current loop: outgoing path in orange, return in blue](docs/figuras/en-laco.jpg) |

There are also maps of impedance and voltage drop.

## Before you start

| | |
|---|---|
| **System** | Windows 10 and 11, 64-bit. On Linux it runs from source |
| **Requires** | A Claude account with Claude Code (paid plan or API) to conclude the analysis |
| **Opens** | KiCad, Altium, Eagle, Fusion, ODB++ and IPC-2581. Allegro, PADS, P-CAD and CADSTAR with KiCad 10 installed |
| **Languages** | Portuguese, English and German: screen, report, manual and installer |
| **Status** | Version 0.10.1, in development ([history](CHANGELOG.md), in Portuguese). Used on one real project and tested with 193 public files |
| **License** | [GPL-3.0 or later](LICENSE) |

> Texts attributed to Claude in the screenshots are **sample answers**, written by hand ([tools/exemplo](tools/exemplo)). The measurements, the 3D view, the maps and the PDF are calculated by the program.

## Install

1. Download `AnalisadorPCB-Setup-X.Y.Z.zip` from the [latest release](https://github.com/Salasario20/AnalisadorPCB/releases/latest) and extract it.
2. Run the installer. It includes everything, Python too, and does not require administrator rights. It follows the language of Windows.
3. On first start, connect your Claude account. The program guides you through it.

The installer is not digitally signed, so Windows may warn about an unknown publisher: click **More info**, then **Run anyway**.

Found a defect? [Open an issue](https://github.com/Salasario20/AnalisadorPCB/issues), in English if you prefer.

## Run from source

Requires Python 3.10 or later and [Rust](https://rustup.rs).

```bash
git clone https://github.com/Salasario20/AnalisadorPCB.git
cd AnalisadorPCB
pip install -r requirements.txt
python tools/compilar_nucleo.py       # builds the Rust library for this computer
python main.py testes/Sniffer-CAN.kicad_pcb
```

## Documentation

- [User manual in English (PDF)](docs/PCB%20Analyzer%20-%20Manual%20%28English%29.pdf)
- The technical documentation is in Portuguese: [index](docs/README.md)

## Limits

The program does not replace the DRC, measurement on the prototype or certification tests. Claude's analysis may contain errors: the person responsible must read the justifications before signing the report.

## License

Copyright (C) 2026 Salasario20. Free software under the [GPL-3.0 or later](LICENSE), without warranty. Third-party parts keep their own licenses: [AVISOS-DE-TERCEIROS.md](AVISOS-DE-TERCEIROS.md). This project is not affiliated with Anthropic.
