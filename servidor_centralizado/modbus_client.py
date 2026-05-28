import serial
import time
import threading

# Slaves que usam little-endian para offset e quantity (quirk da ESP32 da rasp43)
_SLAVES_LITTLE_ENDIAN = {0x11, 0x12, 0x13, 0x14, 0x20}


class ModbusClient:

    def __init__(self, porta, baudrate=115200, matricula=None):
        """Inicializa a comunicação serial com a ESP32.

        :param porta: String com o caminho da porta (Ex: '/dev/ttyS0' no Linux)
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
    _CRC16_TABLE = [
        0x0000, 0xC0C1, 0xC181, 0x0140, 0xC301, 0x03C0, 0x0280, 0xC241,
        0xC601, 0x06C0, 0x0780, 0xC741, 0x0500, 0xC5C1, 0xC481, 0x0440,
        0xCC01, 0x0CC0, 0x0D80, 0xCD41, 0x0F00, 0xCFC1, 0xCE81, 0x0E40,
        0x0A00, 0xCAC1, 0xCB81, 0x0B40, 0xC901, 0x09C0, 0x0880, 0xC841,
        0xD801, 0x18C0, 0x1980, 0xD941, 0x1B00, 0xDBC1, 0xDA81, 0x1A40,
        0x1E00, 0xDEC1, 0xDF81, 0x1F40, 0xDD01, 0x1DC0, 0x1C80, 0xDC41,
        0x1400, 0xD4C1, 0xD581, 0x1540, 0xD701, 0x17C0, 0x1680, 0xD641,
        0xD201, 0x12C0, 0x1380, 0xD341, 0x1100, 0xD1C1, 0xD081, 0x1040,
        0xF001, 0x30C0, 0x3180, 0xF141, 0x3300, 0xF3C1, 0xF281, 0x3240,
        0x3600, 0xF6C1, 0xF781, 0x3740, 0xF501, 0x35C0, 0x3480, 0xF441,
        0x3C00, 0xFCC1, 0xFD81, 0x3D40, 0xFF01, 0x3FC0, 0x3E80, 0xFE41,
        0xFA01, 0x3AC0, 0x3B80, 0xFB41, 0x3900, 0xF9C1, 0xF881, 0x3840,
        0x2800, 0xE8C1, 0xE981, 0x2940, 0xEB01, 0x2BC0, 0x2A80, 0xEA41,
        0xEE01, 0x2EC0, 0x2F80, 0xEF41, 0x2D00, 0xEDC1, 0xEC81, 0x2C40,
        0xE401, 0x24C0, 0x2580, 0xE541, 0x2700, 0xE7C1, 0xE681, 0x2640,
        0x2200, 0xE2C1, 0xE381, 0x2340, 0xE101, 0x21C0, 0x2080, 0xE041,
        0xA001, 0x60C0, 0x6180, 0xA141, 0x6300, 0xA3C1, 0xA281, 0x6240,
        0x6600, 0xA6C1, 0xA781, 0x6740, 0xA501, 0x65C0, 0x6480, 0xA441,
        0x6C00, 0xACC1, 0xAD81, 0x6D40, 0xAF01, 0x6FC0, 0x6E80, 0xAE41,
        0xAA01, 0x6AC0, 0x6B80, 0xAB41, 0x6900, 0xA9C1, 0xA881, 0x6840,
        0x7800, 0xB8C1, 0xB981, 0x7940, 0xBB01, 0x7BC0, 0x7A80, 0xBA41,
        0xBE01, 0x7EC0, 0x7F80, 0xBF41, 0x7D00, 0xBDC1, 0xBC81, 0x7C40,
        0xB401, 0x74C0, 0x7580, 0xB541, 0x7700, 0xB7C1, 0xB681, 0x7640,
        0x7200, 0xB2C1, 0xB381, 0x7340, 0xB101, 0x71C0, 0x7080, 0xB041,
        0x5000, 0x90C1, 0x9181, 0x5140, 0x9301, 0x53C0, 0x5280, 0x9241,
        0x9601, 0x56C0, 0x5780, 0x9741, 0x5500, 0x95C1, 0x9481, 0x5440,
        0x9C01, 0x5CC0, 0x5D80, 0x9D41, 0x5F00, 0x9FC1, 0x9E81, 0x5E40,
        0x5A00, 0x9AC1, 0x9B81, 0x5B40, 0x9901, 0x59C0, 0x5880, 0x9841,
        0x8801, 0x48C0, 0x4980, 0x8941, 0x4B00, 0x8BC1, 0x8A81, 0x4A40,
        0x4E00, 0x8EC1, 0x8F81, 0x4F40, 0x8D01, 0x4DC0, 0x4C80, 0x8C41,
        0x4400, 0x84C1, 0x8581, 0x4540, 0x8701, 0x47C0, 0x4680, 0x8641,
        0x8201, 0x42C0, 0x4380, 0x8341, 0x4100, 0x81C1, 0x8081, 0x4040,
    ]

    def _calcular_crc(self, buffer: bytes) -> bytes:
        crc = 0
        for b in buffer:
            crc = ((crc & 0xFF00) >> 8) ^ self._CRC16_TABLE[(crc & 0x00FF) ^ b]
        return bytes([crc & 0xFF, (crc >> 8) & 0xFF])

    # ── Primitivas de I/O com tratamento de erro ──────────────────────────────

    def _escrever(self, frame: bytes) -> bool:
        """Envia bytes pela serial; retorna False e invalida a conexão em caso de erro."""
        try:
#            print(f"[TX] {frame.hex(' ')}")
            self._ser.write(frame)
            return True
        except (serial.SerialException, OSError) as e:
            print(f"❌ Erro ao escrever na serial: {e}")
            self._ser = None
            return False

    def _ler(self, n: int) -> bytes | None:
        try:
            dados = self._ser.read(n)
#            print(f"[DEBUG] Esperado: {n} bytes | Recebido: {len(dados)} bytes | Raw: {dados.hex(' ')}")
            if len(dados) < n:
                print(f"⚠️ Timeout/resposta incompleta")
                return None
            return dados
        except (serial.SerialException, OSError) as e:
            print(f"❌ Erro ao ler da serial: {e}")
            self._ser = None
            return None

    # ── Helpers de encoding ───────────────────────────────────────────────────

    @staticmethod
    def _encode_word(value: int, little_endian: bool) -> tuple:
        """Retorna (hi, lo) ou (lo, hi) dependendo do endianness."""
        hi = (value >> 8) & 0xFF
        lo = value & 0xFF
        return (lo, hi) if little_endian else (hi, lo)

    # ── API pública ───────────────────────────────────────────────────────────

    def read_holding_registers(self, slave, offset, quantity):
        with self._lock:
            if not self._garantir_conexao():
                return None

            le = slave in _SLAVES_LITTLE_ENDIAN
            off_hi, off_lo = self._encode_word(offset, le)
            qty_hi, qty_lo = self._encode_word(quantity, le)

            frame = bytearray([
                slave, 0x03,
                off_hi, off_lo,
                qty_hi, qty_lo,
            ])
            for digito in self.matricula:
                frame.append(int(digito))
            frame.extend(self._calcular_crc(frame))

            self._ser.reset_input_buffer()
            if not self._escrever(bytes(frame)):
                self._reconectar()
                return None

            # lê primeiros 3 bytes para checar se é erro
            cabecalho = self._ser.read(3)
            if len(cabecalho) < 3:
                return None

            # resposta de erro: bit 7 do byte de função setado
            if cabecalho[1] & 0x80:
                self._ser.read(2)  # consome o CRC
                print(f"⚠️ Erro MODBUS código: {cabecalho[2]:02X}")
                return None

            # resposta normal: lê o resto
            n_dados = cabecalho[2]
            resto = self._ser.read(n_dados + 2)
            resposta = cabecalho + resto
            crc_recebido = resposta[-2:]
            crc_calculado = self._calcular_crc(resposta[:-2])
            if crc_recebido != crc_calculado:
                print("⚠️ CRC da resposta não confere.")
                return None

            valores = []
            for i in range(0, n_dados, 2):
                valores.append((resto[i] << 8) | resto[i+1])
            return valores

    def write_multiple_registers(self, slave, offset, values):
        """Função 0x10: Escreve em múltiplos registradores."""
        with self._lock:
            if not self._garantir_conexao():
                return False

            quantity   = len(values)
            byte_count = quantity * 2

            le = slave in _SLAVES_LITTLE_ENDIAN
            off_hi, off_lo = self._encode_word(offset, le)
            qty_hi, qty_lo = self._encode_word(quantity, le)

            frame = bytearray([
                slave,
                0x10,
                off_hi, off_lo,
                qty_hi, qty_lo,
                byte_count,
            ])

            for val in values:
                frame.append((val >> 8) & 0xFF)
                frame.append(val & 0xFF)
            for digito in self.matricula:
                frame.append(int(digito))
            frame.extend(self._calcular_crc(frame))

            self._ser.reset_input_buffer()

            if not self._escrever(bytes(frame)):
                self._reconectar()
                return False

            # lê primeiros 2 bytes
            cabecalho = self._ler(2)

            if cabecalho is None:
                self._reconectar()
                return False

            # resposta de erro MODBUS
            if cabecalho[1] & 0x80:
                erro = self._ler(3)  # código + CRC
                print(f"⚠️ Erro MODBUS write: {erro.hex(' ')}")
                return False

            # resposta normal:
            # offset_hi offset_lo qty_hi qty_lo crc_lo crc_hi
            resto = self._ler(6)

            if resto is None:
                self._reconectar()
                return False

            resposta = cabecalho + resto

            print(f"[RX WRITE] {resposta.hex(' ')}")

            return True

    def fechar(self):
        """Fecha a conexão serial de forma limpa."""
        with self._lock:
            if self._ser and self._ser.is_open:
                self._ser.close()
                print("🔌 Conexão serial encerrada.")