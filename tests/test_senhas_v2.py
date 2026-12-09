"""Verifica o contrato de senha sem armazenar senhas reais."""
import unittest

from contaview_v2.servicos.senhas import gerar_hash_senha, verificar_senha


class SenhasV2Test(unittest.TestCase):
    def test_hash_aleatorio_e_verificacao(self):
        senha = "senha fictícia para teste"
        primeiro = gerar_hash_senha(senha)
        segundo = gerar_hash_senha(senha)
        self.assertTrue(primeiro.startswith("$argon2id$"))
        self.assertNotEqual(primeiro, segundo)
        self.assertNotIn(senha, primeiro)
        self.assertTrue(verificar_senha(senha, primeiro))
        self.assertFalse(verificar_senha("senha incorreta", primeiro))

    def test_recusa_entradas_e_hashes_invalidos(self):
        for hash_invalido in ("", "texto", "$argon2id$inválido"):
            self.assertFalse(verificar_senha("senha", hash_invalido))
        self.assertFalse(verificar_senha("x" * 1025, "$argon2id$inválido"))
        for senha in ("", "x" * 1025):
            with self.assertRaises(ValueError):
                gerar_hash_senha(senha)


if __name__ == "__main__":
    unittest.main()
