import json
import signal
import sys
import threading
import time
from gpio_controller import TrafficSignalController
from traffic_loop import TrafficLoop
from speed_sensor import SpeedSensor
from tcp_client import TCPClient

running = True


def carregar_config(path):
    with open(path) as f:
        return json.load(f)


def main():
    global running
    filename = sys.argv[1] if len(sys.argv) > 1 else "crossing_1.json"
    cfg = carregar_config(filename)

    controller = TrafficSignalController(cfg)
    loop = TrafficLoop(controller)

    tcp = TCPClient(cfg["central_host"], cfg["central_port"])
    tcp.start_connection_thread()

    def ao_detectar_infracao(sensor_id, velocidade):
        if velocidade > 60.0:
            tcp.enviar_mensagem("speeding", {
                "cruzamento": cfg["cruzamento_id"],
                "sensor":     sensor_id,
                "speed":      round(velocidade, 2),
                "timestamp":  time.time(),
            })

    sensor1 = SpeedSensor(
        sensor_id=cfg["sensor1_id"],
        pin_a=cfg["gpio_s1_a"],
        pin_b=cfg["gpio_s1_b"],
        distancia=2.0,
        callback=ao_detectar_infracao,
    )
    sensor2 = SpeedSensor(
        sensor_id=cfg["sensor2_id"],
        pin_a=cfg["gpio_s2_a"],
        pin_b=cfg["gpio_s2_b"],
        distancia=2.0,
        callback=ao_detectar_infracao,
    )

    controller.configurar_botoes_pedestre(
        pin_principal=cfg["btn_principal"],
        pin_travessia=cfg["btn_travessia"],
        maquina_estados=loop,
    )

    threading.Thread(target=loop.run, daemon=True).start()

    def relatorio_periodico():
        while running:
            time.sleep(2.0)
            tcp.enviar_mensagem("traffic_report", {
                "cruzamento":       cfg["cruzamento_id"],
                "sensor1_contagem": sensor1.get_contagem(),
                "sensor2_contagem": sensor2.get_contagem(),
                "sensor1_v_media":  sensor1.get_velocidade_media(),
                "sensor2_v_media":  sensor2.get_velocidade_media(),
            })

    threading.Thread(target=relatorio_periodico, daemon=True).start()

    def escutar_comandos_central():
        while running:
            comando = tcp.ler_comando()
            if comando:
                tipo = comando.get("type")          # chave correta
                if tipo == "emergency":
                    loop.set_modo_emergencia(comando.get("signal_group", 1))
                elif tipo == "emergency_end":
                    loop.set_emergency(False)
                elif tipo == "night_mode":
                    loop.set_modo_noturno(comando.get("status", False))
            else:
                time.sleep(0.1)

    threading.Thread(target=escutar_comandos_central, daemon=True).start()

    def shutdown(sig, frame):
        global running
        running = False
        print("\nDesligando Servidor Distribuído...")
        controller.desligar()
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    while running:
        time.sleep(1)


if __name__ == "__main__":
    main()