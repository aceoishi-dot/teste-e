import os
import struct
import termios

# configuração
PORTA = "/dev/serial0"
MATRICULA = "044128"

_CRC16_TABLE = [
    0x0000, 0xC0C1, 0xC181, 0x0140, 0xC301, 0x03C0, 0x0280, 0xC241,
    0xC601, 0x06C0, 0x0780, 0xC741, 0x0500, 0xC5C1, 0xC481, 0x0440,
    0xCC01, 0x0CC0, 0x0D80, 0xCD41, 0x0F00, 0xCFC1, 0xCE81, 0x0E40,
    0x0A00, 0xCAC1, 0xCB81, 0x0B40, 0xC901, 0x09C0, 0x0880, 0xC841,
    0xD801, 0x18C0, 0x1980, 0xD941, 0x1B00, 0xDBC1, 0xDA81, 0x1A40,
    0x1E00, 0xDEC1, 0xDF81, 0x1F40, 0xDD01, 0x1DC0, 0x1C80, 0xDC41,
    0x1400, 0xD4C1, 0xD581, 0x1540, 0xD701, 0x17C0, 0x1680, 0xD641,
    0xD201, 0x12C0, 0x1380, 0xD341, 0x1100, 0xD1C1, 0xD081, 0x1040,
    0xF001, 0x30C0, 0x3180, 0xF141, 0x3300, 0xF3C1, 0xF281, 0x3240,
    0x3600, 0xF6C1, 0xF781, 0x3740, 0xF501, 0x35C0, 0x3480, 0xF441,
    0x3C00, 0xFCC1, 0xFD81, 0x3D40, 0xFF01, 0x3FC0, 0x3E80, 0xFE41,
    0xFA01, 0x3AC0, 0x3B80, 0xFB41, 0x3900, 0xF9C1, 0xF881, 0x3840,
    0x2800, 0xE8C1, 0xE981, 0x2940, 0xEB01, 0x2BC0, 0x2A80, 0xEA41,
    0xEE01, 0x2EC0, 0x2F80, 0xEF41, 0x2D00, 0xEDC1, 0xEC81, 0x2C40,
    0xE401, 0x24C0, 0x2580, 0xE541, 0x2700, 0xE7C1, 0xE681, 0x2640,
    0x2200, 0xE2C1, 0xE381, 0x2340, 0xE101, 0x21C0, 0x2080, 0xE041,
    0xA001, 0x60C0, 0x6180, 0xA141, 0x6300, 0xA3C1, 0xA281, 0x6240,
    0x6600, 0xA6C1, 0xA781, 0x6740, 0xA501, 0x65C0, 0x6480, 0xA441,
    0x6C00, 0xACC1, 0xAD81, 0x6D40, 0xAF01, 0x6FC0, 0x6E80, 0xAE41,
    0xAA01, 0x6AC0, 0x6B80, 0xAB41, 0x6900, 0xA9C1, 0xA881, 0x6840,
    0x7800, 0xB8C1, 0xB981, 0x7940, 0xBB01, 0x7BC0, 0x7A80, 0xBA41,
    0xBE01, 0x7EC0, 0x7F80, 0xBF41, 0x7D00, 0xBDC1, 0xBC81, 0x7C40,
    0xB401, 0x74C0, 0x7580, 0xB541, 0x7700, 0xB7C1, 0xB681, 0x7640,
    0x7200, 0xB2C1, 0xB381, 0x7340, 0xB101, 0x71C0, 0x7080, 0xB041,
    0x5000, 0x90C1, 0x9181, 0x5140, 0x9301, 0x53C0, 0x5280, 0x9241,
    0x9601, 0x56C0, 0x5780, 0x9741, 0x5500, 0x95C1, 0x9481, 0x5440,
    0x9C01, 0x5CC0, 0x5D80, 0x9D41, 0x5F00, 0x9FC1, 0x9E81, 0x5E40,
    0x5A00, 0x9AC1, 0x9B81, 0x5B40, 0x9901, 0x59C0, 0x5880, 0x9841,
    0x8801, 0x48C0, 0x4980, 0x8941, 0x4B00, 0x8BC1, 0x8A81, 0x4A40,
    0x4E00, 0x8EC1, 0x8F81, 0x4F40, 0x8D01, 0x4DC0, 0x4C80, 0x8C41,
    0x4400, 0x84C1, 0x8581, 0x4540, 0x8701, 0x47C0, 0x4680, 0x8641,
    0x8201, 0x42C0, 0x4380, 0x8341, 0x4100, 0x81C1, 0x8081, 0x4040,
]

