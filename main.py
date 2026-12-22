"""Interface de linha de comando (CLI) do controle financeiro pessoal.

Exemplos:
    python main.py adicionar receita "Salário" 2500 trabalho
    python main.py adicionar despesa "Mercado" 320,50 alimentacao --data 2026-12-05
    python main.py listar --mes 2026-12
    python main.py resumo --mes 2026-12
    python main.py resumo --ano 2026
    python main.py buscar mercado
    python main.py top --mes 2026-12 --limite 5
    python main.py --arquivo outro.json listar
    python main.py editar a1b2c3d4 --valor 299.90
    python main.py remover a1b2c3d4
    python main.py exportar lancamentos.csv
"""

from __future__ import annotations

import argparse
import sys
from datetime import date

from financas import (
    adicionar,
    buscar,
    carregar,
    converter_valor,
    editar,
    exportar_csv,
    filtrar,
    maiores_despesas,
    remover,
    resumo_do_ano,
    resumo_do_mes,
    salvar,
)

ARQUIVO_PADRAO = "dados.json"


def valor_cli(texto: str) -> float:
    """Tipo do argparse para valores: aceita 320,50 e rejeita nan/inf
    mostrando a mensagem de erro de verdade, não um genérico do argparse."""
    try:
        return converter_valor(texto)
    except ValueError as erro:
        raise argparse.ArgumentTypeError(str(erro)) from None


def formatar_reais(valor: float) -> str:
    """Formata 1234.5 como R$ 1.234,50."""
    texto = f"{valor:,.2f}"  # 1,234.50 no padrão americano
    texto = texto.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


