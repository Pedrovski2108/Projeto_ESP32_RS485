#include <Arduino.h>
#include <string.h>
#include <stdio.h>

const int PINO_RX = 16;  // RO do MAX485, atraves do divisor de tensao
const int PINO_TX = 17;  // UART2, sem fio neste ESP32
const int PINO_DIR = 25; // DE e /RE unidos
const unsigned long TIMEOUT_MS = 3000;

char quadro[64];
size_t tamanho = 0;
bool recebendo = false;
bool temSequencia = false;
uint16_t ultimaSequencia = 0;
unsigned long ultimoValido = 0;
bool timeoutAvisado = false;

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

int hexValor(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  return -1;
}

void processar(char* msg) {
  char* asterisco = strchr(msg, '*');
  if (!asterisco || strlen(asterisco + 1) != 2) {
    Serial.println("ERR,Formato do quadro invalido");
    return;
  }
  int h = hexValor(asterisco[1]);
  int l = hexValor(asterisco[2]);
  if (h < 0 || l < 0) {
    Serial.println("ERR,CRC em formato invalido");
    return;
  }
  uint8_t crcRecebido = (uint8_t)((h << 4) | l);
  *asterisco = '\0';
  if (crc8(msg) != crcRecebido) {
    Serial.println("ERR,CRC incorreto - pacote descartado");
    return;
  }

  unsigned int seq;
  long temp100;
  int pot;
  int consumido = 0;
  if (sscanf(msg, "D,%u,%ld,%d%n", &seq, &temp100, &pot, &consumido) != 3 ||
      msg[consumido] != '\0' || seq > 65535 ||
      temp100 < -5500 || temp100 > 12500 || pot < 0 || pot > 4095) {
    Serial.println("ERR,Campos ou valores invalidos");
    return;
  }

  if (temSequencia && (uint16_t)seq != (uint16_t)(ultimaSequencia + 1)) {
    Serial.printf("ERR,Salto de sequencia: esperado %u recebido %u\n",
                  (unsigned)(uint16_t)(ultimaSequencia + 1), seq);
  }
  ultimaSequencia = (uint16_t)seq;
  temSequencia = true;
  ultimoValido = millis();
  timeoutAvisado = false;

  // Formato USB usado pelo monitor Python.
  Serial.printf("DATA,%u,%.2f,%d\n", seq, temp100 / 100.0, pot);
}

void setup() {
  pinMode(PINO_DIR, OUTPUT);
  digitalWrite(PINO_DIR, LOW); // MAX485 permanentemente em recepcao
  Serial.begin(115200);
  Serial2.begin(9600, SERIAL_8N1, PINO_RX, PINO_TX);
  ultimoValido = millis();
  Serial.println("INFO,Receptor RS485 iniciado");
}

void loop() {
  while (Serial2.available()) {
    char c = (char)Serial2.read();
    if (c == '$') { // Novo inicio: permite recuperar sincronismo
      if (recebendo && tamanho > 0) Serial.println("ERR,Quadro incompleto");
      recebendo = true;
      tamanho = 0;
    } else if (recebendo) {
      if (c == '\n') {
        quadro[tamanho] = '\0';
        processar(quadro);
        recebendo = false;
        tamanho = 0;
      } else if (tamanho < sizeof(quadro) - 1) {
        quadro[tamanho++] = c;
      } else {
        Serial.println("ERR,Quadro muito longo");
        recebendo = false;
        tamanho = 0;
      }
    }
  }
  if (!timeoutAvisado && millis() - ultimoValido > TIMEOUT_MS) {
    Serial.println("ERR,Sem pacotes validos ha mais de 3 segundos");
    timeoutAvisado = true;
    temSequencia = false;
    recebendo = false;
    tamanho = 0;
  }
  delay(2);
}
