#!/bin/sh
# Compila a biblioteca de cálculo (nativo/) e põe em analisador/. Uso: tools/nativo.sh
# Para a DLL do Windows a partir do Linux: rustup target add x86_64-pc-windows-gnu, e o pacote gcc-mingw-w64-x86-64.
set -e
cd "$(dirname "$0")/../nativo"
cargo test --release --quiet
cargo build --release --quiet && cp target/release/libnucleo.so ../analisador/
RUSTFLAGS="-C link-arg=-static-libgcc" cargo build --release --quiet --target x86_64-pc-windows-gnu && cp target/x86_64-pc-windows-gnu/release/nucleo.dll ../analisador/
