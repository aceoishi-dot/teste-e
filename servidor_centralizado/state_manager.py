import json
import os
import threading

ARQUIVO_ESTADO = "estado.json"

_lock = threading.Lock()


def salvar_estado(dados_cruzamentos, modo_noturno=False, emergencia_ativa=False):
    """Persiste o estado atual em arquivo JSON."""
    estado = {
        "modo_noturno":      modo_noturno,
        "emergencia_ativa":  emergencia_ativa,
        "dados_cruzamentos": dados_cruzamentos,
    }
    with _lock:
        try:
            with open(ARQUIVO_ESTADO, "w", encoding="utf-8") as f:
                json.dump(estado, f, indent=2)
        except IOError as e:
            print(f"⚠️ Erro ao salvar estado: {e}")


def carregar_estado():
    """Carrega o estado salvo. Retorna dict vazio se não existir."""
    if not os.path.exists(ARQUIVO_ESTADO):
        return {}
    with _lock:
        try:
            with open(ARQUIVO_ESTADO, "r", encoding="utf-8") as f:
                return json.load(f)
        except (IOError, json.JSONDecodeError) as e:
            print(f"⚠️ Erro ao carregar estado: {e}")
            return {}