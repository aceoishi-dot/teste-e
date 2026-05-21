import serial
import time
import threading


class ModbusClient:

    def __init__(self, porta, baudrate=9600, matricula=None):
        """Inicializa a comunicação serial com a ESP32.

        :param porta: String com o caminho da porta (Ex: '/dev/ttyUSB0' no Linux)
        :param matricula: Lista com os 6 últimos dígitos da matrícula [d1, d2, d3, d4, d5, d6]
        """
        self._porta = porta
        self._baudrate = baudrate
        self.matricula = matricula if matricula else [0, 0, 0, 0, 0, 0]

        self._lock = threading.Lock()
        self._ser = None
        self._conectar()

    # ── Conexão / Reconexão ───────────────────────────────────────────────────

    def _conectar(self):
        """Abre (ou reabre) a porta serial. Retorna True se bem-sucedido."""
        try:
            if self._ser and self._ser.is_open:
                self._ser.close()
        except Exception:
            pass

        try:
            self._ser = serial.Serial(
                port=self._porta,
                baudrate=self._baudrate,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                timeout=0.5,
            )
            print(f"🔌 Serial conectada: {self._porta} @ {self._baudrate} bps")
            return True
        except serial.SerialException as e:
            print(f"⚠️ Falha ao abrir {self._porta}: {e}. Tentando novamente...")
            self._ser = None
            return False

    def _reconectar(self, tentativas=3, espera=1.0):
        """Tenta reconectar até `tentativas` vezes, aguardando `espera` segundos entre elas."""
        for i in range(1, tentativas + 1):
            print(f"🔄 Tentativa de reconexão {i}/{tentativas}...")
            if self._conectar():
                return True
            time.sleep(espera)
        print("❌ Reconexão falhou após todas as tentativas.")
        return False

    def _garantir_conexao(self):
        """Verifica se a porta está aberta; reconecta se necessário."""
        if self._ser and self._ser.is_open:
            return True
        return self._reconectar()

    # ── CRC-16 ────────────────────────────────────────────────────────────────

    def _calcular_crc(self, buffer: bytes) -> bytes:
        """Calcula o CRC-16 padrão MODBUS (Polinômio 0xA001)."""
        crc = 0xFFFF
        for pos in buffer:
            crc ^= pos
            for _ in range(8):
                if crc & 0x0001:
                    crc >>= 1
                    crc ^= 0xA001
                else:
                    crc >>= 1
        return bytes([crc & 0xFF, (crc >> 8) & 0xFF])

    # ── Primitivas de I/O com tratamento de erro ──────────────────────────────

    def _escrever(self, frame: bytes) -> bool:
        """Envia bytes pela serial; retorna False e invalida a conexão em caso de erro."""
        try:
            self._ser.write(frame)
            return True
        except (serial.SerialException, OSError) as e:
            print(f"❌ Erro ao escrever na serial: {e}")
            self._ser = None
            return False

    def _ler(self, n: int) -> bytes | None:
        """Lê exatamente `n` bytes; retorna None e invalida a conexão em caso de erro/timeout."""
        try:
            dados = self._ser.read(n)
            if len(dados) < n:
                print(f"⚠️ Timeout/resposta incompleta: esperado {n} bytes, recebido {len(dados)}.")
                return None
            return dados
        except (serial.SerialException, OSError) as e:
            print(f"❌ Erro ao ler da serial: {e}")
            self._ser = None
            return None

    # ── API pública ───────────────────────────────────────────────────────────

    def read_holding_registers(self, slave, offset, quantity):
        """Função 0x03: Lê registradores da ESP32."""
        with self._lock:
            if not self._garantir_conexao():
                return None

            frame = bytearray([
                slave,
                0x03,
                (offset >> 8) & 0xFF,
                offset & 0xFF,
                (quantity >> 8) & 0xFF,
                quantity & 0xFF,
            ])
            for digito in self.matricula:
                frame.append(int(digito))
            frame.extend(self._calcular_crc(frame))

            if not self._escrever(bytes(frame)):
                self._reconectar()
                return None

            # 3 bytes cabeçalho + dados + 6 matrícula + 2 CRC
            tamanho_resposta = 3 + (quantity * 2) + 6 + 2
            resposta = self._ler(tamanho_resposta)
            if resposta is None:
                self._reconectar()
                return None

            crc_recebido  = resposta[-2:]
            crc_calculado = self._calcular_crc(resposta[:-2])
            if crc_recebido != crc_calculado:
                print("⚠️ CRC da resposta não confere. Dados corrompidos.")
                return None

            valores = []
            dados_puros = resposta[3 : 3 + (quantity * 2)]
            for i in range(0, len(dados_puros), 2):
                valores.append((dados_puros[i] << 8) | dados_puros[i + 1])
            return valores

    def write_multiple_registers(self, slave, offset, values):
        """Função 0x10: Escreve em múltiplos registradores."""
        with self._lock:
            if not self._garantir_conexao():
                return False

            quantity   = len(values)
            byte_count = quantity * 2

            frame = bytearray([
                slave,
                0x10,
                (offset >> 8) & 0xFF,
                offset & 0xFF,
                (quantity >> 8) & 0xFF,
                quantity & 0xFF,
                byte_count,
            ])
            for val in values:
                frame.append((val >> 8) & 0xFF)
                frame.append(val & 0xFF)
            for digito in self.matricula:
                frame.append(int(digito))
            frame.extend(self._calcular_crc(frame))

            if not self._escrever(bytes(frame)):
                self._reconectar()
                return False

            # 6 bytes de confirmação + 6 matrícula + 2 CRC
            tamanho_resposta = 6 + 6 + 2
            resposta = self._ler(tamanho_resposta)
            if resposta is None:
                self._reconectar()
                return False

            return True

    def fechar(self):
        """Fecha a conexão serial de forma limpa."""
        with self._lock:
            if self._ser and self._ser.is_open:
                self._ser.close()
                print("🔌 Conexão serial encerrada.")