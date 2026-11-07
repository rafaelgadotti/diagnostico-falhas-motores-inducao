import models

S = models.StatusOcorrencia


def corpo(tipo, procedente=False):
    return {"tipo_falha_id": tipo.id, "garantia_procedente": procedente, "desfecho": "reembolso"}


def test_laudos_sem_token_da_401(client):
    assert client.get("/laudos").status_code == 401


def test_laudos_lista_e_busca(client, motor, nova_ocorrencia, h_analista, h_tecnico, tipos):
    o1, o2 = nova_ocorrencia(), nova_ocorrencia()
    l1 = client.post(f"/ocorrencias/{o1.id}/laudo", json=corpo(tipos["Rolamento"]), headers=h_analista).json()
    l2 = client.post(f"/ocorrencias/{o2.id}/laudo", json=corpo(tipos["Bobinagem/Estator"], True), headers=h_analista).json()

    r = client.get("/laudos", headers=h_tecnico)  # qualquer perfil logado lê
    assert r.status_code == 200
    numeros = [i["numero_laudo"] for i in r.json()]
    # mais recente primeiro
    assert numeros.index(l2["numero_laudo"]) < numeros.index(l1["numero_laudo"])
    item = next(i for i in r.json() if i["numero_laudo"] == l1["numero_laudo"])
    assert item == {
        "numero_laudo": l1["numero_laudo"],
        "data_emissao": l1["data_emissao"],
        "ocorrencia_id": o1.id,
        "codigo_produto_famac": "9000.0001",
        "numero_op": motor.numero_op,
        "tipo_falha": "Rolamento",
        "garantia_procedente": False,
        "desfecho": "reembolso",
        "analista": l1["analista"]["nome"],
        "tem_pdf": True,
    }
    assert next(i for i in r.json() if i["numero_laudo"] == l2["numero_laudo"])["tem_pdf"] is False

    def busca(q):
        return {i["numero_laudo"] for i in client.get("/laudos", params={"q": q}, headers=h_analista).json()}

    assert busca(l1["numero_laudo"]) == {l1["numero_laudo"]}
    assert {l1["numero_laudo"], l2["numero_laudo"]} <= busca(motor.numero_op)
    # código da bomba com ou sem ponto
    assert {l1["numero_laudo"], l2["numero_laudo"]} <= busca("90000001")
    assert {l1["numero_laudo"], l2["numero_laudo"]} <= busca("9000.0001")
    # curingas do LIKE são tratados como texto
    assert busca("%") == set()
