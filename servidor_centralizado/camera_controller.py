import time
from modbus_client import ModbusClient
import threading


MATRICULA = [0, 4, 4, 1, 2, 8]

# Offsets dos registradores (§4.2)
REG_STATUS   = 0
REG_TRIGGER  = 1
REG_PLACA    = 2
REG_CONFIANCA = 6

STATUS_PRONTO      = 0
STATUS_PROCESSANDO = 1
STATUS_OK          = 2
STATUS_ERRO        = 3

# Endereço MODBUS por sensor (§4.1)
CAMERA_SLAVE = {
    "sensor_1": 0x11,
    "sensor_2": 0x12,
    "sensor_3": 0x13,
    "sensor_4": 0x14,
}


class CameraController:

    def __init__(self,  modbus_client):
        self.modbus = modbus_client
        self._lock = threading.Lock()

    def disparar(self, sensor_id, timeout=5.0):
        """
        Fluxo completo de captura (§4.2):
        1. Escreve trigger=1
        2. Polling do status até OK ou Erro
        3. Lê placa e confiança
        4. Reseta trigger
        5. Retorna dict com placa, confiança ou None em caso de erro
        """
        with self._lock:
            slave = CAMERA_SLAVE.get(sensor_id)
            if slave is None:
                print(f"⚠️ Sensor desconhecido: {sensor_id}")
                return None

            # 1. Dispara trigger
            ok = self.modbus.write_multiple_registers(
                slave=slave,
                offset=REG_TRIGGER,
                values=[1]
            )
            if not ok:
                print(f"⚠️ Falha ao disparar câmera (slave=0x{slave:02X})")
                return None

            # 2. Polling do status
            deadline = time.monotonic() + timeout
            regs = None
            while time.monotonic() < deadline:
                regs = self.modbus.read_holding_registers(
                    slave=slave,
                    offset=REG_STATUS,
                    quantity=8
                )
                if regs is None:
                    time.sleep(0.1)
                    continue
                status = regs[0]
                print(f"[STATUS 0x{slave:02X}] {status}")
                if status in (STATUS_OK, STATUS_ERRO):
                    break
                time.sleep(0.1)

            if regs is None or regs[0] != STATUS_OK:
                print(f"⚠️ Câmera 0x{slave:02X} retornou status={regs[0] if regs else None} (erro ou timeout)")
                self._resetar(slave)
                return None

            # 3. Extrai placa e confiança dos registradores já lidos
            placa = ""
            for reg in regs[2:6]:  # offsets 2-5
                placa += chr((reg >> 8) & 0xFF) + chr(reg & 0xFF)
            placa = placa.strip("\x00")
            confianca = regs[6] 

            print(f"📸 Placa capturada: {placa} | Confiança: {confianca}% (câmera 0x{slave:02X})")

            # 4. Reseta trigger
            self._resetar(slave)

            return {"placa": placa, "confianca": confianca, "slave": slave}

    def _resetar(self, slave):
        self.modbus.write_multiple_registers(
            slave=slave,
            offset=REG_TRIGGER,
            values=[0]
        )

    def fechar(self):
        self.modbus.fechar()