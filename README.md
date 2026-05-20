# Entrega 2 — Comunicação UART (Protocolo Simplificado + MODBUS Modificado)

## Alunos
|Matrícula | Aluno |
| -- | -- |
| 19/0044128  |  Rafael Kenji Taira |

## Estrutura

```
entrega2/
├── uart_entrega2.py
├── requirements.txt
└── README.md
```

## Habilitando a UART na Raspberry Pi

Caso a porta `/dev/serial0` não exista:

```bash
sudo raspi-config
```

Acesse:

```text
Interface Options → Serial Port
```

Configure:

```text
"Login shell over serial?" → No
"Serial port hardware enabled?" → Yes
```

Reinicie após a configuração:

```bash
sudo reboot
```

Verifique se a porta existe:

```bash
ls /dev/serial0
```

## Configuração do código

No início do arquivo `uart_entrega2.py`, ajuste se necessário:

```python
PORTA     = /dev/serial0 ou /dev/ttyS0
MATRICULA = 6 últimos dígitos da matrícula
```

**Instalação das dependências:**

```bash
pip install -r requirements.txt
```

## Uso

Execute o programa com:

```bash
python3 uart_entrega2.py
```

## Configuração da UART

| Parâmetro | Valor |
|-----------|-------|
| Baudrate | 115200 |
| Bits de dados | 8 |
| Paridade | Nenhuma |
| Bits de parada | 1 |
| Controle de fluxo | Nenhum |

---
Ao iniciar, o sistema apresenta um menu principal permitindo selecionar qual protocolo utilizar:

```
Menu Principal
1 - Parte 1: Protocolo Simplificado
2 - Parte 2: MODBUS Modificado
0 - Sair
```

Cada protocolo possui um menu com os 6 comandos implementados.

---
### Parte 1 — Protocolo Simplificado

Formato do pacote enviado: `[CMD][D1][D2][D3][D4][D5][D6]`  
Onde `D1..D6` são os bytes inteiros dos dígitos da matricula: `0`, `4`, `4`, `1`, `2`, `8`.

| Opção | Comando | Descrição |
|:-----:|:-------:|-----------|
| 1 | `0xA1` | Solicitar inteiro |
| 2 | `0xA2` | Solicitar float |
| 3 | `0xA3` | Solicitar string |
| 4 | `0xB1` | Enviar inteiro |
| 5 | `0xB2` | Enviar float |
| 6 | `0xB3` | Enviar string |

### Parte 2 — MODBUS Modificado

Formato do pacote enviado: `[0x01][FUNC][SUB][dados][D1..D6][CRC_LO][CRC_HI]`  
Matrícula com **6 dígitos** (2 bytes a mais que o MODBUS original).

| Opção | Função / Sub-código | Descrição |
|:-----:|:-------------------:|-----------|
| 1 | `0x23` / `0xA1` | Solicitar inteiro |
| 2 | `0x23` / `0xA2` | Solicitar float |
| 3 | `0x23` / `0xA3` | Solicitar string |
| 4 | `0x16` / `0xB1` | Enviar inteiro |
| 5 | `0x16` / `0xB2` | Enviar float |
| 6 | `0x16` / `0xB3` | Enviar string |

## CRC-16

A implementação do CRC-16 utilizada na Parte 2 foi baseada no código de referência disponibilizado no enunciado (`crc16.c`), adaptado para Python.

O CRC é calculado sobre todos os bytes do pacote, exceto os dois bytes finais do próprio CRC.

## Dependências

Nenhuma dependência externa. O script utiliza apenas bibliotecas da stdlib do Python 3:

- `os`
- `struct`
- `termios`

## Video Explicativo

[Video da Entrega 2](https://youtu.be/s6_Qz50q5V0)