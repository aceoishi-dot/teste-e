import socket
import json
import threading
import time
from queue import Queue, Empty


class TCPClient:
    def __init__(self, host, port):
        self.address = (host, port)
        self.queue = Queue()
        self.comandos = Queue()
        self.running = True
        self.connected = False
        self.sock = None

        self.thread = threading.Thread(target=self._worker, daemon=True)
        self.thread.start()

    def start_connection_thread(self):
        """Compatibilidade com dist_servidor.py — a thread já sobe no __init__."""
        pass

    def _worker(self):
        buffer = ""
        while self.running:
            if not self.connected:
                try:
                    self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    self.sock.settimeout(5)
                    self.sock.connect(self.address)
                    self.sock.settimeout(0.5)  # timeout curto para recv não bloquear
                    self.connected = True
                    print(f"✅ Conectado ao Servidor Central em {self.address}")
                except Exception as e:
                    print(f"⚠️ Erro ao conectar no Central: {e}. Tentando em 5s...")
                    self.connected = False
                    time.sleep(5)
                    continue

            # ── Envio ──────────────────────────────────────────────────────
            try:
                msg = self.queue.get(timeout=0.05)
                raw_data = (json.dumps(msg) + "\n").encode("utf-8")
                self.sock.sendall(raw_data)
                self.queue.task_done()
            except Empty:
                pass
            except Exception as e:
                print(f"❌ Erro no envio: {e}")
                self.connected = False
                self.sock.close()
                continue

            # ── Recepção de comandos do Central ───────────────────────────
            try:
                chunk = self.sock.recv(1024)
                if chunk:
                    buffer += chunk.decode("utf-8")
                    while "\n" in buffer:
                        linha, buffer = buffer.split("\n", 1)
                        if linha.strip():
                            try:
                                self.comandos.put(json.loads(linha))
                            except json.JSONDecodeError:
                                pass
            except socket.timeout:
                pass
            except Exception as e:
                print(f"❌ Erro na recepção: {e}")
                self.connected = False
                self.sock.close()

    # ── API pública ───────────────────────────────────────────────────────────

    def _enviar(self, msg):
        if self.queue.qsize() < 1000:
            self.queue.put(msg)

    def enviar_mensagem(self, tipo, dados):
        """Método genérico usado pelo dist_servidor.py."""
        payload = {"type": tipo}
        payload.update(dados)
        self._enviar(payload)

    def enviar_infracao(self, sensor_id, velocidade):
        self._enviar({
            "type": "speeding",
            "sensor": sensor_id,
            "speed": round(velocidade, 2),
            "timestamp": time.time()
        })

    def enviar_telemetria(self, sensor1_data, sensor2_data):
        self._enviar({
            "type": "traffic_report",
            "sensors": [
                {"id": 1, "count": sensor1_data["count"], "avg_speed": sensor1_data["avg"]},
                {"id": 2, "count": sensor2_data["count"], "avg_speed": sensor2_data["avg"]}
            ]
        })

    def ler_comando(self):
        """Retorna o próximo comando recebido do Central, ou None se não houver."""
        try:
            return self.comandos.get_nowait()
        except Empty:
            return None

    def fechar(self):
        self.running = False
        if self.sock:
            self.sock.close()