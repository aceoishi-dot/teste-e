from gpiozero import LED, Button


class TrafficSignalController:

    def __init__(self, cfg):
        # Saídas de 3 bits para os semáforos (RPi -> ESP32)
        self.bit0 = LED(cfg["gpio_bit0"])
        self.bit1 = LED(cfg["gpio_bit1"])
        self.bit2 = LED(cfg["gpio_bit2"])

        # Referências para os botões de pedestre (Inputs)
        self.btn_principal = None
        self.btn_travessia = None

    def set_estado(self, valor):
        """Converte o valor inteiro (0-7) em binário de 3 bits nos pinos GPIO."""
        self.bit0.value = (valor >> 0) & 1
        self.bit1.value = (valor >> 1) & 1
        self.bit2.value = (valor >> 2) & 1

        print(f"[Semáforo] Código enviado: {valor} ({valor:03b})")

    def configurar_botoes(self, pin_principal, pin_travessia, callback_funcao):
        """Configura os botões de pedestre com o debounce exigido pelo enunciado.

        O enunciado diz: 'O sinal do botão é normalmente em baixa e ativado
        em alta... Deve-se implementar tratamento de debounce.'
        """
        # pull_up=False garante que o pino opere em Pulldown (normalmente em baixa, ativo em alta/3.3V)
        # bounce_time=0.3 adiciona um debounce de 300ms para evitar leituras falsas
        self.btn_principal = Button(
            pin_principal, pull_up=False, bounce_time=0.3
        )
        self.btn_travessia = Button(
            pin_travessia, pull_up=False, bounce_time=0.3
        )

        # Associa as interrupções de borda de subida (quando o botão é pressionado)
        # O lambda passa para o seu TrafficLoop qual botão foi pressionado
        self.btn_principal.when_pressed = lambda: callback_funcao("principal")
        self.btn_travessia.when_pressed = lambda: callback_funcao("travessia")

        print("✔ Botões de pedestre configurados com debounce.")

    def desligar(self):
        """Garante que todos os pinos sejam limpos e desligados ao encerrar."""
        self.bit0.off()
        self.bit1.off()
        self.bit2.off()

        # Fecha os botões para liberar os pinos GPIO corretamente
        if self.btn_principal:
            self.btn_principal.close()
        if self.btn_travessia:
            self.btn_travessia.close()
        print("✔ GPIO finalizada com segurança.")