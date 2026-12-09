"""Testes dos contratos isolados do ContaView v2."""

import unittest

from pydantic import ValidationError
from sqlalchemy import text

from contaview_v2.adaptadores.banco import criar_motor
from contaview_v2.adaptadores.configuracao import ConfiguracaoBanco
from contaview_v2.dominio.modelos import Lancamento, OrigemLinha


class ContratosV2Test(unittest.TestCase):
    def setUp(self):
        self.dados = {
            "origem": {"arquivo": "exemplo.csv", "aba": "Dados", "numero_linha": 2},
            "data": "2026-11-30",
            "conta_contabil": "1.1.01",
            "valor_centavos": 12345,
            "tipo": "d",
        }

    def test_preserva_origem_e_centavos(self):
        lancamento = Lancamento.model_validate(self.dados)
        self.assertEqual(lancamento.valor_centavos, 12345)
        self.assertEqual(lancamento.tipo, "D")
        self.assertEqual(lancamento.origem.numero_linha, 2)

    def test_recusa_valores_imprecisos_e_tipo_invalido(self):
        for campo, valor in (("valor_centavos", 1.23), ("valor_centavos", -1), ("tipo", "X")):
            with self.subTest(campo=campo, valor=valor), self.assertRaises(ValidationError):
                Lancamento.model_validate({**self.dados, campo: valor})

    def test_recusa_origem_sem_linha(self):
        with self.assertRaises(ValidationError):
            OrigemLinha(arquivo="exemplo.csv", aba="Dados", numero_linha=0)

    def test_banco_de_teste_fica_em_memoria(self):
        configuracao = ConfiguracaoBanco(ambiente="teste", database_url="sqlite:///:memory:")
        motor = criar_motor(configuracao)
        try:
            with motor.connect() as conexao:
                self.assertEqual(conexao.execute(text("SELECT 1")).scalar_one(), 1)
        finally:
            motor.dispose()

    def test_producao_rejeita_sqlite_e_nao_exibe_segredo(self):
        with self.assertRaises(ValidationError):
            ConfiguracaoBanco(ambiente="producao", database_url="sqlite:///:memory:")
        segredo = "postgresql://usuario:senha-ficticia@localhost/banco"
        configuracao = ConfiguracaoBanco(ambiente="producao", database_url=segredo)
        self.assertNotIn("senha-ficticia", repr(configuracao))

    def test_teste_recusa_banco_em_arquivo(self):
        with self.assertRaises(ValidationError):
            ConfiguracaoBanco(ambiente="teste", database_url="sqlite:///producao.db")


if __name__ == "__main__":
    unittest.main()
