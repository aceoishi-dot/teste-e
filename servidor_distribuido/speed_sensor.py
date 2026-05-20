from gpiozero import Button
import time


class SpeedSensor:

    def __init__(
        self,
        sensor_id,
        pin_a,
        pin_b,
        distancia,
        callback
    ):

        self.sensor_id = sensor_id
        self.distancia = distancia
        self.callback = callback

        self.tempo_inicio = None

        self.sensor_a = Button(
            pin_a,
            bounce_time=0.001
        )

        self.sensor_b = Button(
            pin_b,
            bounce_time=0.001
        )

        self.sensor_a.when_pressed = self.detectou_a
        self.sensor_b.when_pressed = self.detectou_b

    def detectou_a(self):

        self.tempo_inicio = time.monotonic()

    def detectou_b(self):

        if self.tempo_inicio is None:
            return

        delta = time.monotonic() - self.tempo_inicio

        velocidade = (
            self.distancia / delta
        ) * 3.6

        self.callback(
            self.sensor_id,
            velocidade
        )

        self.tempo_inicio = None