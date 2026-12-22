"""Lógica principal do controle financeiro pessoal.

Este módulo não conhece a interface de linha de comando: ele só cuida
dos dados (carregar, salvar, adicionar, remover e resumir). Isso facilita
testar as regras sem precisar simular o terminal.
"""

from __future__ import annotations

import csv
import json
import uuid
from dataclasses import asdict, dataclass, replace
from datetime import date
from pathlib import Path

TIPOS_VALIDOS = ("receita", "despesa")


@dataclass
class Lancamento:
    """Um lançamento financeiro (receita ou despesa)."""

    id: str
    tipo: str  # "receita" ou "despesa"
    descricao: str
    valor: float
    categoria: str
    data: str  # formato ISO: AAAA-MM-DD

    def validar(self) -> None:
        """Levanta ValueError se algum campo estiver inválido."""
        if self.tipo not in TIPOS_VALIDOS:
            raise ValueError(f"Tipo inválido: {self.tipo!r}. Use 'receita' ou 'despesa'.")
        if not self.descricao.strip():
            raise ValueError("A descrição não pode ficar vazia.")
        if self.valor <= 0:
            raise ValueError("O valor precisa ser maior que zero.")
        if not self.categoria.strip():
            raise ValueError("A categoria não pode ficar vazia.")
        # fromisoformat levanta ValueError se a data não for AAAA-MM-DD válida
        date.fromisoformat(self.data)


def carregar(caminho: str | Path) -> list[Lancamento]:
    """Lê os lançamentos do arquivo JSON. Se não existir, retorna lista vazia."""
    caminho = Path(caminho)
    if not caminho.exists():
        return []
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    return [Lancamento(**item) for item in dados]


def salvar(caminho: str | Path, lancamentos: list[Lancamento]) -> None:
    """Grava todos os lançamentos no arquivo JSON."""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    conteudo = json.dumps(
        [asdict(lancamento) for lancamento in lancamentos],
        ensure_ascii=False,
        indent=2,
    )
    caminho.write_text(conteudo + "\n", encoding="utf-8")


def adicionar(
    lancamentos: list[Lancamento],
    tipo: str,
    descricao: str,
    valor: float,
    categoria: str,
    data_lancamento: str | None = None,
) -> Lancamento:
    """Cria, valida e adiciona um lançamento à lista. Retorna o lançamento criado."""
    novo = Lancamento(
        id=uuid.uuid4().hex[:8],  # id curto, fácil de digitar para remover
        tipo=tipo.strip().lower(),
        descricao=descricao.strip(),
        valor=round(float(valor), 2),
        categoria=categoria.strip().lower(),
        data=data_lancamento or date.today().isoformat(),
    )
    novo.validar()
    lancamentos.append(novo)
    return novo


def remover(lancamentos: list[Lancamento], lancamento_id: str) -> Lancamento:
    """Remove o lançamento com o id informado. Levanta ValueError se não achar."""
    for indice, lancamento in enumerate(lancamentos):
        if lancamento.id == lancamento_id:
            return lancamentos.pop(indice)
    raise ValueError(f"Nenhum lançamento encontrado com o id '{lancamento_id}'.")


def editar(
    lancamentos: list[Lancamento],
    lancamento_id: str,
    *,
    descricao: str | None = None,
    valor: float | None = None,
    categoria: str | None = None,
    data_lancamento: str | None = None,
) -> Lancamento:
    """Edita só os campos informados de um lançamento e valida o resultado.

    A edição é aplicada numa cópia e só entra na lista se validar: uma
    edição inválida (ex.: valor zero) levanta ValueError sem corromper o
    lançamento original, que continua como estava.
    """
    for lancamento in lancamentos:
        if lancamento.id == lancamento_id:
            editado = replace(
                lancamento,
                descricao=descricao.strip() if descricao is not None else lancamento.descricao,
                valor=round(float(valor), 2) if valor is not None else lancamento.valor,
                categoria=categoria.strip().lower() if categoria is not None else lancamento.categoria,
                data=data_lancamento if data_lancamento is not None else lancamento.data,
            )
            editado.validar()  # se falhar, o original fica intacto
            lancamento.descricao = editado.descricao
            lancamento.valor = editado.valor
            lancamento.categoria = editado.categoria
            lancamento.data = editado.data
            return lancamento
    raise ValueError(f"Nenhum lançamento encontrado com o id '{lancamento_id}'.")


