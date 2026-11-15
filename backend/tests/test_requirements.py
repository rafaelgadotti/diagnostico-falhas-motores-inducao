"""requirements-cpu.txt deve ser o requirements.txt com só o PyTorch trocado pela variante sem CUDA."""

from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]


def _pacotes(nome: str) -> list[str]:
    linhas = (BACKEND / nome).read_text(encoding="utf-8").splitlines()
    return [linha.strip() for linha in linhas if linha.strip() and not linha.lstrip().startswith("#")]


def test_requirements_cpu_so_troca_o_torch():
    gpu, cpu = _pacotes("requirements.txt"), _pacotes("requirements-cpu.txt")
    troca = {"torch==2.5.1+cu121": "torch==2.5.1", "torchvision==0.20.1+cu121": "torchvision==0.20.1"}
    assert [troca.get(p, p) for p in gpu] == cpu
    assert not any("+cu" in p or "cuda" in p.lower() for p in cpu)
