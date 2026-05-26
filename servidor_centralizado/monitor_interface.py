import threading
from datetime import datetime
import sys
import os

raiz_do_projeto = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if raiz_do_projeto not in sys.path:
    sys.path.append(raiz_do_projeto)

from shared.protocol import MSG_EMERGENCY, MSG_EMERGENCY_END, MSG_NIGHT_MODE, MSG_SET_SEMAFORO

# Tabela de estados dos semáforos (§3.1 Tabela 2)
ESTADOS_SEMAFORO = {
    0: "Amarelo  | Amarelo   | Ped OFF  | Ped OFF",
    1: "Verde    | Vermelho  | Ped VERM | Ped VERDE",
    2: "Amarelo  | Vermelho  | Ped VERM | Ped VERM",
    3: "Amarelo  | Vermelho  | Ped VERM | Ped OFF",
    4: "Vermelho | Vermelho  | Ped VERM | Ped VERM",
    5: "Vermelho | Verde     | Ped VERDE| Ped VERM",
    6: "Vermelho | Amarelo   | Ped VERM | Ped VERM",
    7: "Vermelho | Amarelo   | Ped OFF  | Ped VERM",
}


class MonitorInterface:

    def __init__(self, tcp_server):
        self.server = tcp_server
        self._running = False
        self._thread  = None

    def iniciar(self):
        self._running = True
        self._thread  = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def parar(self):
        self._running = False

    def _loop(self):
        while self._running:
            try:
                op = input(self._menu())
                self._processar(op)
            except (EOFError, KeyboardInterrupt):
                break

    def _menu(self):
        emergencia_label = "  [ATIVA]" if self.server.emergencia_ativa else ""
        return (
            "\n╔══════════════════════════════════════╗\n"
            "║     CENTRAL DE MONITORAMENTO         ║\n"
            "╠══════════════════════════════════════╣\n"
            "║ 1 - Exibir status dos cruzamentos    ║\n"
            "║ 2 - Exibir log de multas             ║\n"
            "║ 3 - Modo noturno ON                  ║\n"
            "║ 4 - Modo noturno OFF                 ║\n"
           f"║ 5 - Modo emergência manual{emergencia_label:<11}║\n"
            "║ 6 - Encerrar emergência manual       ║\n"
            "║ 7 - Controle manual de semáforo      ║\n"
            "║ 0 - Sair                             ║\n"
            "╚══════════════════════════════════════╝\n"
            "> "
        )

    def _processar(self, op):
        if op == "1":
            self._exibir_status()
        elif op == "2":
            self._exibir_multas()
        elif op == "3":
            self.server.set_modo_noturno(True)
            print("🌙 Modo noturno ativado.")
        elif op == "4":
            self.server.set_modo_noturno(False)
            print("☀️  Modo noturno desativado.")
        elif op == "5":
            self._emergencia_manual()
        elif op == "6":
            self._encerrar_emergencia()
        elif op == "7":
            self._controle_semaforo()
        elif op == "0":
            self._running = False
        else:
            print("Opção inválida.")

    def _exibir_status(self):
        with self.server.lock:
            dados = dict(self.server.dados_cruzamentos)

        if not dados:
            print("Nenhum dado recebido ainda.")
            return

        print(f"\n{'─'*62}")
        print(f"{'CRUZAMENTO':<12} {'SENSOR':<12} {'TOTAL':>7} {'FLUXO':>12} {'V. MÉDIA':>10}")
        print(f"{'─'*62}")

        for cruzamento, msg in sorted(dados.items()):
            c = msg.get("cruzamento", cruzamento)
            for i in (1, 2):
                sensor    = msg.get(f"sensor{i}_id",        f"sensor_{i}")
                contagem  = msg.get(f"sensor{i}_contagem",  0)
                v_media   = msg.get(f"sensor{i}_v_media",   0.0)
                fluxo_min = msg.get(f"sensor{i}_fluxo_min", 0.0)
                print(
                    f"{str(c):<12} {str(sensor):<12} "
                    f"{contagem:>7} "
                    f"{fluxo_min:>9.1f} c/m "
                    f"{v_media:>7.1f} km/h"
                )

        print(f"{'─'*62}")
        total = self._contar_multas()
        print(f"Total de multas registradas: {total}")

    def _exibir_multas(self):
        try:
            with open("multas.log", "r", encoding="utf-8") as f:
                linhas = f.readlines()
            if not linhas:
                print("Nenhuma multa registrada.")
                return
            print(f"\n{'─'*80}")
            for linha in linhas[-20:]:
                print(linha.strip())
            print(f"{'─'*80}")
            print(f"Total: {len(linhas)} multa(s).")
        except FileNotFoundError:
            print("Arquivo de multas não encontrado.")

    def _contar_multas(self):
        try:
            with open("multas.log", "r", encoding="utf-8") as f:
                return sum(1 for _ in f)
        except FileNotFoundError:
            return 0

    def _emergencia_manual(self):
        print("Cruzamento afetado (1, 2 ou 0 para ambos): ", end="")
        try:
            intersection_id = int(input())
            print("Signal group (1=principal, 2=auxiliar): ", end="")
            signal_group = int(input())
            self.server.enviar_comando(MSG_EMERGENCY, {
                "intersection_id": intersection_id,
                "signal_group":    signal_group,
            })
            self.server.emergencia_ativa = True
            self.server._persistir()
            print("🚨 Emergência manual enviada.")
        except ValueError:
            print("Valor inválido.")

    def _encerrar_emergencia(self):
        if not self.server.emergencia_ativa:
            print("ℹ️  Nenhuma emergência ativa no momento.")
            return
        self.server.enviar_comando(MSG_EMERGENCY_END, {})
        self.server.emergencia_ativa = False
        self.server._persistir()
        print("✅ Emergência encerrada. Cruzamentos retomam ciclo normal.")

    def _controle_semaforo(self):
        print(
            "\n┌─────────────────────────────────────────────────────┐\n"
            "│           CONTROLE MANUAL DE SEMÁFORO               │\n"
            "├──────┬──────────────────────────────────────────────┤\n"
            "│ Cód  │ Via Principal | Via Cruzamento               │\n"
            "├──────┼──────────────────────────────────────────────┤\n"
            "│  0   │ Amarelo       | Amarelo   (noturno/pisca)    │\n"
            "│  1   │ Verde         | Vermelho  (fluxo principal)  │\n"
            "│  2   │ Amarelo       | Vermelho  (transição)        │\n"
            "│  3   │ Amarelo       | Vermelho                     │\n"
            "│  4   │ Vermelho      | Vermelho  (todos fechados)   │\n"
            "│  5   │ Vermelho      | Verde     (fluxo cruzamento) │\n"
            "│  6   │ Vermelho      | Amarelo   (transição)        │\n"
            "│  7   │ Vermelho      | Amarelo                      │\n"
            "└──────┴──────────────────────────────────────────────┘"
        )
        try:
            print("Cruzamento (1, 2 ou 0 para ambos): ", end="")
            cruzamento_id = int(input())
            if cruzamento_id not in (0, 1, 2):
                print("Cruzamento inválido. Use 0, 1 ou 2.")
                return

            print("Estado do semáforo (0-7): ", end="")
            estado = int(input())
            if estado not in range(8):
                print("Estado inválido. Use um valor entre 0 e 7.")
                return

            self.server.set_semaforo(cruzamento_id, estado)

            alvo = f"cruzamento {cruzamento_id}" if cruzamento_id != 0 else "ambos os cruzamentos"
            print(f"🔧 Estado {estado} enviado para {alvo}.")
            print(f"   ({ESTADOS_SEMAFORO[estado]})")

        except ValueError:
            print("Valor inválido.")