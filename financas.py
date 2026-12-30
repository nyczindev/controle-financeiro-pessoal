"""Lógica principal do controle financeiro pessoal.

Este módulo não conhece a interface de linha de comando: ele só cuida
dos dados (carregar, salvar, adicionar, remover e resumir). Isso facilita
testar as regras sem precisar simular o terminal.
"""

from __future__ import annotations

import csv
import json
import math
import os
import re
import tempfile
import unicodedata
import uuid
from dataclasses import asdict, dataclass, replace
from datetime import date
from pathlib import Path

TIPOS_VALIDOS = ("receita", "despesa")
CAMPOS_LANCAMENTO = {"id", "tipo", "descricao", "valor", "categoria", "data"}


def converter_valor(valor: float | int | str) -> float:
    """Converte um valor digitado para float, aceitando vírgula decimal.

    Aceita 320.50, 320,50 e 1.234,56 (ponto de milhar + vírgula decimal,
    como se escreve no Brasil). Rejeita texto inválido e valores não
    finitos (nan/inf), que envenenariam o JSON e os resumos.
    """
    if isinstance(valor, bool):
        raise ValueError(f"Valor inválido: {valor!r}. Use um número como 320.50 ou 320,50.")
    if isinstance(valor, str):
        texto = valor.strip()
        if "," in texto and "." in texto:
            texto = texto.replace(".", "").replace(",", ".")
        elif "," in texto:
            texto = texto.replace(",", ".")
        try:
            valor = float(texto)
        except ValueError:
            raise ValueError(
                f"Valor inválido: {valor!r}. Use um número como 320.50 ou 320,50."
            ) from None
    if not isinstance(valor, (int, float)) or not math.isfinite(valor):
        raise ValueError(
            f"Valor inválido: {valor!r}. O valor precisa ser um número finito "
            "(nan e inf não são aceitos)."
        )
    return float(valor)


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
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError(f"Id inválido: {self.id!r}.")
        if self.tipo not in TIPOS_VALIDOS:
            raise ValueError(f"Tipo inválido: {self.tipo!r}. Use 'receita' ou 'despesa'.")
        if not isinstance(self.descricao, str) or not self.descricao.strip():
            raise ValueError("A descrição não pode ficar vazia.")
        # NaN passaria em "valor <= 0" (comparação com NaN é sempre falsa)
        # e seria gravado como NaN no JSON, que nem é JSON válido.
        if isinstance(self.valor, bool) or not isinstance(self.valor, (int, float)):
            raise ValueError(f"Valor inválido: {self.valor!r}. Precisa ser um número.")
        if not math.isfinite(self.valor):
            raise ValueError("Valor inválido: nan e inf não são aceitos.")
        if self.valor <= 0:
            raise ValueError("O valor precisa ser maior que zero.")
        if not isinstance(self.categoria, str) or not self.categoria.strip():
            raise ValueError("A categoria não pode ficar vazia.")
        if not isinstance(self.data, str) or not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}", self.data
        ):
            raise ValueError(f"Data inválida: {self.data!r}. Use AAAA-MM-DD.")
        # O formato exato importa: date.fromisoformat também aceita
        # "20261205" e data de semana ("2026-W01-1"), mas gravadas assim
        # elas não casam com o filtro por mês (AAAA-MM) e o lançamento
        # some do resumo em silêncio. Aqui só entra AAAA-MM-DD real:
        try:
            date.fromisoformat(self.data)
        except ValueError:
            raise ValueError(
                f"Data inválida: {self.data!r}. Use uma data real no formato AAAA-MM-DD."
            ) from None


