import socket
import threading
import json
from event_logger import salvar_multa


class TCPServer:

    def __init__(self, host="0.0.0.0", port=5000, camera_controller=None):
        self.host = host
        self.port = port
        self.camera = camera_controller  # injetado pelo central_server.py (opcional)

        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        self.dados_cruzamentos = {}
        self.lock = threading.Lock()

    def run(self):
        self.server.bind((self.host, self.port))
        self.server.listen(5)
        print(f"📡 Central escutando em {self.host}:{self.port}...")

        while True:
            conn, addr = self.server.accept()
            print(f"🔌 Novo cruzamento conectado: {addr}")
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
            conn.close()
            print(f"🔌 Conexão encerrada: {addr}")

    def processar(self, msg):
        print(f"📥 Mensagem recebida: {msg}")

        msg_type = msg.get("type")

        if msg_type in ("speeding", "INFRAÇÃO"):
            sensor = msg.get("sensor") or msg.get("sensor_id")
            speed  = msg.get("speed")  or msg.get("velocidade_kmh") or msg.get("value")

            print(f"⚠️ Infração! Sensor: {sensor} | Velocidade: {speed} km/h")
            salvar_multa(sensor, speed)

            if self.camera:
                self.camera.disparar()

        elif msg_type in ("traffic", "TELEMETRIA", "traffic_report"):
            cruzamento = msg.get("cruzamento", "?")
            with self.lock:
                self.dados_cruzamentos[cruzamento] = msg