# UART
def configurar_uart(fd):
    attrs = termios.tcgetattr(fd)
    attrs[2] = termios.B115200 | termios.CS8 | termios.CLOCAL | termios.CREAD
    attrs[0] = termios.IGNPAR
    attrs[1] = 0
    attrs[3] = 0
    attrs[6][termios.VMIN]  = 0
    attrs[6][termios.VTIME] = 20
    termios.tcflush(fd, termios.TCIFLUSH)
    termios.tcsetattr(fd, termios.TCSANOW, attrs)

def enviar(fd, pacote):
    termios.tcflush(fd, termios.TCIFLUSH)
    os.write(fd, pacote)
    print("Enviado :", pacote.hex(" "))

def receber(fd, tamanho):
    buf = b""
    while len(buf) < tamanho:
        chunk = os.read(fd, tamanho - len(buf))
        if not chunk:
            print("Timeout!")
            return None
        buf += chunk
    print("Recebido:", buf.hex(" "))
    return buf

def montar_matricula(mat):
    return bytes(int(d) for d in mat)

def crc16(dados):
    crc = 0
    for b in dados:
        crc = ((crc & 0xFF00) >> 8) ^ _CRC16_TABLE[(crc & 0x00FF) ^ b]
    return crc.to_bytes(2, "little")

# parte 1 — protocolo simplificado

def p1_solicitar_int(fd, mat):
    pacote = bytes([0xA1]) + montar_matricula(mat)
    enviar(fd, pacote)
    resp = receber(fd, 4)
    if resp:
        print("INT:", struct.unpack("<i", resp)[0])

def p1_solicitar_float(fd, mat):
    pacote = bytes([0xA2]) + montar_matricula(mat)
    enviar(fd, pacote)
    resp = receber(fd, 4)
    if resp:
        print("FLOAT:", struct.unpack("<f", resp)[0])

def p1_solicitar_string(fd, mat):
    pacote = bytes([0xA3]) + montar_matricula(mat)
    enviar(fd, pacote)
    tam = receber(fd, 1)
    if tam:
        s = receber(fd, tam[0])
        if s:
            print("STRING:", s.decode())

def p1_enviar_int(fd, mat, valor):
    pacote = bytes([0xB1]) + struct.pack("<i", valor) + montar_matricula(mat)
    enviar(fd, pacote)
    resp = receber(fd, 4)
    if resp:
        print("Resposta INT:", struct.unpack("<i", resp)[0])

def p1_enviar_float(fd, mat, valor):
    pacote = bytes([0xB2]) + struct.pack("<f", valor) + montar_matricula(mat)
    enviar(fd, pacote)
    resp = receber(fd, 4)
    if resp:
        print("Resposta FLOAT:", struct.unpack("<f", resp)[0])

def p1_enviar_string(fd, mat, texto):
    enc    = texto.encode()
    pacote = bytes([0xB3, len(enc)]) + enc + montar_matricula(mat)
    enviar(fd, pacote)
    tam = receber(fd, 1)
    if tam:
        s = receber(fd, tam[0])
        if s:
            print("Resposta STRING:", s.decode())

# parte 2 — MODBUS modificado
def montar_modbus(func, sub, dados, mat):
    corpo = bytes([0x01, func, sub]) + dados + montar_matricula(mat)
    return corpo + crc16(corpo)

def verificar_crc(resp):
    ok = crc16(resp[:-2]) == resp[-2:]
    if not ok:
        print("CRC inválido!")
    return ok

def ler_modbus_valor(fd, n_payload):
    resp = receber(fd, 1 + 1 + n_payload + 2)
    if not resp:
        return None
    resp = resp[1:]
    if resp[0] & 0x80:
        print(f"Erro MODBUS — código de exceção: 0x{resp[1]:02X}")
        return None
    if not verificar_crc(resp):
        return None
    return resp[1 : 1 + n_payload]

def ler_modbus_string(fd):
    cab = receber(fd, 4)
    if not cab:
        return None
    cab = cab[1:]  # pula o 0x00
    if cab[0] & 0x80:
        print(f"Erro MODBUS — código de exceção: 0x{cab[1]:02X}")
        return None
    n = cab[1]
    rest = receber(fd, n + 2)
    if not rest:
        return None
    if not verificar_crc(cab + rest):
        return None
    return rest[:n].decode()

