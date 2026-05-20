import socket
import threading
import json
from event_logger import salvar_multa


class TCPServer:

    def __init__(self, host="0.0.0.0", port=5000):
        self.host = host
        self.port = port
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # Permite reutilizar a porta imediatamente se o servidor reiniciar
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        # Estado global para monitoramento (opcional, para a interface)
        self.dados_cruzamentos = {}
        self.lock = threading.Lock()

    def run(self):
        self.server.bind((self.host, self.port))
        self.server.listen(5)
        print(f"📡 Central escutando em {self.host}:{self.port} e aguardando conexões...")

        while True:
            # O accept() bloqueia aqui até um cruzamento se conectar
            conn, addr = self.server.accept()
            print(f"🔌 Novo cruzamento conectado vindo de: {addr}")

            # 🔥 SOLUÇÃO 1: Cria uma thread dedicada para este cruzamento.
            # Isso libera o loop principal para voltar imediatamente ao accept() e aceitar o outro cruzamento!
            cliente_thread = threading.Thread(
                target=self._handle_client, 
                args=(conn, addr), 
                daemon=True
            )
            cliente_thread.start()

    def _handle_client(self, conn, addr):
        """Roda em uma thread exclusiva para cada cruzamento conectado."""
        buffer = ""
        try:
            while True:
                # Lê blocos de 1024 bytes
                data = conn.recv(1024)
                if not data:
                    break # Conexão fechada de forma limpa pelo distribuído

                # Decodifica e joga no acumulador de string
                buffer += data.decode('utf-8')

                # 🔥 SOLUÇÃO 2: Separa os JSONs que vieram colados quebrando por linha (\n)
                while "\n" in buffer:
                    linha, buffer = buffer.split("\n", 1)
                    if linha.strip():
                        try:
                            msg = json.loads(linha)
                            self.processar(msg)
                        except json.JSONDecodeError as e:
                            print(f"⚠️ Erro ao decodificar pacote JSON: {e}")
                            continue
        except (ConnectionResetError, BrokenPipeError):
            print(f"⚠️ Conexão perdida abruptamente com o cruzamento {addr}")
        finally:
            conn.close()
            print(f"🔌 Conexão encerrada e socket liberado para {addr}")

    def processar(self, msg):
        print(f"📥 Mensagem recebida: {msg}")

        # Mantém compatibilidade com o formato enviado pelo seu TCPClient
        msg_type = msg.get("type")
        
        if msg_type == "speeding" or msg_type == "INFRAÇÃO":
            sensor = msg.get("sensor")
            speed = msg.get("speed") or msg.get("value")
            
            print(f"⚠️ Alerta de Velocidade! Sensor: {sensor} | Velocidade: {speed} km/h")
            
            # Executa a sua função de log (salva no arquivo de multas)
            salvar_multa(sensor, speed)
            
            # 🔥 LOCAL IDEAL PARA O MODBUS:
            # Aqui você intercepta o evento para disparar o comando para a ESP32!
            # self.disparar_foto_modbus(sensor)

        elif msg_type == "traffic" or msg_type == "TELEMETRIA":
            # Aqui você trata os relatórios de contagem a cada 2 segundos
            pass