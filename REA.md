# REA — Reverse Engineer Anything

Este repositório vem configurado com o [REA](https://github.com/morluto/rea)
(pacote npm `rea-agents` 7.1.0), que permite ao Claude Code examinar apps,
sites, programas e jogos por dentro e explicar como um recurso funciona.

## O que está configurado

| Arquivo | Função |
| --- | --- |
| `.mcp.json` | Registra o servidor MCP `rea` e aponta para as ferramentas em `/opt/rea-tools` |
| `.claude/settings.json` | Aprova os servidores MCP do projeto automaticamente |
| `.claude/skills/reverse-engineer-anything/` | Skill do REA (como o agente deve usar as ferramentas) |
| `scripts/setup-rea-tools.sh` | Instala as ferramentas auxiliares (idempotente, com checksums) |

## Ferramentas auxiliares (`scripts/setup-rea-tools.sh`)

| Ferramenta | Para quê |
| --- | --- |
| OpenJDK 25 + Ghidra 12.2 | Decompilar programas nativos (ELF, PE, Mach-O, firmware) |
| Kuna 1.1000 | Decompilador nativo alternativo, mais rápido |
| JADX headless MCP 0.8.0 | Apps Android (APK) |
| .NET SDK 10 + ilspycmd | Assemblies .NET (C#) |

Ficaram de fora: **Hopper** (comercial; o download vem de hopperapp.com) e
**IDA** (licença paga). Sites e apps JavaScript/Electron não precisam de
ferramenta extra.

## Uso

Em uma sessão nova, rode uma vez (as sessões na nuvem podem rodar isso pelo
script de setup do ambiente):

```bash
sudo bash scripts/setup-rea-tools.sh
```

Depois, peça ao Claude algo como: “Use o REA para descobrir como o site X
monta o gráfico Y e faça uma versão para o nosso painel.”

Diagnóstico:

```bash
npx -y rea-agents@7.1.0 doctor
```
