import json
import signal
import sys
import threading
import time

# Supondo que você use RPi.GPIO ou gpiozero (o enunciado cita ambas)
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
    # Passa o argumento por linha de comando para saber se é o crossing_1 ou 2
    filename = sys.argv[1] if len(sys.argv) > 1 else "crossing_1.json"
    cfg = carregar_config(filename)

    controller = TrafficSignalController(cfg)
    loop = TrafficLoop(controller)

    # TCPClient com lógica interna de reconexão automática (Requisito Geral 4)
    tcp = TCPClient(cfg["central_host"], cfg["central_port"])
    tcp.start_connection_thread()

    # Callback de infração instantânea (Push TCP)
    def ao_detectar_infracao(sensor_id, velocidade):
        if velocidade > 60.0:  # Limite do enunciado
            dados_infracao = {
                "cruzamento": cfg["cruzamento_id"],
                "sensor_id": sensor_id,
                "velocidade_kmh": round(velocidade, 2),
                "timestamp": time.time(),
            }
            tcp.enviar_mensagem(
                "INFRAÇÃO", dados_infracao
            )  # Avisa o Central imediatamente

    # Instancia sensores registrando as interrupções de borda (Requisito 1.0 ponto)
    # A distância interna considerada deve ser d = 2 metros
    sensor1 = SpeedSensor(
        sensor_id=cfg["sensor1_id"],
        pin_a=cfg["gpio_s1_a"],
        pin_b=cfg["gpio_s1_b"],
        callback=ao_detectar_infracao,
    )
    sensor2 = SpeedSensor(
        sensor_id=cfg["sensor2_id"],
        pin_a=cfg["gpio_s2_a"],
        pin_b=cfg["gpio_s2_b"],
        callback=ao_detectar_infracao,
    )

    # Configura os botões de pedestre com Debounce (Requisito 0,5 ponto)
    # Internamente eles devem interagir com a máquina de estados do `loop`
    controller.configurar_botoes_pedestre(
        pin_principal=cfg["btn_principal"],
        pin_travessia=cfg["btn_travessia"],
        maquina_estados=loop,
    )

    # Thread 1: Executa a temporização do semáforo (Máquina de estados)
    threading.Thread(target=loop.run, daemon=True).start()

    # Thread 2: Envio periódico de dados a cada 2 segundos (Requisito 5.1.4)
    def relatorio_periodico():
        while running:
            time.sleep(2.0)
            dados_trafego = {
                "cruzamento": cfg["cruzamento_id"],
                "sensor1_contagem": sensor1.get_contagem(),
                "sensor2_contagem": sensor2.get_contagem(),
                "sensor1_v_media": sensor1.get_velocidade_media(),
                "sensor2_v_media": sensor2.get_velocidade_media(),
            }
            tcp.enviar_mensagem("TELEMETRIA", dados_trafego)

    threading.Thread(target=relatorio_periodico, daemon=True).start()

    # Thread 3: Escuta comandos do Central (Modo Noturno / Emergência)
    def escutar_comandos_central():
        while running:
            comando = tcp.ler_comando()
            if comando:
                if comando["tipo"] == "MODO_NOTURNO":
                    loop.set_modo_noturno(comando["status"])
                elif comando["tipo"] == "EMERGENCIA":
                    loop.set_modo_emergencia(comando["pista_afetada"])

    threading.Thread(target=escutar_comandos_central, daemon=True).start()

    # Captura de encerramento limpo para resetar os gpios da RPi
    def shutdown(sig, frame):
        global running
        running = False
        print("\nDesligando Servidor Distribuído...")
        controller.desligar()  # Garante semáforos apagados/seguros
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    while running:
        time.sleep(1)


if __name__ == "__main__":
    main()