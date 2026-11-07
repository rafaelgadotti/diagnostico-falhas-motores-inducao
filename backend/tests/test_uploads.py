import pytest


@pytest.fixture()
def arquivo(uploads):
    pasta = uploads / "7"
    pasta.mkdir()
    (pasta / "foto.jpg").write_bytes(b"conteudo-ficticio")
    # Um arquivo FORA de uploads/, que nunca pode ser servido.
    (uploads.parent / "segredo.txt").write_text("nao pode vazar")
    return "uploads/7/foto.jpg"


def test_sem_token_da_401(client, arquivo):
    assert client.get(f"/{arquivo}").status_code == 401


def test_com_token_da_200(client, arquivo, h_tecnico):
    r = client.get(f"/{arquivo}", headers=h_tecnico)
    assert r.status_code == 200 and r.content == b"conteudo-ficticio"


def test_inexistente_da_404(client, arquivo, h_analista):
    assert client.get("/uploads/7/nao-existe.jpg", headers=h_analista).status_code == 404
    assert client.get("/uploads/7", headers=h_analista).status_code == 404  # pasta não é arquivo


@pytest.mark.parametrize(
    "caminho",
    [
        "/uploads/..%2Fsegredo.txt",
        "/uploads/%2e%2e/segredo.txt",
        "/uploads/7/..%2F..%2Fsegredo.txt",
        "/uploads/7/..%5C..%5Csegredo.txt",
        "/uploads/C:%5CWindows%5Cwin.ini",
        "/uploads/%2Fetc%2Fpasswd",
    ],
)
def test_caminho_fora_de_uploads_e_recusado(client, arquivo, h_admin, caminho):
    r = client.get(caminho, headers=h_admin)
    assert r.status_code == 400, r.status_code
    assert b"nao pode vazar" not in r.content
