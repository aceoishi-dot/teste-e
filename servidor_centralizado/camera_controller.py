from modbus_client import ModbusClient

# Endereço do registrador que dispara a câmera na ESP32
CAMERA_REGISTER_OFFSET = 0x0010
CAMERA_TRIGGER_VALUE   = 0x0001


class CameraController:
    """Dispara a câmera de um cruzamento via Modbus RTU sobre serial."""

    def __init__(self, porta_serial, baudrate=9600, matricula=None):
        self.modbus = ModbusClient(
            porta=porta_serial,
            baudrate=baudrate,
            matricula=matricula
        )

    def disparar(self, slave_id=1):
        """Escreve no registrador da câmera para acionar o snapshot.

        :param slave_id: ID Modbus do dispositivo escravo (ESP32) do cruzamento.
        :returns: True se a ESP32 confirmou, False caso contrário.
        """
        sucesso = self.modbus.write_multiple_registers(
            slave=slave_id,
            offset=CAMERA_REGISTER_OFFSET,
            values=[CAMERA_TRIGGER_VALUE]
        )
        if sucesso:
            print(f"📸 Câmera disparada com sucesso (slave={slave_id}).")
        else:
            print(f"⚠️ Falha ao disparar câmera (slave={slave_id}).")
        return sucesso

    def fechar(self):
        self.modbus.fechar()