import threading
import time
from modbus_client import ModbusClient

MATRICULA = [0, 4, 4, 1, 2, 8]

SLAVE_ESTADO = 0x20
INTERVALO    = 0.3  # segundos entre leituras (§4.3 sugere 200-500ms)


class EmergencyMonitor:

    def __init__(self, porta_serial, baudrate=115200, on_emergencia=None, on_modo_noturno=None):
        self.modbus = ModbusClient(
            porta=porta_serial,
            baudrate=baudrate,
            matricula=MATRICULA
        )
        self.on_emergencia   = on_emergencia    # callback(intersection_id, signal_group)
        self.on_modo_noturno = on_modo_noturno  # callback(status: bool)

        self._emergencia_ativa  = False
        self._modo_noturno_ativo = False
        self._running = False
        self._thread  = None

    def iniciar(self):
        self._running = True
        self._thread  = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        print("🔍 EmergencyMonitor iniciado.")

    def parar(self):
        self._running = False

    def _loop(self):
        while self._running:
            try:
                regs = self.modbus.read_holding_registers(
                    slave=SLAVE_ESTADO,
                    offset=0,
                    quantity=10
                )
                if regs:
                    self._processar(regs)
            except Exception as e:
                print(f"⚠️ Erro ao ler 0x20: {e}")
            time.sleep(INTERVALO)

    def _processar(self, regs):
        active          = regs[0]
        road            = regs[1]
        intersection_id = regs[3]
        signal_group    = regs[5]

        # Modo noturno — bit de road==0 e active==0 indica dia;
        # o widget publica night_mode separado, mas o enunciado manda ler 0x20
        # Aqui tratamos emergência e deixamos night_mode via TCP como está
        
        # Emergência
        if active == 1 and not self._emergencia_ativa:
            self._emergencia_ativa = True
            print(f"🚨 Emergência detectada! intersection_id={intersection_id} signal_group={signal_group}")
            if self.on_emergencia:
                self.on_emergencia(intersection_id, signal_group)

        elif active == 0 and self._emergencia_ativa:
            self._emergencia_ativa = False
            print("✅ Emergência encerrada. Retomando ciclo normal.")
            if self.on_emergencia:
                self.on_emergencia(None, None)  # sinaliza encerramento