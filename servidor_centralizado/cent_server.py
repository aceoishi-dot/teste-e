import sys
from tcp_server import TCPServer
from camera_controller import CameraController


def main():
    porta_serial = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyUSB0"

    try:
        camera = CameraController(porta_serial=porta_serial)
        print(f"📷 CameraController inicializado em {porta_serial}")
    except Exception as e:
        print(f"⚠️ Não foi possível inicializar a câmera: {e}. Continuando sem ela.")
        camera = None

    server = TCPServer(host="0.0.0.0", port=5000, camera_controller=camera)
    server.run()


if __name__ == "__main__":
    main()