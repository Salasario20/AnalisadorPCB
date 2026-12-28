# PCB Analyzer

*[Português](README.md) · [Deutsch](README.de.md)*

A Windows program that opens a board file, shows it in 3D, measures the layout, calculates consumption, heat, current loops, impedance and voltage drop, concludes each point with the user's own Claude account and issues a technical report in PDF.

**The board file is opened read-only. Neither the program nor the AI changes the design.**

![Analysis result in English](docs/img/38-idioma-en.jpg)

| | |
|---|---|
| **Version** | 0.9.4 ([history](CHANGELOG.md), in Portuguese) |
| **Languages** | Portuguese, English and German: screen, report, manual and installer |
| **Opens** | KiCad, Altium, Eagle, Fusion, ODB++ and IPC-2581. Allegro, PADS, P-CAD and CADSTAR with KiCad 10 installed |
| **System** | Windows 10 and 11, 64-bit. On Linux it runs from source |
| **Requires** | A Claude account with Claude Code (paid plan or API) to conclude the analysis |
| **License** | [GPL-3.0 or later](LICENSE) |

## What it does

- **Measures the actual copper:** distance along the trace, narrowest point of the path, sections without GND, order between connector, suppressor and IC.
- **Finds the consumption by itself:** adds the maximum of each component per net and follows regulators and converters back to the input.
- **Calculates four maps:** temperature, current loops, impedance and voltage drop. The heavy calculation is written in Rust.
- **Concludes each point:** Claude studies the circuit, reviews the connections, consults datasheets and decides each item. An exceeded standard or datasheet limit is always *To correct*, regardless of its opinion.
- **Issues a formal document:** verdict, reasoning, maps, accepted items with justification, test plan, assumptions and methods.

| Thermal map | Current loops |
|---|---|
| ![Thermal map](docs/img/22-mapa-calor.jpg) | ![Current loop](docs/img/25-mapa-lacos-detalhe.jpg) |

> Texts attributed to Claude in the screenshots are **sample answers**, written by hand ([tools/exemplo](tools/exemplo)). The measurements, the 3D view, the maps and the PDF are calculated by the program.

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
