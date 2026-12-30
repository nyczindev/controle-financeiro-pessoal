<p align="center"><img src="docs/banner.png" alt="Controle Financeiro Pessoal" width="100%"></p>

<p align="center"><a href="https://github.com/nyczindev/controle-financeiro-pessoal/actions/workflows/tests.yml"><img alt="tests" src="https://github.com/nyczindev/controle-financeiro-pessoal/actions/workflows/tests.yml/badge.svg?branch=main"></a> <a href="https://github.com/nyczindev/controle-financeiro-pessoal/releases"><img alt="Release" src="https://img.shields.io/github/v/release/nyczindev/controle-financeiro-pessoal?label=release&color=166534"></a> <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue.svg"></a> <a href="#tecnologias"><img alt="Python" src="https://img.shields.io/badge/Python-s%C3%B3%20biblioteca%20padr%C3%A3o-22c55e.svg"></a></p>

<p align="center"><strong><a href="https://github.com/nyczindev/controle-financeiro-pessoal/releases/latest">⬇ Baixar a release</a></strong> · sem instalar nada além do Python</p>

Aplicativo de linha de comando (CLI) em Python para registrar receitas e
despesas, organizar por categorias e acompanhar o saldo do mês — sem
instalar nada, usando só a biblioteca padrão do Python.

## Por que eu fiz

Queria um jeito simples de controlar para onde meu dinheiro vai sem
depender de planilha nem de aplicativo pago. Também foi uma forma de
praticar Python com um problema real: separar a lógica dos dados da
interface, persistir em arquivo e escrever testes automatizados.

## Funcionalidades

- ➕ Adicionar receitas e despesas (com descrição, valor, categoria e data)
- 🏆 Comando `top`: maiores despesas do mês, em ranking
- 📋 Listar lançamentos, com filtro por mês e por tipo
- ✏️ Editar um lançamento pelo id (só os campos que você informar)
- 🗑️ Remover um lançamento pelo id
- 📊 Resumo do mês (entradas, saídas, saldo e por categoria) e resumo do ano com saldo por mês (`resumo --ano 2026`)
- 🔎 Busca por texto na descrição ou categoria (`buscar mercado`), sem
  diferenciar maiúsculas nem acento (`alimentacao` acha `alimentação`)
- 💾 Persistência em arquivo JSON (`dados.json`, criado automaticamente),
  com gravação atômica: uma queda no meio da escrita não corrompe os dados
- 📤 Exportação para CSV (abre no Excel e no Google Planilhas), com célula
  começando em `=`/`+`/`-`/`@` neutralizada para não virar fórmula
- ✅ Validações: valor finito maior que zero (`nan`/`inf` são rejeitados),
  tipo válido, data no formato correto, `--mes`/`--ano`/`--limite`
  conferidos com erro claro e `dados.json` corrompido gera erro amigável
  sem sobrescrever o arquivo
- 🇧🇷 Valor com vírgula decimal brasileira: `320,50` (e `1.234,56`) funciona,
  igual ao formato com ponto

## Tecnologias

- **Python 3.10+** — somente biblioteca padrão (`argparse`, `json`, `csv`,
  `dataclasses`, `unittest`)
- Nenhuma dependência externa: é só baixar e rodar

## Como rodar

Pré-requisito: Python 3.10 ou mais novo instalado.

```bash
# 1. Clone o repositório
git clone https://github.com/nyczindev/controle-financeiro-pessoal.git
cd controle-financeiro-pessoal

# 2. Adicione alguns lançamentos
python main.py adicionar receita "Salário" 2500 trabalho
python main.py adicionar despesa "Mercado" 320,50 alimentacao
python main.py adicionar despesa "Conta de luz" 150 moradia --data 2026-12-10

# 3. Veja a lista e o resumo do mês (ou do ano inteiro)
python main.py listar
python main.py resumo
python main.py resumo --ano 2026

# 4. Busque um lançamento ou veja as maiores despesas do mês
python main.py buscar mercado
python main.py top --limite 5

# 5. Corrija um valor ou remova um lançamento pelo id mostrado na lista
python main.py editar a1b2c3d4 --valor 299.90
python main.py remover a1b2c3d4

# 6. Exporte para CSV
python main.py exportar lancamentos.csv
```

