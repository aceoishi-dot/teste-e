from datetime import datetime
import threading

log_lock = threading.Lock()

# Valor da multa por faixa de velocidade (critério definido aqui, ajuste se necessário)
def calcular_valor_multa(velocidade):
    if velocidade <= 60:
        return 0.0
    elif velocidade <= 80:
        return 130.16
    elif velocidade <= 100:
        return 195.23
    else:
        return 880.41


def salvar_multa(cruzamento, sensor, velocidade, camera_slave, placa, confianca):
    """Salva a infração no log com todos os campos do §6.4."""
    vel_float = float(velocidade)
    valor = calcular_valor_multa(vel_float)

    with log_lock:
        try:
            with open("multas.log", "a", encoding="utf-8") as f:
                f.write(
                    f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | "
                    f"cruzamento={cruzamento} | "
                    f"sensor={sensor} | "
                    f"vel={vel_float:.2f} km/h | "
                    f"camera=0x{camera_slave:02X} | "
                    f"placa={placa} | "
                    f"confianca={confianca}% | "
                    f"multa=R${valor:.2f}\n"
                )
        except IOError as e:
            print(f"Erro ao salvar log de multa: {e}")