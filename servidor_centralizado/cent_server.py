import sys
from tcp_server import TCPServer
from camera_controller import CameraController
from monitor_interface import MonitorInterface
from emergency_monitor import EmergencyMonitor
from modbus_client import ModbusClient

def main():
    porta_serial = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyS0"

    modbus = ModbusClient(porta=porta_serial, baudrate=115200, matricula=[0,4,4,1,2,8])

    try:
        camera = CameraController(modbus_client=modbus)
    except Exception as e:
        print(f"⚠️ Câmera indisponível: {e}")
        camera = None

    server = TCPServer(host="0.0.0.0", port=5000, camera_controller=camera)

    def ao_detectar_emergencia(intersection_id, signal_group):
        if intersection_id is None:
            server.enviar_comando("emergency_end", {})
        else:
            server.enviar_comando("emergency", {
                "intersection_id": intersection_id,
                "signal_group":    signal_group,
            })

    def ao_detectar_modo_noturno(status: bool):
        server.set_modo_noturno(status)

    monitor = EmergencyMonitor(
        modbus_client=modbus,
        on_emergencia=ao_detectar_emergencia,
        on_modo_noturno=ao_detectar_modo_noturno,
    )
    monitor.iniciar()

    interface = MonitorInterface(server)
    interface.iniciar()

    server.run()

if __name__ == "__main__":
    main()