> No Windows, se o comando `python` não funcionar, tente `py main.py ...`.
> Para filtrar outro mês: `python main.py listar --mes 2026-11` e
> `python main.py resumo --mes 2026-11`.
>
> Para usar outro arquivo de dados, o `--arquivo` vai **antes** do comando:
> `python main.py --arquivo outro.json listar` (depois do comando ele não
> é reconhecido).

### Exemplo de saída do resumo

```text
Resumo de 2026-12 (3 lançamentos)
  Entradas: R$ 2.500,00
  Saídas:   R$ 470,50
  Saldo:    R$ 2.029,50
  Por categoria:
    alimentacao     entrou R$ 0,00 | saiu R$ 320,50
    moradia         entrou R$ 0,00 | saiu R$ 150,00
    trabalho        entrou R$ 2.500,00 | saiu R$ 0,00
```

## Testes

```bash
python -m unittest discover -s tests -v
```

São 41 testes cobrindo a lógica principal: adicionar/remover/editar
(inclusive que uma edição inválida não altera o lançamento original),
validações (incluindo rejeitar `nan`/`inf` sem gravar nada, arquivo de
dados corrompido com erro amigável sem sobrescrever o original,
`--mes`/`--ano`/`--limite` inválidos e data fora do formato exato
AAAA-MM-DD, que sumiria do resumo), valor com vírgula decimal, resumo
do mês e do ano, filtro, busca sem acento, ranking de maiores despesas,
salvar/carregar JSON com gravação atômica e exportar CSV sem célula
virar fórmula.

## Estrutura do projeto

```text
controle-financeiro-pessoal/
├── main.py               # interface de linha de comando (argparse)
├── financas.py           # lógica: lançamentos, resumo, JSON e CSV
├── tests/
│   └── test_financas.py  # testes automatizados (unittest)
├── docs/                 # banner e imagem de compartilhamento do repo
├── .gitignore            # ignora dados.json e CSVs gerados
├── .github/              # CI (workflows/) e template de pull request
├── CONTRIBUTING.md       # como contribuir
├── LICENSE               # licença MIT
└── README.md
```

A separação entre `main.py` e `financas.py` é de propósito: a lógica não
depende do terminal, então dá para testá-la isoladamente e, no futuro,
reaproveitá-la numa interface gráfica ou web.

## Limitações

- É uma ferramenta de terminal, para uma pessoa só: sem login, sem
  sincronização entre aparelhos e sem interface gráfica (ainda).
- Os dados ficam num arquivo JSON local — simples de entender e de fazer
  backup, mas não é um banco de dados de verdade.
- Não importa extrato de banco automaticamente; cada lançamento é digitado.

## O que eu aprendi / próximos passos

- Separar regra de negócio da interface deixa o código mais fácil de testar
- `argparse` com subcomandos organiza bem uma CLI
- Escrever testes antes de mexer no código dá segurança para refatorar

Próximos passos que quero explorar: limite de gasto por categoria com
alerta, gráfico simples do mês e uma versão web reaproveitando
`financas.py`.

## Changelog

- **v1.1.4** (25/12/2026) — resumo de changelog completo e imagem de compartilhamento com a contagem atual de testes (39)
- **v1.1.3** (24/12/2026) — `carregar()` rejeita arquivo com ids duplicados, com mensagem amigável
- **v1.1.2** (22/12/2026) — correções da auditoria, CI ampliado e artes clean padronizadas
- **v1.1.1** (22/12/2026) — correções de entradas inválidas e erros honestos: rejeita `nan`/`inf`, valida o `dados.json` ao carregar, aceita vírgula decimal brasileira, grava o JSON de forma atômica e neutraliza célula de CSV que viraria fórmula
- **v1.1.0** (21/12/2026) — 🏆 Comando `top`: maiores despesas do mês, em ranking
- **v1.0.0** (21/12/2026) — primeira versão pública, com release para download.
