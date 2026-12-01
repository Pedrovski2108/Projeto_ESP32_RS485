"""Monitor USB/serial para o projeto ESP32 + RS485."""
import math
import time
import tkinter as tk
from tkinter import ttk, messagebox
from collections import deque

import serial
from serial.tools import list_ports
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

BAUD = 115200
JANELA = 120  # segundos visiveis nos graficos
TIMEOUT = 3.5

# Ajuste conforme o curso útil real do potenciômetro e a calibração do ADC.
ANGULO_MAX = 270.0  # graus (valor inicial estimado)
ADC_MIN = 0
ADC_MAX = 4095


def adc_para_angulo(adc):
    """Estima a posição angular por interpolação linear."""
    proporcao = (adc - ADC_MIN) / (ADC_MAX - ADC_MIN)
    return max(0.0, min(1.0, proporcao)) * ANGULO_MAX


def interpretar(linha):
    """Valida uma linha DATA produzida pelo receptor."""
    campos = linha.split(',')
    if len(campos) != 4 or campos[0] != 'DATA':
        raise ValueError('Formato DATA invalido')
    seq, temp, pot = int(campos[1]), float(campos[2]), int(campos[3])
    if not (0 <= seq <= 65535 and math.isfinite(temp) and -55 <= temp <= 125 and 0 <= pot <= 4095):
        raise ValueError('Valores fora da faixa')
    return seq, temp, pot


