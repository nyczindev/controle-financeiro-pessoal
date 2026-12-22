"""Testes da lógica principal (financas.py), sem depender do terminal.

Rodar a partir da raiz do projeto:
    python -m unittest discover -s tests -v
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from financas import (  # noqa: E402
    adicionar,
    buscar,
    carregar,
    editar,
    exportar_csv,
    filtrar,
    maiores_despesas,
    remover,
    resumo_do_ano,
    resumo_do_mes,
    salvar,
)


class TestAdicionarERemover(unittest.TestCase):
    def test_adicionar_cria_lancamento_valido(self):
        lancamentos = []
        novo = adicionar(lancamentos, "receita", "Salário", 2500, "Trabalho", "2026-12-05")
        self.assertEqual(len(lancamentos), 1)
        self.assertEqual(novo.categoria, "trabalho")  # normaliza para minúsculas
        self.assertTrue(novo.id)

    def test_valor_zero_ou_negativo_e_rejeitado(self):
        with self.assertRaises(ValueError):
            adicionar([], "despesa", "Mercado", 0, "alimentacao")
        with self.assertRaises(ValueError):
            adicionar([], "despesa", "Mercado", -10, "alimentacao")

    def test_tipo_invalido_e_rejeitado(self):
        with self.assertRaises(ValueError):
            adicionar([], "outro", "Teste", 10, "geral")

    def test_data_invalida_e_rejeitada(self):
        with self.assertRaises(ValueError):
            adicionar([], "receita", "Teste", 10, "geral", "05/12/2026")

    def test_remover_pelo_id(self):
        lancamentos = []
        novo = adicionar(lancamentos, "despesa", "Ônibus", 12.5, "transporte", "2026-12-06")
        removido = remover(lancamentos, novo.id)
        self.assertEqual(removido.descricao, "Ônibus")
        self.assertEqual(lancamentos, [])

    def test_remover_id_inexistente_levanta_erro(self):
        with self.assertRaises(ValueError):
            remover([], "naoexiste")


class TestResumoEFiltro(unittest.TestCase):
    def setUp(self):
        self.lancamentos = []
        adicionar(self.lancamentos, "receita", "Salário", 2500, "trabalho", "2026-12-05")
        adicionar(self.lancamentos, "despesa", "Mercado", 320.50, "alimentacao", "2026-12-07")
        adicionar(self.lancamentos, "despesa", "Lanche", 29.50, "alimentacao", "2026-12-10")
        adicionar(self.lancamentos, "despesa", "Conta de luz", 150, "moradia", "2026-11-20")

    def test_resumo_do_mes(self):
        resumo = resumo_do_mes(self.lancamentos, "2026-12")
        self.assertEqual(resumo["quantidade"], 3)
        self.assertEqual(resumo["entradas"], 2500.0)
        self.assertEqual(resumo["saidas"], 350.0)
        self.assertEqual(resumo["saldo"], 2150.0)

    def test_resumo_por_categoria(self):
        resumo = resumo_do_mes(self.lancamentos, "2026-12")
        self.assertEqual(resumo["por_categoria"]["alimentacao"]["despesa"], 350.0)
        self.assertEqual(resumo["por_categoria"]["trabalho"]["receita"], 2500.0)

    def test_resumo_de_mes_vazio(self):
        resumo = resumo_do_mes(self.lancamentos, "2027-01")
        self.assertEqual(resumo["saldo"], 0.0)
        self.assertEqual(resumo["quantidade"], 0)

    def test_filtrar_por_tipo(self):
        despesas = filtrar(self.lancamentos, tipo="despesa")
        self.assertEqual(len(despesas), 3)
        self.assertTrue(all(item.tipo == "despesa" for item in despesas))


class TestPersistencia(unittest.TestCase):
    def test_salvar_e_carregar_json(self):
        lancamentos = []
        adicionar(lancamentos, "receita", "Freela", 400, "trabalho", "2026-12-12")
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "dados.json"
            salvar(caminho, lancamentos)
            carregados = carregar(caminho)
        self.assertEqual(len(carregados), 1)
        self.assertEqual(carregados[0].descricao, "Freela")
        self.assertEqual(carregados[0].valor, 400.0)

    def test_carregar_arquivo_inexistente_retorna_vazio(self):
        self.assertEqual(carregar("/tmp/arquivo-que-nao-existe-12345.json"), [])

    def test_exportar_csv(self):
        lancamentos = []
        adicionar(lancamentos, "despesa", "Mercado", 320.50, "alimentacao", "2026-12-07")
        with tempfile.TemporaryDirectory() as pasta:
            caminho = exportar_csv(lancamentos, Path(pasta) / "saida.csv")
            linhas = caminho.read_text(encoding="utf-8").strip().splitlines()
        self.assertEqual(linhas[0], "id;data;tipo;descricao;categoria;valor")
        self.assertIn("Mercado", linhas[1])
        self.assertIn("320.50", linhas[1])


class TestResumoDoAno(unittest.TestCase):
    def test_resumo_do_ano_soma_meses_e_ignora_outros_anos(self):
        lancamentos = []
        adicionar(lancamentos, "receita", "Salário", 2500, "trabalho", "2026-11-05")
        adicionar(lancamentos, "despesa", "Mercado", 500, "alimentacao", "2026-11-07")
        adicionar(lancamentos, "receita", "Freela", 400, "trabalho", "2026-12-12")
        adicionar(lancamentos, "receita", "Outro ano", 999, "trabalho", "2025-12-12")
        resumo = resumo_do_ano(lancamentos, "2026")
        self.assertEqual(resumo["quantidade"], 3)
        self.assertEqual(resumo["entradas"], 2900.0)
        self.assertEqual(resumo["saidas"], 500.0)
        self.assertEqual(resumo["saldo"], 2400.0)
        self.assertEqual(resumo["por_mes"]["2026-11"]["saldo"], 2000.0)
        self.assertEqual(list(resumo["por_mes"]), ["2026-11", "2026-12"])


class TestEditar(unittest.TestCase):
    def test_editar_so_os_campos_informados(self):
        lancamentos = []
        novo = adicionar(lancamentos, "despesa", "Mercado", 320.50, "alimentacao", "2026-12-07")
        editado = editar(lancamentos, novo.id, valor=299.90)
        self.assertEqual(editado.valor, 299.90)
        self.assertEqual(editado.descricao, "Mercado")  # não mexeu no resto
        self.assertEqual(editado.categoria, "alimentacao")

    def test_editar_valida_o_resultado(self):
        lancamentos = []
        novo = adicionar(lancamentos, "despesa", "Mercado", 320.50, "alimentacao", "2026-12-07")
        with self.assertRaises(ValueError):
            editar(lancamentos, novo.id, valor=0)

    def test_edicao_invalida_nao_altera_o_original(self):
        # Regressão: editar alterava o objeto antes de validar, então uma
        # edição rejeitada deixava o lançamento corrompido na lista.
        lancamentos = []
        novo = adicionar(lancamentos, "despesa", "Mercado", 320.50, "alimentacao", "2026-12-07")
        with self.assertRaises(ValueError):
            editar(lancamentos, novo.id, descricao="Novo nome", valor=0)
        self.assertEqual(lancamentos[0].descricao, "Mercado")
        self.assertEqual(lancamentos[0].valor, 320.50)
        self.assertEqual(lancamentos[0].categoria, "alimentacao")
        self.assertEqual(lancamentos[0].data, "2026-12-07")

    def test_editar_id_inexistente(self):
        with self.assertRaises(ValueError):
            editar([], "nao-existe", valor=10)


class TestMaioresDespesas(unittest.TestCase):
    def test_ordena_e_limita(self):
        itens = []
        adicionar(itens, "despesa", "Mercado", 300, "alimentacao", "2026-12-01")
        adicionar(itens, "despesa", "Aluguel", 1200, "moradia", "2026-12-05")
        adicionar(itens, "receita", "Salário", 3000, "trabalho", "2026-12-05")
        top = maiores_despesas(itens, mes="2026-12", limite=1)
        self.assertEqual([i.descricao for i in top], ["Aluguel"])


if __name__ == "__main__":
    unittest.main()


class TestBuscar(unittest.TestCase):
    def test_busca_descricao_e_categoria_sem_caixa(self):
        itens = []
        adicionar(itens, "despesa", "Mercado da semana", 100, "alimentacao", "2026-12-01")
        adicionar(itens, "receita", "Salário", 2000, "trabalho", "2026-12-05")
        self.assertEqual(len(buscar(itens, "mercado")), 1)
        self.assertEqual(len(buscar(itens, "TRABALHO")), 1)
        self.assertEqual(buscar(itens, "  "), [])
