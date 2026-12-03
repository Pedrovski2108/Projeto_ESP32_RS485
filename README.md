
# Sistema de Aquisição e Monitoramento de Dados com ESP32 e RS485

![ESP32](https://img.shields.io/badge/ESP32-Espressif-red)
![C++](https://img.shields.io/badge/C++-Arduino-blue)
![Python](https://img.shields.io/badge/Python-3-yellow)
![RS485](https://img.shields.io/badge/Comunicação-RS485-green)
![IFMT](https://img.shields.io/badge/Projeto_Acadêmico-IFMT-darkgreen)

## 📖 Sobre o projeto

Projeto desenvolvido para a disciplina de Microcontroladores do curso de Engenharia da Computação do Instituto Federal de Mato Grosso (IFMT).

O sistema tem como objetivo realizar a aquisição, transmissão e monitoramento de dados utilizando dois microcontroladores ESP32 e módulos MAX485, responsáveis pela comunicação RS485.

São monitoradas duas grandezas físicas:

- Temperatura, utilizando o sensor DS18B20.
- Posição angular estimada, utilizando um potenciômetro.

Os dados são apresentados em tempo real por meio de uma aplicação gráfica desenvolvida em Python.

## 🎯 Objetivos

- Realizar a aquisição de sinais analógicos e digitais.
- Implementar a comunicação RS485 entre dois ESP32.
- Desenvolver um protocolo de comunicação ASCII próprio.
- Implementar a detecção de erros utilizando CRC-8.
- Apresentar as informações em gráficos atualizados em tempo real.
- Integrar hardware, firmware e software.

## ⚙️ Arquitetura do sistema

```mermaid
flowchart TD
    A[Sensor DS18B20] --> C[ESP32 Transmissor]
    B[Potenciômetro] --> C
    C -->|UART2| D[MAX485 Transmissor]
    D -->|RS485 - A e B| E[MAX485 Receptor]
    E -->|UART2 e divisor de tensão| F[ESP32 Receptor]
    F -->|USB Serial| G[Aplicação Python]
    G --> H[Gráfico de temperatura]
    G --> I[Gráfico de posição angular]
```

### Unidade transmissora

O ESP32 NodeMCU realiza a leitura dos sensores, organiza os valores em um pacote de dados e transmite as informações aproximadamente a cada segundo.

### Unidade receptora

O ESP32 DevKit V1 recebe os pacotes, verifica sua integridade, interpreta as informações e encaminha os dados ao computador pela comunicação serial USB.

### Aplicação computacional

A aplicação Python recebe os dados, realiza a conversão do ADC para uma posição angular estimada e apresenta as informações em gráficos independentes.

## 🔧 Componentes utilizados

| Componente | Quantidade |
|---|---:|
| ESP32 NodeMCU ESP-32S | 1 |
| ESP32 DevKit V1 | 1 |
| Módulo MAX485 TTL/RS485 | 2 |
| Sensor DS18B20 | 1 |
| Potenciômetro | 1 |
| Resistor de 4,7 kΩ | 1 |
| Resistor de 10 kΩ | 3 |
| Protoboards | Conforme a montagem |
| Jumpers e cabos USB | Diversos |

## 🔌 Conexões elétricas

### ESP32 transmissor

| Componente | Pino do ESP32 |
|---|---|
| DS18B20 DATA | GPIO 4 |
| Potenciômetro — terminal central | GPIO 34 |
| MAX485 DI | GPIO 17 (TX2) |
| MAX485 DE e /RE | GPIO 25 |
| MAX485 RO | Não conectado |

O DS18B20 utiliza um resistor pull-up de 4,7 kΩ entre DATA e 3,3 V.

O sensor de temperatura e o potenciômetro são alimentados com 3,3 V.

### ESP32 receptor

| Componente | Pino do ESP32 |
|---|---|
| MAX485 RO | GPIO 16 (RX2), com divisor de tensão |
| MAX485 DE e /RE | GPIO 25 |
| MAX485 DI | Não conectado |

### Comunicação entre os módulos

- A do transmissor → A do receptor.
- B do transmissor → B do receptor.
- GND comum entre todos os dispositivos.
- Alimentação dos módulos MAX485: 5 V, considerando os módulos utilizados no projeto.

Para proteger a entrada do ESP32 receptor, foi utilizado um divisor de tensão composto por três resistores de 10 kΩ.

```text
MAX485 RO
    |
  10 kΩ
    |
    +-------- GPIO 16 (RX2)
    |
  10 kΩ
    |
  10 kΩ
    |
   GND
```

Verifique os níveis de tensão antes de conectar o circuito. Não interligue as saídas de 5 V dos dois ESP32 enquanto estiverem alimentados por USB.

## 📡 Protocolo de comunicação

Foi desenvolvido um protocolo ASCII customizado, utilizando comunicação RS485 e CRC-8 para detecção de erros.

| Parâmetro | Configuração |
|---|---|
| Comunicação | Unidirecional |
| Velocidade RS485 | 9600 baud |
| Comunicação USB | 115200 baud |
| Configuração UART | 8N1 |
| Intervalo de transmissão | Aproximadamente 1 segundo |
| Detecção de erros | CRC-8 |
| Polinômio CRC | 0x07 |
| Timeout | 3 segundos |

### Estrutura do pacote

```text
$D,SEQ,TEMP100,POT*CRC\n
```

Exemplo real de uma mensagem transmitida:

```text
$D,170,3088,331*24
```

| Campo | Significado |
|---|---|
| $ | Início do pacote |
| D | Identificação da mensagem de dados |
| 170 | Número sequencial |
| 3088 | Temperatura de 30,88 °C |
| 331 | Valor ADC do potenciômetro |
| * | Separador do CRC |
| 24 | CRC-8 em hexadecimal |
| \n | Final da mensagem |

Após verificar e interpretar o pacote, o receptor encaminha os dados ao computador no seguinte formato:

```text
DATA,170,30.88,331
```

O sistema possui mecanismos de validação dos dados, detecção de pacotes inválidos, identificação de saltos na sequência e timeout de comunicação.

## 📊 Monitoramento gráfico

A aplicação foi desenvolvida utilizando:

- Python 3
- Tkinter
- PySerial
- Matplotlib

A interface apresenta:

- Gráfico de temperatura em função do tempo.
- Gráfico de posição angular em função do tempo.
- Valores instantâneos das grandezas.
- Seleção da porta serial.
- Contador de pacotes recebidos.
- Contador de avisos e erros.
- Terminal de comunicação.

### Conversão da posição angular

O ESP32 realiza a leitura do potenciômetro utilizando um ADC de 12 bits, fornecendo valores entre 0 e 4095.

A conversão para graus é realizada no Python:

```text
Ângulo estimado = (ADC / 4095) × 270°
```

O curso angular de 270° é uma estimativa configurável. Para medições mais precisas, é necessário calibrar o potenciômetro e os limites do ADC.

## 📂 Estrutura do repositório

```text
Projeto_ESP32_RS485/
│
├── ESP32_Transmissor/
│   └── ESP32_Transmissor.ino
│
├── ESP32_Receptor/
│   └── ESP32_Receptor.ino
│
├── Monitor_Python/
│   ├── monitor_rs485.py
│   ├── iniciar_monitor.bat
│   └── requirements.txt
│
├── LEIA-ME.txt
└── README.md
```

## 🚀 Como executar o projeto

### 1. Clonar o repositório

```bash
git clone https://github.com/Pedrovski2108/Projeto_ESP32_RS485.git
```

### 2. Configurar a Arduino IDE

Instale o suporte às placas ESP32 da Espressif e as seguintes bibliotecas:

- OneWire
- DallasTemperature

Carregue o código `ESP32_Transmissor.ino` no NodeMCU e o código `ESP32_Receptor.ino` no DevKit V1.

### 3. Instalar as dependências Python

Acesse a pasta do monitor:

```bash
cd Projeto_ESP32_RS485/Monitor_Python
```

Instale as dependências:

```bash
py -3 -m pip install pyserial matplotlib
```

### 4. Executar a aplicação

```bash
py -3 monitor_rs485.py
```

Também é possível executar o arquivo `iniciar_monitor.bat`.

Selecione a porta COM correspondente ao ESP32 receptor e clique em Conectar.

Certifique-se de que o Monitor Serial da Arduino IDE esteja fechado antes de conectar a aplicação Python.

## ✅ Resultados obtidos

O sistema foi montado e testado experimentalmente, apresentando funcionamento satisfatório na aquisição, transmissão, recepção e visualização dos dados.

Durante um dos testes realizados, foram registrados:

| Parâmetro | Resultado |
|---|---:|
| Pacotes recebidos | 101 |
| Avisos e erros registrados | 0 |
| Temperatura instantânea | 32,94 °C |
| Posição angular estimada | 69,4° |

Os resultados demonstram o funcionamento integrado dos componentes nas condições de bancada avaliadas.

## 💡 Possíveis aplicações

- Monitoramento industrial.
- Automação residencial.
- Sistemas embarcados.
- Monitoramento agrícola.
- Aquisição remota de dados.
- Sistemas de instrumentação eletrônica.

## 👨‍💻 Desenvolvedores

- **Pedro Alexandre Souza de Campos**
- **Thomas Cássio Nunes de Souza**

## 🎓 Informações acadêmicas

- **Instituição:** Instituto Federal de Mato Grosso (IFMT)
- **Curso:** Engenharia da Computação
- **Disciplina:** Microcontroladores
- **Professor:** Alberto Willian Mascarenhas
- **Ano:** 2026

## 📚 Referências

- [Documentação ESP32 — Espressif](https://docs.espressif.com/projects/arduino-esp32/en/latest/)
- [MAX485 — Analog Devices](https://www.analog.com/en/products/max485.html)
- [DS18B20 — Analog Devices](https://www.analog.com/en/products/ds18b20.html)
- [Documentação PySerial](https://pyserial.readthedocs.io/)
- [Documentação Matplotlib](https://matplotlib.org/)

---

Projeto desenvolvido para fins acadêmicos — IFMT, 2026.

