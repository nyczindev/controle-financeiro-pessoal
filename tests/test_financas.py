"""Testes da lógica principal (financas.py), sem depender do terminal.

Rodar a partir da raiz do projeto:
    python -m unittest discover -s tests -v
"""

import contextlib
import csv
import io
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main as cli  # noqa: E402
from financas import (  # noqa: E402
    Lancamento,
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



class TestBuscar(unittest.TestCase):
    def test_busca_descricao_e_categoria_sem_caixa(self):
        itens = []
        adicionar(itens, "despesa", "Mercado da semana", 100, "alimentacao", "2026-12-01")
        adicionar(itens, "receita", "Salário", 2000, "trabalho", "2026-12-05")
        self.assertEqual(len(buscar(itens, "mercado")), 1)
        self.assertEqual(len(buscar(itens, "TRABALHO")), 1)
        self.assertEqual(buscar(itens, "  "), [])


class TestValorNaoFinito(unittest.TestCase):
    def test_adicionar_nan_e_inf_e_rejeitado_sem_entrar_na_lista(self):
        # Regressão: NaN passava em "valor <= 0" e era gravado no JSON.
        for valor in (math.nan, math.inf, -math.inf, "nan", "inf"):
            with self.subTest(valor=valor):
                lancamentos = []
                with self.assertRaises(ValueError):
                    adicionar(lancamentos, "despesa", "Teste", valor, "geral")
                self.assertEqual(lancamentos, [])

    def test_editar_para_nan_e_inf_e_rejeitado_e_original_fica_intacto(self):
        lancamentos = []
        novo = adicionar(lancamentos, "despesa", "Mercado", 320.50, "alimentacao", "2026-12-07")
        for valor in (math.nan, math.inf):
            with self.subTest(valor=valor):
                with self.assertRaises(ValueError):
                    editar(lancamentos, novo.id, valor=valor)
                self.assertEqual(lancamentos[0].valor, 320.50)

    def test_salvar_com_nan_nao_grava_nem_sobrescreve(self):
        invalido = Lancamento(
            id="abc12345", tipo="despesa", descricao="Teste",
            valor=math.nan, categoria="geral", data="2026-12-07",
        )
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "dados.json"
            with self.assertRaises(ValueError):
                salvar(caminho, [invalido])
            self.assertFalse(caminho.exists())  # nada gravado
            caminho.write_text('[{"original": true}]\n', encoding="utf-8")
            with self.assertRaises(ValueError):
                salvar(caminho, [invalido])
            # O arquivo que já existia continua exatamente como estava:
            self.assertEqual(caminho.read_text(encoding="utf-8"), '[{"original": true}]\n')

    def test_cli_adicionar_nan_e_inf_rejeita_sem_gravar(self):
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = str(Path(pasta) / "dados.json")
            for valor in ("nan", "inf", "-inf"):
                with self.subTest(valor=valor):
                    with contextlib.redirect_stderr(io.StringIO()):
                        with self.assertRaises(SystemExit) as ctx:
                            cli.main(["--arquivo", arquivo, "adicionar",
                                      "despesa", "Teste", valor, "geral"])
                    self.assertNotEqual(ctx.exception.code, 0)
                    self.assertFalse(Path(arquivo).exists())


class TestArquivoCorrompido(unittest.TestCase):
    def _carregar_texto(self, texto):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "dados.json"
            caminho.write_text(texto, encoding="utf-8")
            with self.assertRaises(ValueError) as ctx:
                carregar(caminho)
            # O arquivo corrompido nunca é sobrescrito pela leitura:
            self.assertEqual(caminho.read_text(encoding="utf-8"), texto)
            return str(ctx.exception)

    def test_json_quebrado_erro_amigavel(self):
        mensagem = self._carregar_texto('{"quebrado":')
        self.assertIn("Arquivo de dados inválido", mensagem)
        self.assertIn("JSON corrompido", mensagem)

    def test_formatos_invalidos_sao_rejeitados(self):
        valido = {
            "id": "abc12345", "tipo": "despesa", "descricao": "Mercado",
            "valor": 10, "categoria": "alimentacao", "data": "2026-12-07",
        }
        casos = {
            "nao_e_lista": json.dumps(valido),
            "item_nao_e_objeto": json.dumps(["oi"]),
            "faltando_campo": json.dumps([{k: v for k, v in valido.items() if k != "valor"}]),
            "campo_extra": json.dumps([{**valido, "extra": 1}]),
            "tipo_desconhecido": json.dumps([{**valido, "tipo": "outro"}]),
            "valor_texto": json.dumps([{**valido, "valor": "10"}]),
            "valor_negativo": json.dumps([{**valido, "valor": -5}]),
            "data_invalida": json.dumps([{**valido, "data": "07/12/2026"}]),
        }
        for nome, texto in casos.items():
            with self.subTest(caso=nome):
                self.assertIn("Arquivo de dados inválido", self._carregar_texto(texto))

    def test_ids_duplicados_sao_rejeitados(self):
        item = {
            "id": "abc12345", "tipo": "despesa", "descricao": "Mercado",
            "valor": 10, "categoria": "alimentacao", "data": "2026-12-07",
        }
        texto = json.dumps([item, {**item, "descricao": "Outro"}])
        self.assertIn("id duplicado", self._carregar_texto(texto))

    def test_nan_literal_no_arquivo_e_rejeitado(self):
        texto = ('[{"id": "abc12345", "tipo": "despesa", "descricao": "Teste",'
                 ' "valor": NaN, "categoria": "geral", "data": "2026-12-07"}]')
        self.assertIn("não finito", self._carregar_texto(texto))

    def test_cli_arquivo_corrompido_exit_1_sem_traceback_e_sem_sobrescrever(self):
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / "dados.json"
            arquivo.write_text('{"quebrado":', encoding="utf-8")
            erro = io.StringIO()
            with contextlib.redirect_stderr(erro):
                codigo = cli.main(["--arquivo", str(arquivo), "listar"])
            self.assertEqual(codigo, 1)
            self.assertIn("Arquivo de dados inválido", erro.getvalue())
            self.assertNotIn("Traceback", erro.getvalue())
            self.assertEqual(arquivo.read_text(encoding="utf-8"), '{"quebrado":')
            # Nem um comando que gravaria sobrescreve o arquivo corrompido:
            with contextlib.redirect_stderr(io.StringIO()):
                codigo = cli.main(["--arquivo", str(arquivo), "adicionar",
                                   "receita", "Salário", "2500", "trabalho"])
            self.assertEqual(codigo, 1)
            self.assertEqual(arquivo.read_text(encoding="utf-8"), '{"quebrado":')


class TestVirgulaDecimal(unittest.TestCase):
    def test_converter_valor_aceita_virgula_e_ponto(self):
        self.assertEqual(converter_valor("320,50"), 320.50)
        self.assertEqual(converter_valor("320.50"), 320.50)
        self.assertEqual(converter_valor("1.234,56"), 1234.56)
        self.assertEqual(converter_valor(" 150 "), 150.0)
        for invalido in ("abc", "", "1,2,3", "nan", "inf"):
            with self.subTest(valor=invalido):
                with self.assertRaises(ValueError):
                    converter_valor(invalido)

    def test_cli_adicionar_e_editar_com_virgula(self):
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = str(Path(pasta) / "dados.json")
            with contextlib.redirect_stdout(io.StringIO()):
                codigo = cli.main(["--arquivo", arquivo, "adicionar", "despesa",
                                   "Mercado", "320,50", "alimentacao",
                                   "--data", "2026-12-07"])
            self.assertEqual(codigo, 0)
            lancamentos = carregar(arquivo)
            self.assertEqual(lancamentos[0].valor, 320.50)
            with contextlib.redirect_stdout(io.StringIO()):
                codigo = cli.main(["--arquivo", arquivo, "editar",
                                   lancamentos[0].id, "--valor", "299,90"])
            self.assertEqual(codigo, 0)
            self.assertEqual(carregar(arquivo)[0].valor, 299.90)


class TestValidacaoMesAnoLimite(unittest.TestCase):
    def setUp(self):
        self.lancamentos = []
        adicionar(self.lancamentos, "despesa", "Mercado", 300, "alimentacao", "2026-12-01")
        adicionar(self.lancamentos, "despesa", "Aluguel", 1200, "moradia", "2026-10-05")

    def test_mes_invalido_e_rejeitado(self):
        # Regressão: "--mes 2026-1" pegava out/nov/dez juntos e
        # "--mes 2026-13"/"lixo" retornavam vazio em silêncio (exit 0).
        for mes in ("2026-1", "2026-13", "2026-00", "0000-12", "2026/12", "lixo", ""):
            with self.subTest(mes=mes):
                with self.assertRaises(ValueError):
                    filtrar(self.lancamentos, mes=mes)
                with self.assertRaises(ValueError):
                    resumo_do_mes(self.lancamentos, mes)
                with self.assertRaises(ValueError):
                    maiores_despesas(self.lancamentos, mes=mes)
        # Mês válido continua filtrando só aquele mês:
        self.assertEqual(len(filtrar(self.lancamentos, mes="2026-12")), 1)

    def test_ano_invalido_e_rejeitado(self):
        for ano in ("202", "20261", "0000", "lixo", ""):
            with self.subTest(ano=ano):
                with self.assertRaises(ValueError):
                    resumo_do_ano(self.lancamentos, ano)
        self.assertEqual(resumo_do_ano(self.lancamentos, "2026")["quantidade"], 2)

    def test_limite_menor_que_1_e_rejeitado(self):
        # Regressão: limite -1 fatiava [:-1] = "todas menos a menor".
        for limite in (0, -1, -5, 2.5, True):
            with self.subTest(limite=limite):
                with self.assertRaises(ValueError):
                    maiores_despesas(self.lancamentos, limite=limite)
        self.assertEqual(len(maiores_despesas(self.lancamentos, limite=1)), 1)

    def test_cli_mes_ano_e_limite_invalidos_exit_1_com_erro_claro(self):
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = str(Path(pasta) / "dados.json")
            casos = [
                (["listar", "--mes", "lixo"], "AAAA-MM"),
                (["listar", "--mes", "2026-13"], "AAAA-MM"),
                (["resumo", "--mes", "2026-1"], "AAAA-MM"),
                (["resumo", "--ano", "26"], "AAAA"),
                (["top", "--limite", "0"], "pelo menos 1"),
                (["top", "--limite", "-1"], "pelo menos 1"),
            ]
            for comando, trecho in casos:
                with self.subTest(comando=comando):
                    erro = io.StringIO()
                    with contextlib.redirect_stderr(erro), \
                            contextlib.redirect_stdout(io.StringIO()):
                        codigo = cli.main(["--arquivo", arquivo, *comando])
                    self.assertEqual(codigo, 1)
                    self.assertIn(trecho, erro.getvalue())
                    self.assertNotIn("Traceback", erro.getvalue())


class TestSalvarAtomico(unittest.TestCase):
    def test_salvar_sobrescreve_sem_deixar_temporario(self):
        lancamentos = []
        adicionar(lancamentos, "receita", "Freela", 400, "trabalho", "2026-12-12")
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "dados.json"
            caminho.write_text("conteudo antigo\n", encoding="utf-8")
            salvar(caminho, lancamentos)
            self.assertEqual(carregar(caminho)[0].descricao, "Freela")
            # Só o arquivo final fica na pasta: nada de .tmp esquecido.
            self.assertEqual([p.name for p in Path(pasta).iterdir()], ["dados.json"])

    def test_falha_na_troca_preserva_original_e_limpa_temporario(self):
        # Se a troca final falhar, o dados.json antigo continua intacto
        # (é o ponto da gravação atômica) e o temporário é removido.
        lancamentos = []
        adicionar(lancamentos, "receita", "Freela", 400, "trabalho", "2026-12-12")
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "dados.json"
            caminho.write_text("conteudo antigo\n", encoding="utf-8")
            with patch("financas.os.replace", side_effect=OSError("disco cheio")):
                with self.assertRaises(OSError):
                    salvar(caminho, lancamentos)
            self.assertEqual(caminho.read_text(encoding="utf-8"), "conteudo antigo\n")
            self.assertEqual([p.name for p in Path(pasta).iterdir()], ["dados.json"])


class TestBuscaSemAcentoECsvSeguro(unittest.TestCase):
    def test_busca_ignora_acento_nos_dois_sentidos(self):
        itens = []
        adicionar(itens, "despesa", "Ônibus", 12.5, "transporte", "2026-12-06")
        adicionar(itens, "despesa", "Mercado", 300, "alimentação", "2026-12-01")
        self.assertEqual(len(buscar(itens, "onibus")), 1)       # sem acento acha com
        self.assertEqual(len(buscar(itens, "alimentacao")), 1)  # categoria acentuada
        self.assertEqual(len(buscar(itens, "ALIMENTAÇÃO")), 1)  # com acento também
        self.assertEqual(buscar(itens, "farmacia"), [])

    def test_csv_neutraliza_celula_que_viraria_formula(self):
        itens = []
        for descricao in ("=2+2", "+cmd", "-cmd", "@cmd"):
            adicionar(itens, "despesa", descricao, 10, "=categoria", "2026-12-01")
        adicionar(itens, "despesa", "Mercado", 300, "alimentacao", "2026-12-02")
        with tempfile.TemporaryDirectory() as pasta:
            caminho = exportar_csv(itens, Path(pasta) / "saida.csv")
            with caminho.open(encoding="utf-8", newline="") as arquivo:
                linhas = list(csv.reader(arquivo, delimiter=";"))
        descricoes = [linha[3] for linha in linhas[1:]]
        categorias = [linha[4] for linha in linhas[1:]]
        # Apóstrofo na frente: a planilha lê como texto, não como fórmula.
        self.assertEqual(descricoes[:4], ["'=2+2", "'+cmd", "'-cmd", "'@cmd"])
        self.assertEqual(categorias[:4], ["'=categoria"] * 4)
        self.assertEqual(descricoes[4], "Mercado")  # célula normal intacta
        self.assertEqual(categorias[4], "alimentacao")


class TestDataFormatoExato(unittest.TestCase):
    def test_data_fora_do_formato_aaaa_mm_dd_e_rejeitada(self):
        # Regressão: date.fromisoformat aceita "20261205" e "2026-W01-1",
        # mas gravada assim a data não casa com o filtro por mês e o
        # lançamento sumia do resumo/listar --mes em silêncio.
        for data in ("20261205", "2026-W01-1", "2026-2-05", "2026-02-30"):
            with self.subTest(data=data):
                lancamentos = []
                with self.assertRaises(ValueError):
                    adicionar(lancamentos, "despesa", "Mercado", 100,
                              "alimentacao", data)
                self.assertEqual(lancamentos, [])
        # Data no formato certo continua entrando e aparecendo no mês:
        lancamentos = []
        adicionar(lancamentos, "despesa", "Mercado", 100,
                  "alimentacao", "2026-12-05")
        self.assertEqual(resumo_do_mes(lancamentos, "2026-12")["quantidade"], 1)

    def test_editar_e_carregar_com_data_fora_do_formato(self):
        lancamentos = []
        novo = adicionar(lancamentos, "despesa", "Mercado", 100,
                         "alimentacao", "2026-12-05")
        with self.assertRaises(ValueError):
            editar(lancamentos, novo.id, data_lancamento="20261205")
        self.assertEqual(lancamentos[0].data, "2026-12-05")  # original intacto
        item = {
            "id": "abc12345", "tipo": "despesa", "descricao": "Mercado",
            "valor": 10, "categoria": "alimentacao", "data": "20261205",
        }
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "dados.json"
            caminho.write_text(json.dumps([item]), encoding="utf-8")
            with self.assertRaises(ValueError):
                carregar(caminho)
            # Pela CLI também: exit 1, erro claro e nada gravado.
            arquivo = str(Path(pasta) / "novo.json")
            erro = io.StringIO()
            with contextlib.redirect_stderr(erro):
                codigo = cli.main(["--arquivo", arquivo, "adicionar", "despesa",
                                   "Mercado", "100", "alimentacao",
                                   "--data", "20261205"])
            self.assertEqual(codigo, 1)
            self.assertIn("AAAA-MM-DD", erro.getvalue())
            self.assertFalse(Path(arquivo).exists())


if __name__ == "__main__":
    unittest.main()
