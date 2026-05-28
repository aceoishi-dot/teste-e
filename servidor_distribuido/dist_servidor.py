import json
import signal
import sys
import threading
import time
import sys
import os

raiz_do_projeto = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if raiz_do_projeto not in sys.path:
    sys.path.append(raiz_do_projeto)

from gpio_controller import TrafficSignalController
from traffic_loop import TrafficLoop
from speed_sensor import SpeedSensor
from tcp_client import TCPClient
from shared.protocol import (
    MSG_SPEEDING, MSG_TRAFFIC,
    MSG_NIGHT_MODE, MSG_EMERGENCY, MSG_EMERGENCY_END, MSG_SET_SEMAFORO,
)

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
        print(f"[SENSOR] {sensor_id} | {velocidade:.2f} km/h")
        if velocidade > 60.0:
            tcp.enviar_mensagem(MSG_SPEEDING, {
                "cruzamento": cfg["cruzamento_id"],
                "sensor":     sensor_id,
                "speed":      round(velocidade, 2),
                "timestamp":  time.time(),
            })

    sensor1 = SpeedSensor(
        sensor_id=cfg["sensor1_id"],
        pin_a=cfg["gpio_s1_a"],
        pin_b=cfg["gpio_s1_b"],
        distancia=2.9,
        callback=ao_detectar_infracao,
    )
    sensor2 = SpeedSensor(
        sensor_id=cfg["sensor2_id"],
        pin_a=cfg["gpio_s2_a"],
        pin_b=cfg["gpio_s2_b"],
        distancia=2.9,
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
            tcp.enviar_mensagem(MSG_TRAFFIC, {
                "cruzamento":        cfg["cruzamento_id"],
                # IDs incluídos para que o monitor os exiba corretamente
                "sensor1_id":        cfg["sensor1_id"],
                "sensor2_id":        cfg["sensor2_id"],
                "sensor1_contagem":  sensor1.get_contagem(),
                "sensor2_contagem":  sensor2.get_contagem(),
                "sensor1_v_media":   sensor1.get_velocidade_media(),
                "sensor2_v_media":   sensor2.get_velocidade_media(),
                "sensor1_fluxo_min": sensor1.get_fluxo_por_min(),
                "sensor2_fluxo_min": sensor2.get_fluxo_por_min(),
            })

    threading.Thread(target=relatorio_periodico, daemon=True).start()

    def escutar_comandos_central():
        while running:
            comando = tcp.ler_comando()
            if comando:
                tipo = comando.get("type")
                if tipo == MSG_EMERGENCY:
                    # Filtra pelo cruzamento_id: 0 = todos, senão verifica se é este
                    alvo = comando.get("intersection_id", 0)
                    if alvo == 0 or alvo == cfg["cruzamento_id"]:
                        loop.set_modo_emergencia(comando.get("signal_group", 1))
                elif tipo == MSG_EMERGENCY_END:
                    loop.set_emergency(False)
                elif tipo == MSG_NIGHT_MODE:
                    loop.set_modo_noturno(comando.get("status", False))
                elif tipo == MSG_SET_SEMAFORO:
                    alvo = comando.get("cruzamento_id", 0)
                    if alvo == 0 or alvo == cfg["cruzamento_id"]:
                        estado = comando.get("estado", 4)
                        controller.set_estado(estado)
                        print(f"🔧 Semáforo forçado para estado {estado} pelo operador.")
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