class Monitor:
    def __init__(self, root):
        self.root = root
        root.title('Monitor ESP32 | RS485')
        root.geometry('1100x760')
        root.minsize(700, 540)
        self.porta = None
        self.buffer = bytearray()
        self.inicio = time.monotonic()
        self.ultimo = None
        self.amostras = deque(maxlen=1000)
        self.recebidos = 0
        self.erros = 0
        self.porta_var = tk.StringVar()
        self.status = tk.StringVar(value='Desconectado')
        self.temp_var = tk.StringVar(value='-- °C')
        self.pot_var = tk.StringVar(value='-- °')
        self.contagem = tk.StringVar(value='Pacotes: 0 | Avisos/erros: 0')
        self.sujo = False

        barra = ttk.Frame(root, padding=10)
        barra.pack(fill='x')
        ttk.Label(barra, text='Porta serial:').pack(side='left')
        self.combo = ttk.Combobox(barra, textvariable=self.porta_var, state='readonly', width=14)
        self.combo.pack(side='left', padx=6)
        ttk.Button(barra, text='Atualizar portas', command=self.atualizar_portas).pack(side='left', padx=4)
        self.botao = ttk.Button(barra, text='Conectar', command=self.alternar)
        self.botao.pack(side='left', padx=4)
        ttk.Label(barra, textvariable=self.status).pack(side='left', padx=12)

        valores = ttk.Frame(root, padding=(10, 0, 10, 8))
        valores.pack(fill='x')
        for coluna, titulo, variavel in [(0, 'Temperatura', self.temp_var), (1, 'Posição angular estimada', self.pot_var)]:
            caixa = ttk.LabelFrame(valores, text=titulo, padding=8)
            caixa.grid(row=0, column=coluna, sticky='ew', padx=4)
            ttk.Label(caixa, textvariable=variavel, font=('Segoe UI', 19, 'bold')).pack(anchor='w')
            valores.columnconfigure(coluna, weight=1)
        ttk.Label(root, textvariable=self.contagem, padding=(14, 0)).pack(anchor='w')

        figura = Figure(figsize=(9, 5), dpi=100, layout='constrained')
        self.ax_t = figura.add_subplot(211)
        self.ax_p = figura.add_subplot(212)
        self.lt, = self.ax_t.plot([], [], color='#d64b39', linewidth=1.8)
        self.lp, = self.ax_p.plot([], [], color='#2468ae', linewidth=1.8)
        self.ax_t.set(title='Temperatura em função do tempo', ylabel='Temperatura (°C)', xlabel='Tempo (s)')
        self.ax_p.set(title='Posição angular estimada em função do tempo', ylabel='Ângulo (°)', xlabel='Tempo (s)')
        for ax in (self.ax_t, self.ax_p):
            ax.grid(True, alpha=0.25)
            ax.set_xlim(0, 15)
        self.ax_t.set_ylim(0, 50)
        self.ax_p.set_ylim(0, ANGULO_MAX)
        self.canvas = FigureCanvasTkAgg(figura, master=root)
        self.canvas.get_tk_widget().pack(fill='both', expand=True, padx=10)
        self.canvas.draw()

        terminal = ttk.LabelFrame(root, text='Terminal de comunicação', padding=5)
        terminal.pack(fill='x', padx=10, pady=(2, 10))
        self.log = tk.Text(terminal, height=7, state='disabled', wrap='none', font=('Consolas', 10))
        barra_log = ttk.Scrollbar(terminal, command=self.log.yview)
        self.log.configure(yscrollcommand=barra_log.set)
        barra_log.pack(side='right', fill='y')
        self.log.pack(side='left', fill='both', expand=True)
        self.atualizar_portas()
        root.protocol('WM_DELETE_WINDOW', self.fechar)
        root.after(100, self.ler_serial)
        root.after(250, self.atualizar_graficos)

    def registrar(self, mensagem):
        self.log.configure(state='normal')
        self.log.insert('end', f'[{time.strftime("%H:%M:%S")}] {mensagem}\n')
        linhas = int(self.log.index('end-1c').split('.')[0])
        if linhas > 500:
            self.log.delete('1.0', f'{linhas - 400}.0')
        self.log.see('end')
        self.log.configure(state='disabled')

    def atualizar_portas(self):
        portas = [p.device for p in list_ports.comports()]
        self.combo['values'] = portas
        if self.porta is None and self.porta_var.get() not in portas:
            self.porta_var.set(portas[0] if portas else '')

    def alternar(self):
        if self.porta is not None:
            self.desconectar()
            return
        nome = self.porta_var.get()
        if not nome:
            messagebox.showwarning('Porta serial', 'Selecione a porta COM do ESP32 receptor.')
            return
        try:
            self.porta = serial.Serial(nome, BAUD, timeout=0)
        except (serial.SerialException, OSError) as e:
            messagebox.showerror('Erro de conexão', str(e))
            return
        self.buffer.clear()
        self.amostras.clear()
        self.inicio = time.monotonic()
        self.ultimo = None
        self.recebidos = self.erros = 0
        self.temp_var.set('-- °C')
        self.pot_var.set('-- °')
        self.atualizar_contagem()
        self.sujo = True
        self.combo.configure(state='disabled')
        self.botao.configure(text='Desconectar')
        self.status.set('Conectado; aguardando dados...')
        self.registrar(f'Conectado a {nome} | {BAUD} baud')

    def desconectar(self):
        if self.porta is not None:
            try:
                self.porta.close()
            except (serial.SerialException, OSError):
                pass
        self.porta = None
        self.combo.configure(state='readonly')
        self.botao.configure(text='Conectar')
        self.status.set('Desconectado')
        self.temp_var.set('-- °C')
        self.pot_var.set('-- °')
        self.registrar('Porta serial fechada.')

    def atualizar_contagem(self):
        self.contagem.set(f'Pacotes: {self.recebidos} | Avisos/erros: {self.erros}')

    def processar_linha(self, linha):
        if not linha:
            return
        self.registrar(linha)
        if linha.startswith('ERR,'):
            self.erros += 1
        elif linha.startswith('DATA,'):
            try:
                seq, temp, pot = interpretar(linha)
            except ValueError:
                self.erros += 1
                self.registrar('Monitor: pacote USB inválido; descartado.')
            else:
                agora = time.monotonic()
                t = agora - self.inicio
                # Interrompe a linha visual se houve uma falha de comunicacao.
                if self.ultimo is not None and agora - self.ultimo > TIMEOUT:
                    self.amostras.append((t, math.nan, math.nan))
                self.ultimo = agora
                angulo = adc_para_angulo(pot)
                self.amostras.append((t, temp, angulo))
                self.temp_var.set(f'{temp:.2f} °C')
                self.pot_var.set(f'{angulo:.1f} °')
                self.recebidos += 1
                self.status.set(f'Recebendo | Seq. {seq}')
                self.sujo = True
        self.atualizar_contagem()

    def ler_serial(self):
        if self.porta is not None:
            try:
                disponivel = self.porta.in_waiting
                if disponivel:
                    self.buffer.extend(self.porta.read(min(disponivel, 8192)))
                    while b'\n' in self.buffer:
                        linha, _, restante = self.buffer.partition(b'\n')
                        self.buffer = bytearray(restante)
                        self.processar_linha(linha.decode('ascii', errors='replace').strip())
                    if len(self.buffer) > 4096:
                        self.buffer.clear()
                        self.erros += 1
                        self.atualizar_contagem()
                        self.registrar('Monitor: linha USB longa demais; descartada.')
                referencia = self.ultimo if self.ultimo is not None else self.inicio
                if time.monotonic() - referencia > TIMEOUT:
                    self.status.set('Sem dados válidos recentes')
                    self.temp_var.set('-- °C')
                    self.pot_var.set('-- °')
            except (serial.SerialException, OSError) as e:
                self.registrar(f'Erro serial: {e}')
                self.desconectar()
        self.root.after(100, self.ler_serial)

    def atualizar_graficos(self):
        if self.sujo:
            if self.amostras:
                fim = self.amostras[-1][0]
                while self.amostras and self.amostras[0][0] < fim - JANELA:
                    self.amostras.popleft()
                x, temp, angulo = zip(*self.amostras)
                self.lt.set_data(x, temp)
                self.lp.set_data(x, angulo)
                for ax in (self.ax_t, self.ax_p):
                    ax.set_xlim(max(0, fim - JANELA), max(15, fim + 1))
                validos = [v for v in temp if math.isfinite(v)]
                margem = max(1, (max(validos) - min(validos)) * 0.12)
                self.ax_t.set_ylim(min(validos) - margem, max(validos) + margem)
            else:
                self.lt.set_data([], [])
                self.lp.set_data([], [])
                self.ax_t.set_ylim(0, 50)
                for ax in (self.ax_t, self.ax_p):
                    ax.set_xlim(0, 15)
            self.canvas.draw_idle()
            self.sujo = False
        self.root.after(250, self.atualizar_graficos)

    def fechar(self):
        if self.porta is not None:
            self.desconectar()
        self.root.destroy()


if __name__ == '__main__':
    root = tk.Tk()
    Monitor(root)
    root.mainloop()
