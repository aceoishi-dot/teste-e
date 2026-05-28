from modbus_client import ModbusClient
from camera_controller import CameraController

modbus = ModbusClient(
    porta="/dev/ttyS0",
    baudrate=115200,
    matricula=[0,4,4,1,2,8]
)

cam = CameraController(modbus)

resultado = cam.disparar("sensor_1")

print(resultado)