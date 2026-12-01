#include <Arduino.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include <math.h>

const int PINO_DS18B20 = 4;
const int PINO_POT = 34;
const int PINO_RX = 16;  // UART2, sem fio neste ESP32
const int PINO_TX = 17;  // DI do MAX485
const int PINO_DIR = 25; // DE e /RE unidos
const unsigned long INTERVALO_MS = 1000;

OneWire oneWire(PINO_DS18B20);
DallasTemperature sensor(&oneWire);
uint16_t sequencia = 0;
unsigned long ultimaLeitura = 0;

// CRC-8: polinomio 0x07, valor inicial 0x00, sem reflexao.
uint8_t crc8(const char* dados) {
  uint8_t crc = 0;
  while (*dados) {
    crc ^= (uint8_t)*dados++;
    for (int i = 0; i < 8; i++) {
      crc = (crc & 0x80) ? (uint8_t)((crc << 1) ^ 0x07)
                         : (uint8_t)(crc << 1);
    }
  }
  return crc;
}

void transmitir(float temperatura, int pot) {
  // Temperatura em centesimos de grau: 28.50 C -> 2850.
  long temp100 = lroundf(temperatura * 100.0f);
  char corpo[48];
  char pacote[64];
  snprintf(corpo, sizeof(corpo), "D,%u,%ld,%d", (unsigned)sequencia, temp100, pot);
  snprintf(pacote, sizeof(pacote), "$%s*%02X\n", corpo, (unsigned)crc8(corpo));

  digitalWrite(PINO_DIR, HIGH); // Habilita transmissao, desabilita recepcao
  delayMicroseconds(20);
  Serial2.print(pacote);
  Serial2.flush(); // Aguarda o envio dos bits antes de desabilitar o driver
  digitalWrite(PINO_DIR, LOW);

  Serial.printf("TX | Seq: %u | Temp: %.2f C | POT: %d | Pacote: %s",
                (unsigned)sequencia, temperatura, pot, pacote);
  sequencia++;
}

void setup() {
  pinMode(PINO_DIR, OUTPUT);
  digitalWrite(PINO_DIR, LOW);
  Serial.begin(115200);
  Serial2.begin(9600, SERIAL_8N1, PINO_RX, PINO_TX);
  analogReadResolution(12);
  sensor.begin();
  sensor.setResolution(12);
  sensor.setWaitForConversion(true);
  ultimaLeitura = millis() - INTERVALO_MS;
  Serial.println("Transmissor RS485 iniciado.");
}

void loop() {
  if (millis() - ultimaLeitura < INTERVALO_MS) {
    delay(2);
    return;
  }
  ultimaLeitura = millis();

  sensor.requestTemperatures(); // Conversao a 12 bits: ate 750 ms
  float temperatura = sensor.getTempCByIndex(0);
  int pot = analogRead(PINO_POT);

  if (!isfinite(temperatura) || temperatura < -55.0f || temperatura > 125.0f) {
    Serial.println("ERRO: DS18B20 desconectado ou leitura invalida.");
    return; // Nao envia uma temperatura invalida
  }
  transmitir(temperatura, pot);
}
