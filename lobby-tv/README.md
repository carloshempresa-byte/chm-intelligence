# Lobby — a tela do quarto de jogo

Um app de tela inicial para Android TV. Ao ligar a TV, em vez do launcher de fábrica, aparece
um painel escuro e limpo com:

- **hora e data** grandes, no fuso de Campo Grande;
- **clima de Inocência (MS)**: agora, máxima e mínima, chance de chuva e os próximos 3 dias;
- **PSN**: o jogo atual com a capa (que também tinge o fundo), o seu status (jogando, online ou
  offline), o tempo da sessão, as horas totais no jogo, o progresso de troféus do jogo e os seus
  totais (nível, platina, ouro, prata e bronze);
- **faixa de apps**: qualquer tecla do controle remoto abre uma faixa discreta com Netflix,
  YouTube e todos os outros apps, as entradas HDMI e as Configurações. `Voltar` ou `Cima` fecham
  a faixa, que também some sozinha depois de 15 s.

Cuidados com a tela: os pixels mudam um pouco de lugar a cada 3 minutos (contra marca na tela) e o
brilho cai pela metade entre meia-noite e 6 h. Fora da tela (com a Netflix aberta, por exemplo),
o app não consulta nada.

## Estrutura

| Caminho | O que é |
|---|---|
| `app/assets/web/` | O painel (HTML/CSS/JS). Abra `index.html` num navegador para ver uma prévia com dados de exemplo (`?state=offline`, `?state=empty`, `?dock=1`). |
| `app/src/app/lobby/tv/` | O app Android: tela cheia, ponte com o painel, cliente PSN, cofre cifrado, lista de apps. |
| `build.sh` | Compila o APK (aapt + javac + dx + apksigner, sem Gradle). |
| `pc/instalar-adb.ps1` | Baixa o adb oficial para `%LOCALAPPDATA%\Lobby` (não altera o sistema). |
| `pc/set-npsso.ps1` | Envia o seu NPSSO para a TV com o texto escondido e sem deixar rastro no PC. |

A cidade, as coordenadas e o fuso ficam no topo de `app/assets/web/app.js` (`CFG`).

## O NPSSO (sua chave da PSN)

O NPSSO é um código de 64 caracteres que prova que você está logado na PSN. **Ele vale como uma
senha**: quem tiver o código consegue agir como você na PSN até ele expirar (cerca de 2 meses).

### Como pegar o seu

1. No navegador do PC, entre em <https://www.playstation.com> e faça login com a sua conta.
2. Na mesma janela, abra <https://ca.account.sony.com/api/v1/ssocookie>.
3. Aparece algo como `{"npsso":"Ab12…"}`. Copie **só** o que está entre as aspas depois de `npsso`.
4. Rode `pc/set-npsso.ps1` e cole o código quando ele pedir. **Não cole o código no chat nem em
   nenhum arquivo.**

### Onde ele fica (e onde não fica)

- **Fica** só na TV, cifrado com AES-256 por uma chave do Android Keystore, que não pode ser
  exportada do aparelho. O backup do app está desligado.
- **Não fica** no GitHub, no código, no PC (o script não grava nada e limpa a área de
  transferência), no chat ou no log da TV. A página do painel também nunca o vê: só recebe os
  dados prontos.
- Só o adb do seu PC consegue entregar o código ao app. Os outros apps da TV são bloqueados por
  uma permissão do sistema.

### Quando ele expirar

O rodapé mostra "PSN desconectada — renove o NPSSO". Pegue um novo (passos 1–3) e rode o script de
novo.

### Para revogar de vez

Em *Configurações da conta → Segurança*, use "Sair de todos os dispositivos" ou troque a senha.
Na TV, `set-npsso.ps1 -Clear` apaga o que estiver guardado.

> O painel usa a mesma API do app oficial da PlayStation, que a Sony não documenta. Ele só lê
> dados e consulta pouco (presença a cada 20 s com o painel na tela, o resto a cada 10 min).

## Restaurar tudo

Os comandos exatos de restauração (com a lista do que existia antes) ficam em
`pc/restaurar.ps1` e `pc/backup/`, que são gerados quando a TV é limpa.
