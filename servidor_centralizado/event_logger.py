from datetime import datetime
import threading

# Cria uma trava global para o arquivo de logs
log_lock = threading.Lock()


def salvar_multa(sensor, velocidade):
    """Salva a infração no arquivo de log de forma thread-safe (segura para concorrência)."""

    # Transforma a velocidade em float caso ela venha como string do JSON
    vel_float = float(velocidade)

    # O bloco 'with log_lock' garante que se outra thread tentar entrar aqui,
    # ela vai esperar pacientemente a thread atual terminar de escrever e liberar a trava.
    with log_lock:
        try:
            with open("multas.log", "a", encoding="utf-8") as f:
                f.write(
                    f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | "
                    f"sensor={sensor} | "
                    f"vel={vel_float:.2f}\n"
                )
        except IOError as e:
            print(f"❌ Erro de Input/Output ao salvar log de multa: {e}")