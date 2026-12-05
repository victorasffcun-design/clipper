"""Testes de infraestrutura Docker (Task 7)."""
import os


def test_dockerfile_exists():
    """Verifica que o Dockerfile existe no diretório raiz do projeto."""
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    dockerfile_path = os.path.join(project_root, "Dockerfile")
    assert os.path.isfile(dockerfile_path), f"Dockerfile não encontrado em {dockerfile_path}"
