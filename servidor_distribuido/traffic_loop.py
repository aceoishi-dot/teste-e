import time
import sys
import os

raiz_do_projeto = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if raiz_do_projeto not in sys.path:
    sys.path.append(raiz_do_projeto)

from shared.constants import (
    T_AMARELO,
    T_VERDE_PRINCIPAL_MIN, T_VERDE_PRINCIPAL_MAX,
    T_VERDE_CRUZAMENTO_MIN, T_VERDE_CRUZAMENTO_MAX,
)


class TrafficLoop:

    def __init__(self, controller):
        self.ctrl = controller

        self.night_mode = False
        self.emergency_mode = False
        self.signal_group_emergencia = 1

        self.pedestre_principal_solicitado = False
        self.pedestre_auxiliar_solicitado = False

    # ── Setters com os dois nomes (PT e EN) para compatibilidade ──────────────

    def set_night_mode(self, enabled):
        self.night_mode = enabled

    def set_modo_noturno(self, enabled):
        self.set_night_mode(enabled)

    def set_emergency(self, enabled, signal_group=1):
        self.emergency_mode = enabled
        if enabled:
            self.signal_group_emergencia = signal_group

    def set_modo_emergencia(self, signal_group: int):
        """Ativa o modo de emergência para o grupo de sinal indicado (1=principal, 2=auxiliar)."""
        if signal_group not in (1, 2):
            print(f"⚠️ signal_group inválido: {signal_group}. Usando 1 (principal).")
            signal_group = 1
        self.set_emergency(True, signal_group)

    # ── Botões de pedestre ────────────────────────────────────────────────────

    def registrar_clique_botao(self, tipo_botao):
        if tipo_botao == "principal":
            self.pedestre_principal_solicitado = True
            print("🚶 Solicitação de pedestre registrada para a VIA PRINCIPAL.")
        elif tipo_botao == "travessia":
            self.pedestre_auxiliar_solicitado = True
            print("🚶 Solicitação de pedestre registrada para a VIA AUXILIAR.")

    # ── Sleep interruptível ───────────────────────────────────────────────────

    def _esperar_com_interrupcao(self, segundos, tempo_minimo=None, verificar_botao=None):
        passos = int(segundos * 10)
        passos_minimos = int(tempo_minimo * 10) if tempo_minimo is not None else 0

        for passo in range(passos):
            if self.emergency_mode or self.night_mode:
                return "MODO_ALTERADO"

            if verificar_botao and passo >= passos_minimos:
                if verificar_botao == "principal" and self.pedestre_principal_solicitado:
                    print("⏱ Antecipando abertura: Pedestre na Via Principal detectado.")
                    return "BOTAO_PRESSIONADO"
                if verificar_botao == "auxiliar" and self.pedestre_auxiliar_solicitado:
                    print("⏱ Antecipando abertura: Pedestre na Via Auxiliar detectado.")
                    return "BOTAO_PRESSIONADO"

            time.sleep(0.1)
        return "OK"

    # ── Ciclos ────────────────────────────────────────────────────────────────

    def executar_ciclo_normal(self):
        print("🚥 Iniciando Ciclo Regular...")

        self.ctrl.set_estado(1)
        resultado = self._esperar_com_interrupcao(
            segundos=T_VERDE_PRINCIPAL_MAX,
            tempo_minimo=T_VERDE_PRINCIPAL_MIN,
            verificar_botao="principal"
        )
        if resultado == "MODO_ALTERADO": return

        self.ctrl.set_estado(2)
        if self._esperar_com_interrupcao(T_AMARELO) == "MODO_ALTERADO": return

        self.ctrl.set_estado(4)
        if self._esperar_com_interrupcao(2) == "MODO_ALTERADO": return

        self.ctrl.set_estado(5)
        self.pedestre_principal_solicitado = False
        resultado = self._esperar_com_interrupcao(
            segundos=T_VERDE_CRUZAMENTO_MAX,
            tempo_minimo=T_VERDE_CRUZAMENTO_MIN,
            verificar_botao="auxiliar"
        )
        if resultado == "MODO_ALTERADO": return

        self.ctrl.set_estado(6)
        if self._esperar_com_interrupcao(T_AMARELO) == "MODO_ALTERADO": return

        self.ctrl.set_estado(4)
        self.pedestre_auxiliar_solicitado = False
        if self._esperar_com_interrupcao(2) == "MODO_ALTERADO": return

    def executar_ciclo_noturno(self):
        print("🌙 Modo Noturno Ativo (Amarelo Intermitente)")
        self.ctrl.set_estado(0)
        if self._esperar_com_interrupcao(1) == "MODO_ALTERADO": return
        self.ctrl.set_estado(4)
        if self._esperar_com_interrupcao(1) == "MODO_ALTERADO": return

    def executar_ciclo_emergencia(self):
        print(f"🚨 Modo Emergência Ativo! Liberando Grupo: {self.signal_group_emergencia}")
        self.ctrl.set_estado(1 if self.signal_group_emergencia == 1 else 5)
        while self.emergency_mode:
            time.sleep(0.2)

    def run(self):
        print("🔄 Máquina de estados do semáforo iniciada.")
        while True:
            if self.emergency_mode:
                self.executar_ciclo_emergencia()
                continue
            if self.night_mode:
                self.executar_ciclo_noturno()
                continue
            self.executar_ciclo_normal()