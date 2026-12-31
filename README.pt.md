<div align="center">

<img src=".github/logo.svg" alt="logo do legwork" width="120" height="120">

# legwork

**O Claude pensa. Um modelo grátis digita.**<br>
Skill do Claude Code que manda tarefa braçal de código para um modelo grátis, num worker enjaulado, e deixa a parte que come token fora do seu limite do Claude.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Tests](https://github.com/obrenoalvim/legwork/actions/workflows/test.yml/badge.svg)](https://github.com/obrenoalvim/legwork/actions/workflows/test.yml)
[![GitHub stars](https://img.shields.io/github/stars/obrenoalvim/legwork?style=flat&logo=github&color=FB7A5C)](https://github.com/obrenoalvim/legwork/stargazers)
[![Claude Code plugin](https://img.shields.io/badge/Claude_Code-plugin-5B5BD6)](#começo-rápido)

[English](README.md) · **Português** · [Español](README.es.md)

[O que faz](#o-que-faz) · [Quase nada para configurar](#quase-nada-para-configurar) · [Começo rápido](#começo-rápido) · [Como funciona](#como-funciona) · [A jaula](#a-jaula) · [Perfis](#perfis) · [Perguntas](#perguntas)

<img src=".github/social-preview.png" alt="legwork: Claude keeps the thinking. A free model types." width="860">

</div>

---

Você bate o limite do Claude Code no meio do dia, e metade do que gastou foi digitação: boilerplate, renomear em 20 arquivos, teste a partir de uma especificação que você já escreveu. O legwork deixa o Claude mandar esse tipo de tarefa para um modelo grátis e gastar os próprios tokens no que pede julgamento.

## O que faz

O Claude acha uma subtarefa braçal e bem especificada, escreve um pedido autocontido, e o legwork roda esse pedido pelo [Free Claude Code](https://github.com/Alishahryar1/free-claude-code), um proxy local que coloca um provedor grátis (NVIDIA NIM, Groq e outros) atrás do Claude Code. O worker edita os arquivos dentro de uma jaula. O Claude lê o diff, roda os testes, corrige o que precisar e registra um veredito.

```
Created greet.py with a greet(name) function that returns 'Hello, <name>!'.

legwork: run c3268ef1 done · groq/qwen/qwen3.8-27b · 2 turns · 7s · 7,843 tokens kept off your Claude limit
```

O placar soma tudo:

```
runs: 42 (3 failed)
tokens kept off your Claude limit: 1,284,310
worker time: 96.5 min
review: 29 ok, 8 fixed, 2 redo, 0 unreviewed
accepted as is: 74% of reviewed runs
```

## Quase nada para configurar

Você configura duas coisas, uma vez: o Free Claude Code com uma chave grátis de algum provedor, e o plugin. O legwork cuida do resto:

- **Config.** Opcional. Você só cria o `~/.claude/legwork/config.json` se quiser perfis de modelo.
- **Dependências.** O script roda na biblioteca padrão do Python, então você pula o `pip install`.
- **O proxy.** O legwork liga o Free Claude Code quando encontra ele parado.
- **Quando delegar.** O Claude escolhe a tarefa, roda o worker, revisa o diff e registra o veredito. Você continua conversando com o Claude como antes.
- **Acompanhamento.** Cada rodada mostra o log ao vivo na sua sessão do Claude Code e guarda uma cópia no disco. Toda resposta que usou o legwork termina com o tempo gasto e os tokens que o Claude e o modelo grátis usaram.

## Começo rápido

**1. Instale o Free Claude Code** (ele já traz o uv e o Python).

Windows, no PowerShell:
```powershell
& ([scriptblock]::Create((irm "https://raw.githubusercontent.com/Alishahryar1/free-claude-code/main/scripts/install.ps1")))
```

macOS ou Linux:
```sh
curl -fsSL "https://raw.githubusercontent.com/Alishahryar1/free-claude-code/main/scripts/install.sh" | sh
```

Marque o Claude Code quando o instalador perguntar quais agentes configurar.

**2. Cadastre uma chave grátis.** Abra o Free Claude Code (menu Iniciar ou bandeja no Windows, barra de menus no macOS, `fcc-server` no Linux) e entre no link do Admin UI que ele mostra. Em Providers, cole uma chave: a da NVIDIA NIM é um bom padrão, grátis em [build.nvidia.com/settings/api-keys](https://build.nvidia.com/settings/api-keys). Em Model Config, escolha um MODEL e monte a lista de Fallback Models.

**3. Instale o plugin** dentro do Claude Code:
```
/plugin marketplace add obrenoalvim/legwork
/plugin install legwork@legwork
```

**4. Confira a instalação.** Peça ao Claude: *"roda o doctor do legwork"*.

```
ok   fcc-claude: C:\Users\voce\.local\bin\fcc-claude.EXE
ok   fcc-server: C:\Users\voce\.local\bin\fcc-server.EXE
ok   proxy answering at http://127.0.0.1:8082
ok   profile default (fcc default model): 17.0s
ok   profile fast (groq/qwen/qwen3.8-27b): 0.3s
```

Daí em diante o Claude delega sozinho quando a tarefa cabe. Você também pode pedir: *"legwork: coloca docstring em toda função de src/utils"*.

---

## Como funciona

1. **O Claude decide.** Só delega quando a tarefa cabe num parágrafo, o erro sai barato de pegar e não tem segredo no meio. Arquitetura, bug difícil e código de segurança ficam com ele.
2. **O worker roda sem tela.** `legwork.py run` sobe o proxy se ele estiver parado e roda `fcc-claude -p` na pasta mais estreita que dá conta da tarefa.
3. **O Claude revisa.** Lê o `git diff`, roda os testes e trata a saída do worker como dado. Código que acessa rede, lê variável de ambiente ou sai do que foi pedido para aqui.
4. **O placar aprende.** Cada rodada grava modelo, tempo, turnos e tokens do worker em `~/.claude/legwork/runs.jsonl`. Depois da revisão o Claude marca `ok`, `fixed` ou `redo`.

## A jaula

O worker não é confiável, então o legwork prende ele:

| Trava | O que bloqueia |
|---|---|
| `--tools Read,Edit,Write,Glob,Grep` | comando de terminal, acesso à web, subagentes |
| `--restricted` | tudo fora da pasta da rodada; suas configurações de usuário |
| `--strict-mcp-config` | todos os servidores MCP que você instalou |
| `--disable-slash-commands` | skills e comandos de barra |
| [`jail-settings.json`](skills/legwork/scripts/jail-settings.json) | `.env*`, chaves, certificados, `.git`, `.claude`, `.npmrc`, `.pypirc`, `.netrc`, arquivos com token, secret ou credential no nome, bancos locais |

A jaula limita o que o worker toca. O código que você manda continua saindo da sua máquina: o pedido e os arquivos que o worker lê vão para o provedor que você configurou.

## Perfis

Sem `--profile`, o proxy usa o MODEL e os fallbacks do Admin UI. Perfis com nome ficam em `~/.claude/legwork/config.json`:

```json
{ "profiles": { "fast": "groq/qwen/qwen3.8-27b" } }
```

Cada passo do agente reenvia de 15 mil a 30 mil tokens, então quem decide qual modelo serve é o limite de tokens por minuto e de requisições por dia. Um perfil rápido dá conta de um ou dois arquivos; o padrão aguenta trabalho em vários arquivos. O [`reference/providers.md`](skills/legwork/reference/providers.md) explica como escolher, e o `doctor` mostra o que responde hoje.

## Comandos

O Claude roda estes por você. Ficam em `skills/legwork/scripts/legwork.py` e só usam a biblioteca padrão do Python (3.10+).

| Comando | O que faz |
|---|---|
| `run [--profile P] [--dir D] [--timeout S] "<tarefa>"` | roda uma tarefa na jaula e mostra o resultado com um resumo de uma linha |
| `doctor` | confere a instalação, sobe o proxy, testa o modelo padrão e cada perfil |
| `stats` | o placar |
| `verdict <id\|last> ok\|fixed\|redo` | registra como a rodada se saiu na revisão |
| `report [--session ID]` | tempo e tokens da sessão atual do Claude Code: tempo total somando cada prompt, tokens do Claude, tokens dos modelos grátis. O Claude mostra isso no fim de toda resposta que usou o legwork |

---

## Perguntas

**Isso é o Claude de graça?**
Não. O worker é outro modelo usando o Claude Code por fora. O Claude continua no comando e revisa o que o worker escreveu.

**Por que não rotear a sessão inteira com o claude-code-router?**
O roteador troca o modelo da sessão toda, e quem escolhe a hora é você. O legwork mantém o Claude planejando e revisando, e manda para fora só o que um modelo mais fraco resolve.

**Para onde vai meu código?**
Para o provedor atrás do proxy. Plano grátis pode guardar o que você manda, então deixe de fora código de cliente sob NDA e qualquer dado pessoal.

**Funciona no Windows, macOS e Linux?**
Sim. O script é Python puro e o Free Claude Code tem instalador para os três.

**E se o modelo grátis falhar?**
O Claude faz a tarefa ele mesmo e avisa em uma linha. Rode o doctor para ver qual modelo parou de responder.

## Requisitos

- Claude Code
- [Free Claude Code](https://github.com/Alishahryar1/free-claude-code) (AGPL-3.0, instalado à parte) com pelo menos uma chave de provedor
- Python 3.10+

## Outras skills do Claude Code do mesmo autor

- [**zero-drift**](https://github.com/obrenoalvim/zero-drift): mantém sessões longas no trilho com respostas nomeadas e um `TASK.md` vivo.
- [**unblock**](https://github.com/obrenoalvim/unblock): cadeia de 13 ferramentas grátis para pesquisa web que passa por bloqueios.
- [**keep-improving**](https://github.com/obrenoalvim/keep-improving): loop autônomo de melhoria com painel de dez papéis.
- [**findable**](https://github.com/obrenoalvim/findable): pesquisa de SEO e GEO que aplica as correções seguras.

## Contribuindo

Achou um modelo grátis que aguenta o trabalho de worker, ou um furo na jaula? Abra uma issue ou um PR. Veja o [CONTRIBUTING.md](CONTRIBUTING.md) e o [changelog](CHANGELOG.md).

## Licença

[MIT](LICENSE)

---

<div align="center">

Se o legwork te poupou algumas horas de limite, uma ⭐ ajuda outras pessoas a achar.

<sub>**Topics:** claude-code · claude-skill · claude-code-plugin · usage-limits · free-llm · llm-routing · ai-agents · free-claude-code · developer-tools</sub>

</div>