def p2_solicitar_int(fd, mat):
    enviar(fd, montar_modbus(0x23, 0xA1, b"", mat))
    payload = ler_modbus_valor(fd, 4)
    if payload:
        print("INT:", struct.unpack("<i", payload)[0])

def p2_solicitar_float(fd, mat):
    enviar(fd, montar_modbus(0x23, 0xA2, b"", mat))
    payload = ler_modbus_valor(fd, 4)
    if payload:
        print("FLOAT:", struct.unpack("<f", payload)[0])

def p2_solicitar_string(fd, mat):
    enviar(fd, montar_modbus(0x23, 0xA3, b"", mat))
    s = ler_modbus_string(fd)
    if s is not None:
        print("STRING:", s)

def p2_enviar_int(fd, mat, valor):
    enviar(fd, montar_modbus(0x16, 0xB1, struct.pack("<i", valor), mat))
    payload = ler_modbus_valor(fd, 4)
    if payload:
        print("Resposta INT:", struct.unpack("<i", payload)[0])

def p2_enviar_float(fd, mat, valor):
    enviar(fd, montar_modbus(0x16, 0xB2, struct.pack("<f", valor), mat))
    payload = ler_modbus_valor(fd, 4)
    if payload:
        print("Resposta FLOAT:", struct.unpack("<f", payload)[0])

def p2_enviar_string(fd, mat, texto):
    enc = texto.encode()
    enviar(fd, montar_modbus(0x16, 0xB3, bytes([len(enc)]) + enc, mat))
    s = ler_modbus_string(fd)
    if s is not None:
        print("Resposta STRING:", s)

# menu

def menu_p1(fd, mat):
    while True:
        print("Parte 1: Simplificado")
        print("1 - Solicitar INT    (0xA1)")
        print("2 - Solicitar FLOAT  (0xA2)")
        print("3 - Solicitar STRING (0xA3)")
        print("4 - Enviar INT       (0xB1)")
        print("5 - Enviar FLOAT     (0xB2)")
        print("6 - Enviar STRING    (0xB3)")
        print("0 - Voltar")
        op = input("> ")
        if   op == "1": p1_solicitar_int(fd, mat)
        elif op == "2": p1_solicitar_float(fd, mat)
        elif op == "3": p1_solicitar_string(fd, mat)
        elif op == "4": p1_enviar_int(fd, mat, int(input("Valor int: ")))
        elif op == "5": p1_enviar_float(fd, mat, float(input("Valor float: ")))
        elif op == "6": p1_enviar_string(fd, mat, input("Texto: "))
        elif op == "0": break


def menu_p2(fd, mat):
    while True:
        print("Parte 2: MODBUS")
        print("1 - Solicitar INT    (0x23/0xA1)")
        print("2 - Solicitar FLOAT  (0x23/0xA2)")
        print("3 - Solicitar STRING (0x23/0xA3)")
        print("4 - Enviar INT       (0x16/0xB1)")
        print("5 - Enviar FLOAT     (0x16/0xB2)")
        print("6 - Enviar STRING    (0x16/0xB3)")
        print("0 - Voltar")
        op = input("> ")
        if   op == "1": p2_solicitar_int(fd, mat)
        elif op == "2": p2_solicitar_float(fd, mat)
        elif op == "3": p2_solicitar_string(fd, mat)
        elif op == "4": p2_enviar_int(fd, mat, int(input("Valor int: ")))
        elif op == "5": p2_enviar_float(fd, mat, float(input("Valor float: ")))
        elif op == "6": p2_enviar_string(fd, mat, input("Texto: "))
        elif op == "0": break


def main():
    fd = os.open(PORTA, os.O_RDWR | os.O_NOCTTY)
    configurar_uart(fd)
    print(f"UART aberta: {PORTA} | Matrícula: {MATRICULA}")

    while True:
        print("Menu Principal")
        print("1 - Parte 1: Protocolo Simplificado")
        print("2 - Parte 2: MODBUS Modificado")
        print("0 - Sair")
        op = input("> ")
        if   op == "1": menu_p1(fd, MATRICULA)
        elif op == "2": menu_p2(fd, MATRICULA)
        elif op == "0": break

    os.close(fd)

main()