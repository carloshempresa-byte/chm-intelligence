#!/bin/bash
# Instala as ferramentas auxiliares do REA (Reverse Engineer Anything) em /opt/rea-tools.
# Idempotente: pula o que já estiver instalado. Testado em Ubuntu 24.04 x86_64.
set -euo pipefail
TOOLS=/opt/rea-tools
mkdir -p "$TOOLS"
export DEBIAN_FRONTEND=noninteractive

# Java 25 (Ghidra 12.2 exige JDK 25+) e .NET 10 (para o ilspycmd)
if [ ! -x /usr/lib/jvm/java-25-openjdk-amd64/bin/java ] || ! command -v dotnet >/dev/null; then
  apt-get update -qq
  apt-get install -y -qq openjdk-25-jdk-headless dotnet-sdk-10.0
fi

# Ghidra 12.2 (checksum oficial usado pelo CI do REA)
if [ ! -d "$TOOLS/ghidra_12.2_PUBLIC" ]; then
  curl -fsSL -o "$TOOLS/ghidra.zip" https://github.com/NationalSecurityAgency/ghidra/releases/download/Ghidra_12.2_build/ghidra_12.2_PUBLIC_20261016.zip
  echo "2c2cd776db3c1f6a097ba418922378ac3649cadd5e844a6f5f088ae628a7be67  $TOOLS/ghidra.zip" | sha256sum -c -
  unzip -q "$TOOLS/ghidra.zip" -d "$TOOLS" && rm "$TOOLS/ghidra.zip"
fi

# JADX headless MCP 0.8.0 (apps Android; checksum indicado pelo REA)
JADX="$TOOLS/jadx-headless-mcp-0.8.0-all.jar"
if [ ! -f "$JADX" ]; then
  curl -fsSL -o "$JADX" https://github.com/1013503897/jadx-headless-mcp/releases/download/v0.8.0/jadx-headless-mcp-0.8.0-all.jar
  echo "4b9a01c23845c123c217840182d2b5f2c26a7ca20dec3d08810b310fc80a2372  $JADX" | sha256sum -c -
fi

# Kuna 1.1000 (decompilador; versão verificada pelo REA)
if [ ! -x "$TOOLS/kuna-v1.1000-linux-x86_64/kuna" ]; then
  curl -fsSL -o "$TOOLS/kuna.tar.gz" https://github.com/Noelo-Lab/kuna/releases/download/v1.1000/kuna-v1.1000-linux-x86_64.tar.gz
  echo "21655687410a8e5782ac0c28b38417406127286b4dd49b35b9f109d85b621099  $TOOLS/kuna.tar.gz" | sha256sum -c -
  tar xzf "$TOOLS/kuna.tar.gz" -C "$TOOLS" && rm "$TOOLS/kuna.tar.gz"
fi

# ilspycmd (assemblies .NET)
if [ ! -x "$TOOLS/dotnet-tools/ilspycmd" ]; then
  dotnet tool install --tool-path "$TOOLS/dotnet-tools" ilspycmd
fi

# Baixa o REA para o cache do npm (o .mcp.json usa esta versão)
npm exec -y --package=rea-agents@7.1.0 -- rea --version >/dev/null 2>&1 || true

echo "REA tools prontos em $TOOLS"
