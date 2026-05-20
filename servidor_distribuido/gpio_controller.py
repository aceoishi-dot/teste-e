from gpiozero import LED, Button


class TrafficSignalController:

    def __init__(self, cfg):
        self.bit0 = LED(cfg["gpio_bit0"])
        self.bit1 = LED(cfg["gpio_bit1"])
        self.bit2 = LED(cfg["gpio_bit2"])

        self.btn_principal = None
        self.btn_travessia = None

    def set_estado(self, valor):
        """Converte o valor inteiro (0-7) em binário de 3 bits nos pinos GPIO."""
        self.bit0.value = (valor >> 0) & 1
        self.bit1.value = (valor >> 1) & 1
        self.bit2.value = (valor >> 2) & 1
        print(f"[Semáforo] Código enviado: {valor} ({valor:03b})")

    def configurar_botoes(self, pin_principal, pin_travessia, callback_funcao):
        """Alias mantido para compatibilidade retroativa."""
        self.configurar_botoes_pedestre(pin_principal, pin_travessia, callback_funcao)

    def configurar_botoes_pedestre(self, pin_principal, pin_travessia, maquina_estados):
        """Configura os botões de pedestre chamando registrar_clique_botao() na máquina de estados."""
        self.btn_principal = Button(pin_principal, pull_up=False, bounce_time=0.3)
        self.btn_travessia = Button(pin_travessia, pull_up=False, bounce_time=0.3)

        self.btn_principal.when_pressed = lambda: maquina_estados.registrar_clique_botao("principal")
        self.btn_travessia.when_pressed = lambda: maquina_estados.registrar_clique_botao("travessia")

        print("✔ Botões de pedestre configurados com debounce.")

    def desligar(self):
        """Garante que todos os pinos sejam limpos e desligados ao encerrar."""
        self.bit0.off()
        self.bit1.off()
        self.bit2.off()

        if self.btn_principal:
            self.btn_principal.close()
        if self.btn_travessia:
            self.btn_travessia.close()
        print("✔ GPIO finalizada com segurança.")