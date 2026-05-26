from gpiozero import Button
import time


class SpeedSensor:

    def __init__(self, sensor_id, pin_a, pin_b, distancia, callback):
        self.sensor_id = sensor_id
        self.distancia = distancia
        self.callback  = callback

        self.tempo_inicio    = None
        self.contagem        = 0
        self.soma_velocidades = 0.0

        # Rastreamento de fluxo (carros/min)
        self._contagem_ultimo_relatorio = 0
        self._tempo_ultimo_relatorio    = time.monotonic()

        self.sensor_a = Button(pin_a, bounce_time=0.001)
        self.sensor_b = Button(pin_b, bounce_time=0.001)

        self.sensor_a.when_pressed = self.detectou_a
        self.sensor_b.when_pressed = self.detectou_b

    def detectou_a(self):
        if self.tempo_inicio is None:
            self.tempo_inicio = time.monotonic()

    def detectou_b(self):
        if self.tempo_inicio is None:
            return

        delta = time.monotonic() - self.tempo_inicio
        
        if delta < 0.010:  # ignora pulsos com menos de 10ms (ruído)
            self.tempo_inicio = None
            return

        velocidade = (self.distancia / delta) * 3.6
        self.tempo_inicio = None  # reseta ANTES de qualquer outra coisa
        
        self.contagem += 1
        self.soma_velocidades += velocidade
        self.callback(self.sensor_id, velocidade)

    def get_contagem(self):
        return self.contagem

    def get_velocidade_media(self):
        if self.contagem == 0:
            return 0.0
        return round(self.soma_velocidades / self.contagem, 2)

    def get_fluxo_por_min(self):
        """Retorna o fluxo em carros/min desde a última chamada (janela deslizante)."""
        agora        = time.monotonic()
        delta_s      = agora - self._tempo_ultimo_relatorio
        delta_carros = self.contagem - self._contagem_ultimo_relatorio

        # Atualiza marcadores para a próxima janela
        self._contagem_ultimo_relatorio = self.contagem
        self._tempo_ultimo_relatorio    = agora

        if delta_s <= 0:
            return 0.0
        return round((delta_carros / delta_s) * 60.0, 2)