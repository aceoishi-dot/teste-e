import threading
import time
from datetime import datetime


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
        return (
            "\n╔══════════════════════════════════════╗\n"
            "║     CENTRAL DE MONITORAMENTO         ║\n"
            "╠══════════════════════════════════════╣\n"
            "║ 1 - Exibir status dos cruzamentos    ║\n"
            "║ 2 - Exibir log de multas             ║\n"
            "║ 3 - Modo noturno ON                  ║\n"
            "║ 4 - Modo noturno OFF                 ║\n"
            "║ 5 - Modo emergência manual           ║\n"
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

        print(f"\n{'─'*50}")
        print(f"{'CRUZAMENTO':<12} {'SENSOR':<10} {'VEÍCULOS':<10} {'V. MÉDIA':>10}")
        print(f"{'─'*50}")

        for cruzamento, msg in sorted(dados.items()):
            c = msg.get("cruzamento", cruzamento)
            # fluxo por sensor
            for i in (1, 2):
                contagem = msg.get(f"sensor{i}_contagem", 0)
                v_media  = msg.get(f"sensor{i}_v_media",  0.0)
                sensor   = msg.get(f"sensor{i}_id", f"sensor_{i}")
                print(f"{str(c):<12} {str(sensor):<10} {contagem:<10} {v_media:>9.1f} km/h")

        print(f"{'─'*50}")

        # multas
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
            for linha in linhas[-20:]:  # últimas 20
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
            self.server.enviar_comando("emergency", {
                "intersection_id": intersection_id,
                "signal_group":    signal_group,
            })
            print("🚨 Emergência manual enviada.")
        except ValueError:
            print("Valor inválido.")