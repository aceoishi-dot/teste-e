import socket
import json
import threading
import time
from queue import Queue, Empty


class TCPClient:
    def __init__(self, host, port):
        self.address = (host, port)
        self.queue = Queue()
        self.running = True
        self.connected = False
        self.sock = None
        
        # Thread para gerenciar a conexão e o envio (Não trava o semáforo)
        self.thread = threading.Thread(target=self._worker, daemon=True)
        self.thread.start()

    def _worker(self):
        """Thread que cuida da conexão e limpa a fila de mensagens."""
        while self.running:
            if not self.connected:
                try:
                    self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    self.sock.settimeout(5)
                    self.sock.connect(self.address)
                    self.connected = True
                    print(f"✅ Conectado ao Servidor Central em {self.address}")
                except Exception as e:
                    print(f"⚠️ Erro ao conectar no Central: {e}. Tentando em 5s...")
                    self.connected = False
                    time.sleep(5)
                    continue

            try:
                # Tenta pegar uma mensagem da fila (espera até 1s)
                msg = self.queue.get(timeout=1.0)
                # Adiciona \n para o Servidor Central saber onde termina o JSON
                raw_data = (json.dumps(msg) + "\n").encode('utf-8')
                self.sock.sendall(raw_data)
                self.queue.task_done()
            except Empty:
                # Fila vazia, envia um keep-alive ou apenas continua
                continue
            except Exception as e:
                print(f"❌ Conexão perdida com o Central: {e}")
                self.connected = False
                self.sock.close()

    def _enviar(self, msg):
        """Coloca a mensagem na fila de envio."""
        # Se a fila estiver ficando muito grande (ex: rede caiu por muito tempo), 
        # você pode optar por descartar mensagens antigas.
        if self.queue.qsize() < 1000:
            self.queue.put(msg)

    def enviar_infracao(self, sensor_id, velocidade):
        self._enviar({
            "type": "speeding",
            "sensor": sensor_id,
            "speed": round(velocidade, 2),
            "timestamp": time.time()
        })

    def enviar_telemetria(self, sensor1_data, sensor2_data):
        """Envia o reporte completo exigido a cada 2 segundos."""
        self._enviar({
            "type": "traffic_report",
            "sensors": [
                {"id": 1, "count": sensor1_data['count'], "avg_speed": sensor1_data['avg']},
                {"id": 2, "count": sensor2_data['count'], "avg_speed": sensor2_data['avg']}
            ]
        })

    def fechar(self):
        self.running = False
        if self.sock:
            self.sock.close()