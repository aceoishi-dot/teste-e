import sys
from tcp_server import TCPServer
from camera_controller import CameraController
from monitor_interface import MonitorInterface
from emergency_monitor import EmergencyMonitor


def main():
    porta_serial = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyUSB0"

    try:
        camera = CameraController(porta_serial=porta_serial)
    except Exception as e:
        print(f"⚠️ Câmera indisponível: {e}")
        camera = None

    server = TCPServer(host="0.0.0.0", port=5000, camera_controller=camera)

    def ao_detectar_emergencia(intersection_id, signal_group):
        if intersection_id is None:
            # encerramento — volta ao normal
            server.enviar_comando("emergency_end", {})
        else:
            server.enviar_comando("emergency", {
                "intersection_id": intersection_id,
                "signal_group":    signal_group,
            })

    monitor = EmergencyMonitor(
        porta_serial=porta_serial,
        on_emergencia=ao_detectar_emergencia,
    )
    monitor.iniciar()

    interface = MonitorInterface(server)
    interface.iniciar()

    server.run()


if __name__ == "__main__":
    main()