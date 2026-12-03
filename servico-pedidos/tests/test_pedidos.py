"""Testes automatizados do microsservico de Pedidos (unitarios e de API)."""
from datetime import time

import pytest

from app.main import calcular_total, create_app, robo_pode_operar


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


PEDIDO_VALIDO = {
    "franquia": "uberlandia-01",
    "itens": [{"produto": "byte-classico", "quantidade": 2},
              {"produto": "refri-cloud", "quantidade": 1}],
}


# ------------------------------------------------------------ testes unitarios
def test_calcular_total_soma_itens():
    assert calcular_total(PEDIDO_VALIDO["itens"]) == 68.70


def test_calcular_total_rejeita_produto_inexistente():
    with pytest.raises(ValueError):
        calcular_total([{"produto": "pizza", "quantidade": 1}])


def test_calcular_total_rejeita_quantidade_invalida():
    with pytest.raises(ValueError):
        calcular_total([{"produto": "byte-duplo", "quantidade": 0}])


def test_calcular_total_rejeita_pedido_vazio():
    with pytest.raises(ValueError):
        calcular_total([])


@pytest.mark.parametrize("hora,esperado", [
    (time(12, 0), True),    # horario de almoco
    (time(10, 0), True),    # abertura
    (time(23, 0), True),    # fechamento
    (time(3, 0), False),    # madrugada -> bloqueado
    (time(9, 59), False),   # antes de abrir
])
def test_janela_de_operacao_dos_robos(hora, esperado):
    assert robo_pode_operar(hora) is esperado


# ---------------------------------------------------------------- testes de API
def test_health(client):
    resposta = client.get("/health")
    assert resposta.status_code == 200
    assert resposta.get_json()["status"] == "ok"


def test_criar_e_consultar_pedido(client):
    criado = client.post("/api/v1/pedidos", json=PEDIDO_VALIDO)
    assert criado.status_code == 201
    pedido = criado.get_json()
    assert pedido["status"] == "RECEBIDO"
    assert pedido["total"] == 68.70

    consulta = client.get(f"/api/v1/pedidos/{pedido['id']}")
    assert consulta.status_code == 200
    assert consulta.get_json()["id"] == pedido["id"]


def test_pedido_invalido_retorna_400(client):
    resposta = client.post("/api/v1/pedidos", json={"itens": [{"produto": "xyz"}]})
    assert resposta.status_code == 400


def test_pedido_inexistente_retorna_404(client):
    assert client.get("/api/v1/pedidos/nao-existe").status_code == 404


def test_idempotencia_impede_pedido_duplicado(client):
    cabecalho = {"Idempotency-Key": "totem-07-pedido-123"}
    primeiro = client.post("/api/v1/pedidos", json=PEDIDO_VALIDO, headers=cabecalho)
    segundo = client.post("/api/v1/pedidos", json=PEDIDO_VALIDO, headers=cabecalho)
    assert primeiro.status_code == 201
    assert segundo.status_code == 200
    assert primeiro.get_json()["id"] == segundo.get_json()["id"]
    metricas = client.get("/metrics").get_data(as_text=True)
    assert "byteburguer_pedidos_criados 1" in metricas
    assert "byteburguer_pedidos_duplicados_bloqueados 1" in metricas


def test_atualizar_status(client):
    pedido = client.post("/api/v1/pedidos", json=PEDIDO_VALIDO).get_json()
    resposta = client.patch(f"/api/v1/pedidos/{pedido['id']}/status",
                            json={"status": "PRONTO"})
    assert resposta.status_code == 200
    assert resposta.get_json()["status"] == "PRONTO"


def test_status_invalido_retorna_400(client):
    pedido = client.post("/api/v1/pedidos", json=PEDIDO_VALIDO).get_json()
    resposta = client.patch(f"/api/v1/pedidos/{pedido['id']}/status",
                            json={"status": "FRITANDO_DEMAIS"})
    assert resposta.status_code == 400


def test_robo_bloqueado_de_madrugada():
    app = create_app()
    app.config["HORA_ATUAL"] = time(3, 0)
    client = app.test_client()
    pedido = client.post("/api/v1/pedidos", json=PEDIDO_VALIDO).get_json()
    resposta = client.post(f"/api/v1/pedidos/{pedido['id']}/enviar-cozinha")
    assert resposta.status_code == 403
    assert "byteburguer_comandos_robo_bloqueados 1" in client.get("/metrics").get_data(as_text=True)


def test_robo_liberado_no_horario():
    app = create_app()
    app.config["HORA_ATUAL"] = time(12, 30)
    client = app.test_client()
    pedido = client.post("/api/v1/pedidos", json=PEDIDO_VALIDO).get_json()
    resposta = client.post(f"/api/v1/pedidos/{pedido['id']}/enviar-cozinha")
    assert resposta.status_code == 200
    assert resposta.get_json()["status"] == "EM_PREPARO"


def test_milkshake_no_cardapio():
    assert calcular_total([{"produto": "milkshake-quantico", "quantidade": 2}]) == 31.80
    