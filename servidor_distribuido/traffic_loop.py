import time


class TrafficLoop:

    def __init__(self, controller):
        self.ctrl = controller

        # Flags de controle de modo
        self.night_mode = False
        self.emergency_mode = False
        self.signal_group_emergencia = 1  # 1 = Principal, 2 = Auxiliar

        # Flags para os botões de pedestre
        self.pedestre_principal_solicitado = False
        self.pedestre_auxiliar_solicitado = False

    def set_night_mode(self, enabled):
        self.night_mode = enabled

    def set_emergency(self, enabled, signal_group=1):
        self.emergency_mode = enabled
        self.signal_group_emergencia = signal_group

    def registrar_clique_botao(self, tipo_botao):
        """Método que será chamado pelo callback da GPIO do botão."""
        if tipo_botao == "principal":
            self.pedestre_principal_solicitado = True
            print("🚶 Solicitação de pedestre registrada para a VIA PRINCIPAL.")
        elif tipo_botao == "travessia":
            self.pedestre_auxiliar_solicitado = True
            print("🚶 Solicitação de pedestre registrada para a VIA AUXILIAR.")

    def _esperar_com_interrupcao(self, segundos, tempo_minimo=None, verificar_botao=None):
        """
        Dorme em pequenos passos de 100ms.
        Se houver uma mudança de modo (emergência/noite) ou o botão solicitar antecipação,
        o sleep é interrompido imediatamente.
        """
        passos = int(segundos * 10)
        passos_minimos = int(tempo_minimo * 10) if tempo_minimo is not None else 0

        for passo in range(passos):
            # Se surgir uma emergência ou ativar modo noturno, aborta o tempo atual na hora!
            if self.emergency_mode or self.night_mode:
                return "MODO_ALTERADO"

            # Lógica de antecipação por botão de pedestre
            if verificar_botao and passo >= passos_minimos:
                if verificar_botao == "principal" and self.pedestre_principal_solicitado:
                    print("⏱ Antecipando abertura: Pedestre na Via Principal detectado.")
                    return "BOTAO_PRESSIONADO"
                if verificar_botao == "auxiliar" and self.pedestre_auxiliar_solicitado:
                    print("⏱ Antecipando abertura: Pedestre na Via Auxiliar detectado.")
                    return "BOTAO_PRESSIONADO"

            time.sleep(0.1)
        return "OK"

    def executar_ciclo_normal(self):
        print("🚥 Iniciando Ciclo Regular...")

        # --- ESTADO 1: Verde Principal / Vermelho Auxiliar ---
        # Tempo: Min 15s, Max 30s. Quem quer atravessar a principal é o pedestre da AUXILIAR (código 1 abre ped. cruzamento)
        # Se o pedestre da PRINCIPAL apertar o botão, queremos encurtar esse tempo para ir pro verde dele mais rápido.
        self.ctrl.set_estado(1)
        resultado = self._esperar_com_interrupcao(segundos=30, tempo_minimo=15, verificar_botao="principal")
        if resultado == "MODO_ALTERADO": return

        # --- ESTADO 2: Amarelo Principal / Vermelho Auxiliar (3s) ---
        self.ctrl.set_estado(2)
        if self._esperar_com_interrupcao(3) == "MODO_ALTERADO": return

        # --- ESTADO 4: Vermelho Total (2s) ---
        self.ctrl.set_estado(4)
        if self._esperar_com_interrupcao(2) == "MODO_ALTERADO": return

        # --- ESTADO 5: Vermelho Principal / Verde Auxiliar ---
        # Tempo: Min 5s, Max 10s. Se o pedestre da via auxiliar/travessia apertar o botão,
        # queremos encurtar esse tempo para voltar a fechar os carros da auxiliar.
        self.ctrl.set_estado(5)
        # Ao entrar no verde auxiliar, limpamos a flag do botão principal que acabou de ser atendido
        self.pedestre_principal_solicitado = False 
        
        resultado = self._esperar_com_interrupcao(segundos=10, tempo_minimo=5, verificar_botao="auxiliar")
        if resultado == "MODO_ALTERADO": return

        # --- ESTADO 6: Vermelho Principal / Amarelo Auxiliar (3s) ---
        self.ctrl.set_estado(6)
        if self._esperar_com_interrupcao(3) == "MODO_ALTERADO": return

        # --- ESTADO 4: Vermelho Total (2s) ---
        self.ctrl.set_estado(4)
        # Ao voltar para o vermelho total da auxiliar, limpamos a flag do botão auxiliar atendido
        self.pedestre_auxiliar_solicitado = False
        if self._esperar_com_interrupcao(2) == "MODO_ALTERADO": return

    def executar_ciclo_noturno(self):
        print("🌙 Modo Noturno Ativo (Amarelo Intermitente)")
        self.ctrl.set_estado(0)
        if self._esperar_com_interrupcao(1) == "MODO_ALTERADO": return
        
        self.ctrl.set_estado(4)
        if self._esperar_com_interrupcao(1) == "MODO_ALTERADO": return

    def executar_ciclo_emergencia(self):
        print(f"🚨 Modo Emergência Ativo! Liberando Grupo de Sinais: {self.signal_group_emergencia}")
        
        if self.signal_group_emergencia == 1:
            # Abre Verde na Via Principal (Código 1)
            self.ctrl.set_estado(1)
        else:
            # Abre Verde na Via Auxiliar/Cruzamento (Código 5)
            self.ctrl.set_estado(5)
            
        # Segura o semáforo travado nesse estado conferindo a cada 200ms se a emergência acabou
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