def carregar(caminho: str | Path) -> list[Lancamento]:
    """Lê os lançamentos do arquivo JSON. Se não existir, retorna lista vazia.

    Arquivo corrompido ou com lançamentos inválidos levanta ValueError com
    mensagem amigável (sem traceback para o usuário) e o arquivo não é
    tocado: quem chama decide o que fazer, sem perder os dados originais.
    """
    caminho = Path(caminho)
    if not caminho.exists():
        return []

    def _invalido(detalhe: str) -> ValueError:
        return ValueError(
            f"Arquivo de dados inválido ({caminho}): {detalhe} "
            "Corrija ou apague o arquivo; nada foi alterado."
        )

    try:
        texto = caminho.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as erro:
        raise _invalido(f"não foi possível ler o arquivo ({erro}).") from None
    def _rejeitar_constante(constante: str) -> None:
        # parse_constant é chamado para NaN/Infinity/-Infinity, que o json
        # do Python aceita por padrão mas não fazem parte do JSON válido.
        raise ValueError(f"valor não finito {constante!r} no arquivo")

    try:
        dados = json.loads(texto, parse_constant=_rejeitar_constante)
    except json.JSONDecodeError as erro:
        raise _invalido(
            f"JSON corrompido ({erro.msg}, linha {erro.lineno}, coluna {erro.colno})."
        ) from None
    except ValueError as erro:
        raise _invalido(f"{erro}.") from None

    if not isinstance(dados, list):
        raise _invalido("o conteúdo precisa ser uma lista de lançamentos.")

    lancamentos = []
    ids_vistos: set[str] = set()
    for posicao, item in enumerate(dados, 1):
        if not isinstance(item, dict):
            raise _invalido(f"o lançamento {posicao} não é um objeto JSON.")
        campos = set(item)
        if campos != CAMPOS_LANCAMENTO:
            faltando = sorted(CAMPOS_LANCAMENTO - campos)
            extras = sorted(campos - CAMPOS_LANCAMENTO)
            detalhes = []
            if faltando:
                detalhes.append(f"faltam os campos {', '.join(faltando)}")
            if extras:
                detalhes.append(f"campos desconhecidos: {', '.join(extras)}")
            raise _invalido(f"lançamento {posicao}: {'; '.join(detalhes)}.")
        lancamento = Lancamento(**item)
        try:
            lancamento.validar()
        except ValueError as erro:
            raise _invalido(f"lançamento {posicao} inválido: {erro}") from None
        if lancamento.id in ids_vistos:
            raise _invalido(f"lançamento {posicao}: id duplicado {lancamento.id!r}.")
        ids_vistos.add(lancamento.id)
        lancamento.valor = float(lancamento.valor)
        lancamentos.append(lancamento)
    return lancamentos


def salvar(caminho: str | Path, lancamentos: list[Lancamento]) -> None:
    """Grava todos os lançamentos no arquivo JSON.

    Valida tudo antes de escrever e usa allow_nan=False: se algum valor
    for inválido (ex.: nan/inf), levanta ValueError sem gravar nada e sem
    sobrescrever o arquivo que já existia. A escrita é atômica (arquivo
    temporário na mesma pasta + os.replace), então uma queda no meio da
    gravação não corrompe o arquivo de dados anterior.
    """
    for lancamento in lancamentos:
        lancamento.validar()
    conteudo = json.dumps(
        [asdict(lancamento) for lancamento in lancamentos],
        ensure_ascii=False,
        indent=2,
        allow_nan=False,
    )
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    # Gravação atômica: escreve num temporário NA MESMA pasta e só então
    # troca pelo arquivo de verdade (os.replace). Se cair a energia ou o
    # processo morrer no meio da escrita, o dados.json antigo continua
    # intacto em vez de ficar truncado/corrompido.
    temporario = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=caminho.parent,
            prefix=f".{caminho.name}.",
            suffix=".tmp",
            delete=False,
        ) as arquivo:
            temporario = Path(arquivo.name)
            arquivo.write(conteudo + "\n")
            arquivo.flush()
            os.fsync(arquivo.fileno())
        os.replace(temporario, caminho)
    except BaseException:
        if temporario is not None:
            temporario.unlink(missing_ok=True)
        raise


