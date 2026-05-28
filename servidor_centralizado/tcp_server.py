import socket
import threading
import json
import time
import sys
import os

raiz_do_projeto = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if raiz_do_projeto not in sys.path:
    sys.path.append(raiz_do_projeto)

from event_logger import salvar_multa
from state_manager import salvar_estado, carregar_estado
from shared.protocol import (
    MSG_SPEEDING, MSG_TRAFFIC,
    MSG_NIGHT_MODE, MSG_EMERGENCY, MSG_EMERGENCY_END, MSG_SET_SEMAFORO,
)

class TCPServer:

    def __init__(self, host="0.0.0.0", port=5000, camera_controller=None):
        self.host = host
        self.port = port
        self.camera = camera_controller

        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        self.dados_cruzamentos = {}
        self.lock = threading.Lock()

        self._clientes = []
        self._clientes_lock = threading.Lock()
        self.modo_noturno     = False
        self.emergencia_ativa = False

        estado = carregar_estado()
        if estado:
            self.dados_cruzamentos = estado.get("dados_cruzamentos", {})
            self.modo_noturno      = estado.get("modo_noturno", False)
            self.emergencia_ativa  = estado.get("emergencia_ativa", False)
            print(f"♻️  Estado restaurado: noturno={self.modo_noturno} emergencia={self.emergencia_ativa}")

    def run(self):
        self.server.bind((self.host, self.port))
        self.server.listen(5)
        print(f"📡 Central escutando em {self.host}:{self.port}...")

        while True:
            conn, addr = self.server.accept()
            print(f"🔌 Novo cruzamento conectado: {addr}")
            with self._clientes_lock:
                self._clientes.append(conn)
            threading.Thread(
                target=self._handle_client,
                args=(conn, addr),
                daemon=True
            ).start()

    def _handle_client(self, conn, addr):
        buffer = ""
        try:
            while True:
                data = conn.recv(1024)
                if not data:
                    break
                buffer += data.decode("utf-8")
                while "\n" in buffer:
                    linha, buffer = buffer.split("\n", 1)
                    if linha.strip():
                        try:
                            self.processar(json.loads(linha))
                        except json.JSONDecodeError as e:
                            print(f"⚠️ JSON inválido: {e}")
        except (ConnectionResetError, BrokenPipeError):
            print(f"⚠️ Conexão perdida com {addr}")
        finally:
            with self._clientes_lock:
                if conn in self._clientes:
                    self._clientes.remove(conn)
            conn.close()
            print(f"🔌 Conexão encerrada: {addr}")

    def enviar_comando(self, tipo, dados=None):
        """Envia um comando para todos os cruzamentos conectados."""
        payload = {"type": tipo}
        if dados:
            payload.update(dados)
        raw = (json.dumps(payload) + "\n").encode("utf-8")

        with self._clientes_lock:
            mortos = []
            for conn in self._clientes:
                try:
                    conn.sendall(raw)
                except Exception as e:
                    print(f"⚠️ Falha ao enviar comando para cliente: {e}")
                    mortos.append(conn)
            for conn in mortos:
                self._clientes.remove(conn)

    def set_modo_noturno(self, status: bool):
        self.modo_noturno = status
        self.enviar_comando(MSG_NIGHT_MODE, {"status": status})
        self._persistir()

    def set_semaforo(self, cruzamento_id: int, estado: int):
        self.enviar_comando(MSG_SET_SEMAFORO, {
            "cruzamento_id": cruzamento_id,
            "estado":        estado,
        })

    def set_emergencia(self, pista_afetada):
        self.emergencia_ativa = True
        self.enviar_comando(MSG_EMERGENCY, {"pista_afetada": pista_afetada})
        self._persistir()

    def _persistir(self):
        with self.lock:
            dados = dict(self.dados_cruzamentos)
        salvar_estado(dados, self.modo_noturno, self.emergencia_ativa)

    def processar(self, msg):
#        print(f"📥 Mensagem recebida: {msg}")
        msg_type = msg.get("type")

        if msg_type in (MSG_SPEEDING, "INFRAÇÃO"):
            sensor     = msg.get("sensor") or msg.get("sensor_id")
            speed      = msg.get("speed") or msg.get("velocidade_kmh") or msg.get("value")
            cruzamento = msg.get("cruzamento", "?")
            print(f"⚠️ Infração! Sensor: {sensor} | Velocidade: {speed} km/h")

            resultado = None
            if self.camera:
                resultado = self.camera.disparar(sensor)

            placa     = resultado["placa"]     if resultado else "DESCONHECIDA"
            confianca = resultado["confianca"] if resultado else 0
            slave     = resultado["slave"]     if resultado else 0

            salvar_multa(cruzamento, sensor, speed, slave, placa, confianca)

        elif msg_type in (MSG_TRAFFIC, "traffic", "TELEMETRIA"):
            cruzamento = msg.get("cruzamento", "?")
            with self.lock:
                self.dados_cruzamentos[cruzamento] = msg
            self._persistir()

        elif msg_type == MSG_EMERGENCY_END:
            # Atualiza estado interno e propaga o encerramento a todos os distribuídos
            self.emergencia_ativa = False
            self._persistir()
            self.enviar_comando(MSG_EMERGENCY_END, {})
            print("Emergência encerrada — broadcast enviado aos cruzamentos.")