def filtrar(
    lancamentos: list[Lancamento],
    mes: str | None = None,
    tipo: str | None = None,
) -> list[Lancamento]:
    """Filtra por mês (AAAA-MM) e/ou tipo, ordenando por data."""
    resultado = lancamentos
    if mes:
        resultado = [item for item in resultado if item.data.startswith(mes)]
    if tipo:
        resultado = [item for item in resultado if item.tipo == tipo]
    return sorted(resultado, key=lambda item: item.data)


def resumo_do_mes(lancamentos: list[Lancamento], mes: str) -> dict:
    """Resume um mês: entradas, saídas, saldo e totais por categoria."""
    do_mes = filtrar(lancamentos, mes=mes)
    entradas = sum(item.valor for item in do_mes if item.tipo == "receita")
    saidas = sum(item.valor for item in do_mes if item.tipo == "despesa")

    por_categoria: dict[str, dict[str, float]] = {}
    for item in do_mes:
        totais = por_categoria.setdefault(item.categoria, {"receita": 0.0, "despesa": 0.0})
        totais[item.tipo] = round(totais[item.tipo] + item.valor, 2)

    return {
        "mes": mes,
        "quantidade": len(do_mes),
        "entradas": round(entradas, 2),
        "saidas": round(saidas, 2),
        "saldo": round(entradas - saidas, 2),
        "por_categoria": por_categoria,
    }


def exportar_csv(lancamentos: list[Lancamento], caminho: str | Path) -> Path:
    """Exporta os lançamentos para CSV (abre no Excel / Google Planilhas)."""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, delimiter=";")
        escritor.writerow(["id", "data", "tipo", "descricao", "categoria", "valor"])
        for item in sorted(lancamentos, key=lambda lancamento: lancamento.data):
            escritor.writerow(
                [item.id, item.data, item.tipo, item.descricao, item.categoria, f"{item.valor:.2f}"]
            )
    return caminho


def resumo_do_ano(lancamentos: list[Lancamento], ano: str) -> dict:
    """Resume um ano inteiro, com o saldo de cada mês que teve movimento."""
    do_ano = [item for item in lancamentos if item.data.startswith(f"{ano}-")]
    entradas = sum(item.valor for item in do_ano if item.tipo == "receita")
    saidas = sum(item.valor for item in do_ano if item.tipo == "despesa")

    por_mes: dict[str, dict[str, float]] = {}
    for item in do_ano:
        mes = item.data[:7]
        totais = por_mes.setdefault(mes, {"entradas": 0.0, "saidas": 0.0, "saldo": 0.0})
        chave = "entradas" if item.tipo == "receita" else "saidas"
        totais[chave] = round(totais[chave] + item.valor, 2)
        totais["saldo"] = round(totais["entradas"] - totais["saidas"], 2)

    return {
        "ano": ano,
        "quantidade": len(do_ano),
        "entradas": round(entradas, 2),
        "saidas": round(saidas, 2),
        "saldo": round(entradas - saidas, 2),
        "por_mes": dict(sorted(por_mes.items())),
    }


def buscar(lancamentos: list[Lancamento], texto: str) -> list[Lancamento]:
    """Busca por texto na descrição ou categoria (sem diferenciar maiúsculas)."""
    termo = texto.strip().lower()
    if not termo:
        return []
    return sorted(
        [i for i in lancamentos if termo in i.descricao.lower() or termo in i.categoria.lower()],
        key=lambda i: i.data,
    )


def maiores_despesas(lancamentos: list[Lancamento], mes: str | None = None, limite: int = 5) -> list[Lancamento]:
    """Retorna as maiores despesas (opcionalmente de um mês), da maior para a menor."""
    despesas = [i for i in lancamentos if i.tipo == "despesa" and (not mes or i.data.startswith(mes))]
    return sorted(despesas, key=lambda i: i.valor, reverse=True)[:limite]