def adicionar(
    lancamentos: list[Lancamento],
    tipo: str,
    descricao: str,
    valor: float | str,
    categoria: str,
    data_lancamento: str | None = None,
) -> Lancamento:
    """Cria, valida e adiciona um lançamento à lista. Retorna o lançamento criado."""
    novo = Lancamento(
        id=uuid.uuid4().hex[:8],  # id curto, fácil de digitar para remover
        tipo=tipo.strip().lower(),
        descricao=descricao.strip(),
        valor=round(converter_valor(valor), 2),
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
    valor: float | str | None = None,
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
                valor=round(converter_valor(valor), 2) if valor is not None else lancamento.valor,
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


def _validar_mes(mes: str) -> str:
    """Confere se o mês é um AAAA-MM real (ex.: 2026-12).

    Sem isto, o filtro por prefixo aceitava "2026-1" (que pegava outubro,
    novembro e dezembro juntos) e "2026-13"/"lixo" retornavam vazio em
    silêncio, parecendo que não havia lançamento nenhum.
    """
    if not isinstance(mes, str) or not re.fullmatch(r"\d{4}-\d{2}", mes):
        raise ValueError(f"Mês inválido: {mes!r}. Use o formato AAAA-MM, ex.: 2026-12.")
    try:
        date(int(mes[:4]), int(mes[5:7]), 1)
    except ValueError:
        raise ValueError(
            f"Mês inválido: {mes!r}. Use um mês real no formato AAAA-MM, ex.: 2026-12."
        ) from None
    return mes


def _validar_ano(ano: str | int) -> str:
    """Confere se o ano é um AAAA real (ex.: 2026) e retorna como texto."""
    texto = str(ano)
    if not re.fullmatch(r"\d{4}", texto) or int(texto) < 1:
        raise ValueError(f"Ano inválido: {ano!r}. Use o formato AAAA, ex.: 2026.")
    return texto


def filtrar(
    lancamentos: list[Lancamento],
    mes: str | None = None,
    tipo: str | None = None,
) -> list[Lancamento]:
    """Filtra por mês (AAAA-MM) e/ou tipo, ordenando por data."""
    resultado = lancamentos
    if mes is not None:
        mes = _validar_mes(mes)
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


def _celula_segura(texto: str) -> str:
    """Neutraliza célula que a planilha interpretaria como fórmula.

    Descrição/categoria começando com =, +, - ou @ (ex.: "=2+2") viraria
    fórmula ao abrir o CSV no Excel/Planilhas. O apóstrofo na frente faz
    a planilha tratar o conteúdo como texto puro.
    """
    if texto.lstrip(" \t")[:1] in ("=", "+", "-", "@"):
        return "'" + texto
    return texto


def exportar_csv(lancamentos: list[Lancamento], caminho: str | Path) -> Path:
    """Exporta os lançamentos para CSV (abre no Excel / Google Planilhas)."""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, delimiter=";")
        escritor.writerow(["id", "data", "tipo", "descricao", "categoria", "valor"])
        for item in sorted(lancamentos, key=lambda lancamento: lancamento.data):
            escritor.writerow(
                [
                    _celula_segura(item.id),
                    item.data,
                    item.tipo,
                    _celula_segura(item.descricao),
                    _celula_segura(item.categoria),
                    f"{item.valor:.2f}",
                ]
            )
    return caminho


def resumo_do_ano(lancamentos: list[Lancamento], ano: str) -> dict:
    """Resume um ano inteiro, com o saldo de cada mês que teve movimento."""
    ano = _validar_ano(ano)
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


def _sem_acento(texto: str) -> str:
    """Minúsculas sem acento: "Alimentação" vira "alimentacao"."""
    decomposto = unicodedata.normalize("NFD", texto.casefold())
    return "".join(letra for letra in decomposto if not unicodedata.combining(letra))


def buscar(lancamentos: list[Lancamento], texto: str) -> list[Lancamento]:
    """Busca por texto na descrição ou categoria.

    Não diferencia maiúsculas nem acento: buscar "alimentacao" acha a
    categoria "alimentação" e "onibus" acha "Ônibus".
    """
    termo = _sem_acento(texto.strip())
    if not termo:
        return []
    return sorted(
        [
            i
            for i in lancamentos
            if termo in _sem_acento(i.descricao) or termo in _sem_acento(i.categoria)
        ],
        key=lambda i: i.data,
    )


def maiores_despesas(lancamentos: list[Lancamento], mes: str | None = None, limite: int = 5) -> list[Lancamento]:
    """Retorna as maiores despesas (opcionalmente de um mês), da maior para a menor."""
    if isinstance(limite, bool) or not isinstance(limite, int) or limite < 1:
        # limite negativo fatiava [:-1] e devolvia "todas menos a menor".
        raise ValueError(f"Limite inválido: {limite!r}. O limite precisa ser pelo menos 1.")
    if mes is not None:
        mes = _validar_mes(mes)
    despesas = [
        i for i in lancamentos if i.tipo == "despesa" and (mes is None or i.data.startswith(mes))
    ]
    return sorted(despesas, key=lambda i: i.valor, reverse=True)[:limite]
