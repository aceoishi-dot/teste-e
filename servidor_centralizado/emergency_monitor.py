import threading
import time
from modbus_client import ModbusClient

MATRICULA = [0, 4, 4, 1, 2, 8]

SLAVE_ESTADO = 0x20
INTERVALO    = 0.3  # segundos entre leituras (§4.3 sugere 200-500ms)
QTD_REGS     = 11   # offsets 0-10, incluindo night_mode (§4.3 atualizado)


class EmergencyMonitor:

    def __init__(self, porta_serial, baudrate=115200, on_emergencia=None, on_modo_noturno=None):
        self.modbus = ModbusClient(
            porta=porta_serial,
            baudrate=baudrate,
            matricula=MATRICULA
        )
        self.on_emergencia   = on_emergencia    # callback(intersection_id, signal_group) | (None, None)
        self.on_modo_noturno = on_modo_noturno  # callback(status: bool)

        self._emergencia_ativa   = False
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
                    quantity=QTD_REGS
                )
                if regs:
                    self._processar(regs)
            except Exception as e:
                print(f"⚠️ Erro ao ler 0x20: {e}")
            time.sleep(INTERVALO)

    def _processar(self, regs):
        active          = regs[0]   # 0=sem emergência, 1=em curso
        road            = regs[1]   # 0=nenhuma, 1=principal, 2=auxiliar
        intersection_id = regs[3]   # 0=ambos, 1=cruzamento 1, 2=cruzamento 2
        signal_group    = regs[5]   # 1=sinal principal, 2=sinal auxiliar
        timed_out       = regs[6]   # 1=emergência não atendida a tempo
        unattended      = regs[7]   # total acumulado de não atendidas
        night_mode      = regs[10]  # 0=Dia, 1=Noite (§4.3 offset 10)

        # ── Modo Noturno ───────────────────────────────────────────────────────
        if night_mode == 1 and not self._modo_noturno_ativo:
            self._modo_noturno_ativo = True
            print("🌙 Modo noturno detectado via MODBUS.")
            if self.on_modo_noturno:
                self.on_modo_noturno(True)

        elif night_mode == 0 and self._modo_noturno_ativo:
            self._modo_noturno_ativo = False
            print("☀️  Modo diurno detectado via MODBUS.")
            if self.on_modo_noturno:
                self.on_modo_noturno(False)

        # ── Emergência não atendida ────────────────────────────────────────────
        if timed_out:
            print(f"⏰ Emergência não atendida a tempo! Total acumulado: {unattended}")

        # ── Emergência iniciada ────────────────────────────────────────────────
        if active == 1 and not self._emergencia_ativa:
            self._emergencia_ativa = True
            print(
                f"🚨 Emergência detectada! "
                f"intersection_id={intersection_id} "
                f"signal_group={signal_group} "
                f"road={road}"
            )
            if self.on_emergencia:
                self.on_emergencia(intersection_id, signal_group)

        # ── Emergência encerrada ───────────────────────────────────────────────
        elif active == 0 and self._emergencia_ativa:
            self._emergencia_ativa = False
            print("✅ Emergência encerrada. Retomando ciclo normal.")
            if self.on_emergencia:
                self.on_emergencia(None, None)