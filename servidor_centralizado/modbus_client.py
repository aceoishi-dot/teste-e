import serial
import time


class ModbusClient:

    def __init__(self, porta, baudrate=9600, matricula=None):
        """ Inicializa a comunicação serial com a ESP32.
        
        :param porta: String com o caminho da porta (Ex: '/dev/ttyUSB0' no Linux)
        :param matricula: Lista com os 6 últimos dígitos da matrícula [d1, d2, d3, d4, d5, d6]
        """
        # Configurações padrão do MODBUS RTU: 8 bits de dados, sem paridade, 1 stop bit
        self.ser = serial.Serial(
            port=porta,
            baudrate=baudrate,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=1.0
        )
        
        # Se não passar matrícula, usa um padrão (Substitua pelos seus dígitos reais!)
        # Exemplo: Se sua matrícula termina em 21104356 -> usar [1, 0, 4, 3, 5, 6]
        self.matricula = matricula if matricula else [0, 0, 0, 0, 0, 0]

    def _calcular_crc(self, buffer: bytes) -> bytes:
        """Calcula o CRC-16 padrão MODBUS (Polinômio 0xA001)."""
        crc = 0xFFFF
        for pos in buffer:
            crc ^= pos
            for _ in range(8):
                if (crc & 0x0001) != 0:
                    crc >>= 1
                    crc ^= 0xA001
                else:
                    crc >>= 1
        # Retorna o CRC em formato Little Endian (Byte menos significativo primeiro)
        return bytes([crc & 0xFF, (crc >> 8) & 0xFF])

    def read_holding_registers(self, slave, offset, quantity):
        """Função 0x03: Lê registradores da ESP32 (como estado dos sensores)."""
        # 1. Monta o cabeçalho padrão MODBUS RTU para a Função 0x03
        frame = bytearray([
            slave,          # ID do dispositivo escravo
            0x03,           # Código da Função: Read Holding Registers
            (offset >> 8) & 0xFF,  # Endereço inicial (High Byte)
            offset & 0xFF,         # Endereço inicial (Low Byte)
            (quantity >> 8) & 0xFF, # Quantidade de registradores (High Byte)
            quantity & 0xFF         # Quantidade de registradores (Low Byte)
        ])
        
        # 2. 🔥 O REQUISITO CRÍTICO: Injeta os 6 dígitos da matrícula como bytes crus
        for digito in self.matricula:
            frame.append(int(digito))
            
        # 3. Calcula o CRC sobre o pacote inteiro (incluindo a matrícula) e anexa no fim
        crc = self._calcular_crc(frame)
        frame.extend(crc)

        # 4. Envia o frame pela serial e aguarda a resposta
        self.ser.write(frame)
        
        # A ESP32 deve responder: [Slave] [Função] [Byte Count] [Dados...] [Matrícula] [CRC]
        # Tamanho esperado: 3 bytes de cabeçalho + (quantity * 2) bytes de dados + 6 bytes matrícula + 2 bytes CRC
        tamanho_resposta = 3 + (quantity * 2) + 6 + 2
        resposta = self.ser.read(tamanho_resposta)
        
        if len(resposta) < tamanho_resposta:
            print("⚠️ Erro: Timeout ou resposta incompleta da ESP32.")
            return None
            
        # Validação simples do CRC da resposta (opcional, mas altamente recomendável para a nota)
        crc_recebido = resposta[-2:]
        crc_calculado = self._calcular_crc(resposta[:-2])
        if crc_recebido != crc_calculado:
            print("⚠️ Erro: CRC da resposta não bate. Dados corrompidos.")
            return None

        # Extrai os valores dos registradores (cada registrador tem 2 bytes / 16 bits)
        valores = []
        dados_puros = resposta[3 : 3 + (quantity * 2)]
        for i in range(0, len(dados_puros), 2):
            val = (dados_puros[i] << 8) | dados_puros[i+1]
            valores.append(val)
            
        return valores

    def write_multiple_registers(self, slave, offset, values):
        """Função 0x10 (16 em decimal): Escreve em múltiplos registradores (Ex: Disparar Câmera)."""
        quantity = len(values)
        byte_count = quantity * 2
        
        # 1. Monta o cabeçalho padrão da Função 0x10
        frame = bytearray([
            slave,                  # ID do dispositivo escravo
            0x10,                   # Código da Função: Write Multiple Registers
            (offset >> 8) & 0xFF,   # Endereço inicial (High Byte)
            offset & 0xFF,          # Endereço inicial (Low Byte)
            (quantity >> 8) & 0xFF, # Quantidade de registradores (High Byte)
            quantity & 0xFF,        # Quantidade de registradores (Low Byte)
            byte_count              # Quantidade de bytes de dados que virão a seguir
        ])
        
        # 2. Insere os valores dos registradores no frame (convertendo para 16 bits cada)
        for val in values:
            frame.append((val >> 8) & 0xFF)
            frame.append(val & 0xFF)
            
        # 3. 🔥 O REQUISITO CRÍTICO: Injeta os 6 dígitos da matrícula antes do CRC
        for digito in self.matricula:
            frame.append(int(digito))
            
        # 4. Calcula e anexa o CRC
        crc = self._calcular_crc(frame)
        frame.extend(crc)

        # 5. Transmite
        self.ser.write(frame)
        
        # Resposta padrão esperada da Função 0x10: [Slave] [0x10] [Offset High] [Offset Low] [Quant High] [Quant Low] [Matrícula] [CRC]
        tamanho_resposta = 6 + 6 + 2
        resposta = self.ser.read(tamanho_resposta)
        
        if len(resposta) < tamanho_resposta:
            print("⚠️ Erro: Sem resposta de confirmação da ESP32.")
            return False
            
        return True

    def fechar(self):
        """Fecha a conexão serial de forma limpa."""
        if self.ser and self.ser.is_open:
            self.ser.close()
            print("🔌 Conexão serial com a ESP32 encerrada.")