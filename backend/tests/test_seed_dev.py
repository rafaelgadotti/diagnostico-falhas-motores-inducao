import seed_dev


def test_banco_novo_sem_ocorrencias_insere_tipos_e_pula_evidencias(db, monkeypatch):
    monkeypatch.setattr(seed_dev, "tabela_vazia", lambda _db, _modelo: True)
    monkeypatch.setattr(seed_dev, "EVIDENCIAS", [(999_999_901, "uploads/x.jpg"), (999_999_902, "uploads/y.jpg")])
    tipos, evidencias = seed_dev.semear(db)
    assert tipos == len(seed_dev.TIPOS_FALHA)
    assert evidencias == 0


def test_evidencia_de_exemplo_entra_quando_a_ocorrencia_existe(db, nova_ocorrencia, monkeypatch):
    o = nova_ocorrencia()
    monkeypatch.setattr(seed_dev, "tabela_vazia", lambda _db, modelo: modelo is seed_dev.models.Evidencia)
    monkeypatch.setattr(seed_dev, "EVIDENCIAS", [(o.id, "uploads/x.jpg"), (999_999_903, "uploads/y.jpg")])
    tipos, evidencias = seed_dev.semear(db)
    assert (tipos, evidencias) == (0, 1)