def montar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Controle financeiro pessoal pelo terminal."
    )
    parser.add_argument(
        "--arquivo",
        default=ARQUIVO_PADRAO,
        help=f"arquivo JSON com os dados (padrão: {ARQUIVO_PADRAO}); "
        "informe antes do comando, ex.: --arquivo outro.json listar",
    )
    subcomandos = parser.add_subparsers(dest="comando", required=True)

    p_adicionar = subcomandos.add_parser("adicionar", help="adiciona receita ou despesa")
    p_adicionar.add_argument("tipo", choices=["receita", "despesa"])
    p_adicionar.add_argument("descricao")
    p_adicionar.add_argument(
        "valor", type=valor_cli, help="valor, ex.: 320.50 ou 320,50"
    )
    p_adicionar.add_argument("categoria")
    p_adicionar.add_argument("--data", help="data no formato AAAA-MM-DD (padrão: hoje)")

    p_listar = subcomandos.add_parser("listar", help="lista os lançamentos")
    p_listar.add_argument("--mes", help="filtra pelo mês AAAA-MM")
    p_listar.add_argument("--tipo", choices=["receita", "despesa"])

    p_editar = subcomandos.add_parser("editar", help="edita um lançamento pelo id")
    p_editar.add_argument("id")
    p_editar.add_argument("--descricao")
    p_editar.add_argument("--valor", type=valor_cli, help="novo valor, ex.: 299,90")
    p_editar.add_argument("--categoria")
    p_editar.add_argument("--data", help="nova data no formato AAAA-MM-DD")

    p_remover = subcomandos.add_parser("remover", help="remove um lançamento pelo id")
    p_remover.add_argument("id")

    p_resumo = subcomandos.add_parser("resumo", help="resumo de um mês")
    p_resumo.add_argument(
        "--mes",
        default=date.today().strftime("%Y-%m"),
        help="mês no formato AAAA-MM (padrão: mês atual)",
    )
    p_resumo.add_argument(
        "--ano",
        help="resume o ano inteiro (AAAA) em vez de um mês, com saldo por mês",
    )

    p_buscar = subcomandos.add_parser("buscar", help="busca por texto na descrição/categoria")
    p_buscar.add_argument("texto")

    p_top = subcomandos.add_parser("top", help="maiores despesas do mês")
    p_top.add_argument(
        "--mes",
        default=date.today().strftime("%Y-%m"),
        help="mês no formato AAAA-MM (padrão: mês atual)",
    )
    p_top.add_argument(
        "--limite", type=int, default=5, help="quantas despesas mostrar (mínimo: 1)"
    )

    p_exportar = subcomandos.add_parser("exportar", help="exporta para CSV")
    p_exportar.add_argument("destino", nargs="?", default="lancamentos.csv")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = montar_parser().parse_args(argv)

    try:
        # Dentro do try: dados.json corrompido vira erro amigável (exit 1,
        # sem traceback) e o arquivo original não é sobrescrito.
        lancamentos = carregar(args.arquivo)
        if args.comando == "adicionar":
            novo = adicionar(
                lancamentos,
                tipo=args.tipo,
                descricao=args.descricao,
                valor=args.valor,
                categoria=args.categoria,
                data_lancamento=args.data,
            )
            salvar(args.arquivo, lancamentos)
            print(
                f"Adicionado [{novo.id}] {novo.tipo}: {novo.descricao} "
                f"({formatar_reais(novo.valor)}) em {novo.data}."
            )

        elif args.comando == "buscar":
            itens = buscar(lancamentos, args.texto)
            if not itens:
                print("Nenhum lançamento encontrado.")
                return 0
            for item in itens:
                sinal = "+" if item.tipo == "receita" else "-"
                print(
                    f"{item.data}  [{item.id}]  {sinal} {formatar_reais(item.valor):>12}  "
                    f"{item.categoria:<15} {item.descricao}"
                )

        elif args.comando == "top":
            itens = maiores_despesas(lancamentos, mes=args.mes, limite=args.limite)
            if not itens:
                print("Nenhuma despesa nesse mês.")
                return 0
            print(f"Maiores despesas de {args.mes}:")
            for posicao, item in enumerate(itens, 1):
                print(f"  {posicao}. {formatar_reais(item.valor):>12}  {item.categoria:<15} {item.descricao} ({item.data})")

        elif args.comando == "listar":
            itens = filtrar(lancamentos, mes=args.mes, tipo=args.tipo)
            if not itens:
                print("Nenhum lançamento encontrado.")
                return 0
            for item in itens:
                sinal = "+" if item.tipo == "receita" else "-"
                print(
                    f"{item.data}  [{item.id}]  {sinal} {formatar_reais(item.valor):>12}  "
                    f"{item.categoria:<15} {item.descricao}"
                )

        elif args.comando == "editar":
            if all(
                valor is None
                for valor in (args.descricao, args.valor, args.categoria, args.data)
            ):
                print("Informe ao menos um campo para editar.", file=sys.stderr)
                return 1
            editado = editar(
                lancamentos,
                args.id,
                descricao=args.descricao,
                valor=args.valor,
                categoria=args.categoria,
                data_lancamento=args.data,
            )
            salvar(args.arquivo, lancamentos)
            print(
                f"Editado [{editado.id}] {editado.tipo}: {editado.descricao} "
                f"({formatar_reais(editado.valor)}) em {editado.data}."
            )

        elif args.comando == "remover":
            removido = remover(lancamentos, args.id)
            salvar(args.arquivo, lancamentos)
            print(f"Removido: {removido.descricao} ({formatar_reais(removido.valor)}).")

        elif args.comando == "resumo" and args.ano:
            resumo = resumo_do_ano(lancamentos, args.ano)
            print(f"Resumo de {resumo['ano']} ({resumo['quantidade']} lançamentos)")
            print(f"  Entradas: {formatar_reais(resumo['entradas'])}")
            print(f"  Saídas:   {formatar_reais(resumo['saidas'])}")
            print(f"  Saldo:    {formatar_reais(resumo['saldo'])}")
            if resumo["por_mes"]:
                print("  Por mês:")
                for mes, totais in resumo["por_mes"].items():
                    print(
                        f"    {mes}  entrou {formatar_reais(totais['entradas'])} | "
                        f"saiu {formatar_reais(totais['saidas'])} | "
                        f"saldo {formatar_reais(totais['saldo'])}"
                    )

        elif args.comando == "resumo":
            resumo = resumo_do_mes(lancamentos, args.mes)
            print(f"Resumo de {resumo['mes']} ({resumo['quantidade']} lançamentos)")
            print(f"  Entradas: {formatar_reais(resumo['entradas'])}")
            print(f"  Saídas:   {formatar_reais(resumo['saidas'])}")
            print(f"  Saldo:    {formatar_reais(resumo['saldo'])}")
            if resumo["por_categoria"]:
                print("  Por categoria:")
                for categoria, totais in sorted(resumo["por_categoria"].items()):
                    print(
                        f"    {categoria:<15} "
                        f"entrou {formatar_reais(totais['receita'])} | "
                        f"saiu {formatar_reais(totais['despesa'])}"
                    )

        elif args.comando == "exportar":
            destino = exportar_csv(lancamentos, args.destino)
            print(f"Exportado para {destino} ({len(lancamentos)} lançamentos).")

    except (ValueError, OSError) as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
