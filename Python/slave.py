#!/usr/bin/env pybricks-micropython
import socket
import time
from pybricks.ev3devices import Motor, GyroSensor, ColorSensor, UltrasonicSensor
from pybricks.parameters import Port, Color

# ==============================================================================
# CONFIGURAÇÃO DOS DISPOSITIVOS DO SLAVE
# ==============================================================================

# Sensor Giroscópio na porta S1 (para controle de curvas)
giro = GyroSensor(Port.S1)

# Novo sensor de cor virado para a direita na porta S4 (detecta cores das paredes da arena)
cor_parede = ColorSensor(Port.S4)

# Sensor de cor para a bolinha na garra na porta S2 (opcional/padrão, ajustar se necessário)
cor_bolinha_sensor = ColorSensor(Port.S2)

# Sensor ultrassônico esquerdo na porta S3 (opcional/padrão, ajustar se necessário)
sensor_esquerdo = UltrasonicSensor(Port.S3)

# Motor da garra na porta A (opcional/padrão, ajustar se necessário)
motor_garra = Motor(Port.A)
# Reseta o ângulo inicial da garra para 0 (garra deve ser iniciada levantada/recolhida)
motor_garra.reset_angle(0)

# ==============================================================================
# CONFIGURAÇÃO DE COMUNICAÇÃO (SOCKETS TCP)
# ==============================================================================
HOST = ''  # Escuta em todas as interfaces locais
PORT = 12345

# IP do Master será descoberto dinamicamente na primeira conexão recebida
master_ip = None

def enviar(comando):
    """
    Envia uma mensagem de resposta para o Master.
    Utiliza o IP do Master descoberto dinamicamente.
    """
    global master_ip
    if not master_ip:
        print("[ERRO] IP do Master ainda é desconhecido. Não foi possível enviar: {}".format(comando))
        return
    
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            # Conecta diretamente ao Master no IP de onde recebemos a conexão
            s.connect((master_ip, PORT))
            s.sendall(comando.encode())
    except Exception as e:
        print("[ERRO] Falha ao enviar resposta '{}' para o Master: {}".format(comando, e))

def receber():
    """
    Aguarda e recebe uma conexão contendo um comando vindo do Master.
    Configura automaticamente o IP do Master para futuras respostas.
    """
    global master_ip
    while True:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                # Permite reuso imediato da porta após fechar o socket
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind((HOST, PORT))
                s.listen(1)
                
                # Aceita a conexão vinda do Master
                conn, addr = s.accept()
                
                # Salva o IP do Master dinamicamente
                if master_ip != addr[0]:
                    master_ip = addr[0]
                    print("[INFO] IP do Master identificado como: {}".format(master_ip))
                
                with conn:
                    # Lê o comando recebido
                    return conn.recv(1024).decode().strip().lower()
        except Exception as e:
            print("[ERRO] Falha na escuta do socket: {}. Tentando novamente...".format(e))
            time.sleep(0.1)

# ==============================================================================
# LOOP PRINCIPAL DE EXECUÇÃO DO SLAVE
# ==============================================================================
print("[SLAVE] Inicializado e aguardando comandos do Master...")

while True:
    comando = receber()
    if not comando:
        continue
    
    print("Comando recebido: {}".format(comando))
    
    # --------------------------------------------------------------------------
    # CONTROLE DE MOVIMENTAÇÃO (CURVAS DE 90 GRAUS VIA GIROSCÓPIO)
    # --------------------------------------------------------------------------
    if comando == "curva90_direita":
        # Reseta o ângulo do giroscópio para 0 para medir o ângulo relativo desta curva
        giro.reset_angle(0)
        # O Master já iniciou a rotação dos motores, o Slave apenas monitora e avisa quando atingir o ângulo
        while giro.angle() < 85:
            time.sleep(0.01)
        enviar("curva90_direita_concluida")

    elif comando == "curva90_esquerda":
        # Reseta o ângulo do giroscópio para medir o ângulo relativo
        giro.reset_angle(0)
        # Monitora a curva para a esquerda (ângulos decrescentes/negativos)
        while giro.angle() > -85:
            time.sleep(0.01)
        enviar("curva90_esquerda_concluida")

    # --------------------------------------------------------------------------
    # SENSOR ULTRASSÔNICO ESQUERDO
    # --------------------------------------------------------------------------
    elif comando == "distancia_esquerda":
        dist = sensor_esquerdo.distance()
        enviar("distancia_esquerda:{}".format(dist))

    # --------------------------------------------------------------------------
    # AÇÕES DA GARRA E LEITURA DA BOLINHA
    # --------------------------------------------------------------------------
    elif comando == "baixar_garra":
        # Baixa a garra movendo o motor até a posição 90 graus
        motor_garra.run_target(200, 90)
        time.sleep(0.2)
        
        # Lê a cor da bolinha usando o sensor integrado na garra
        cor = cor_bolinha_sensor.color()
        
        # Mapeia a cor lida para o ID de cor esperado pelo Master (Padrão OBR/EV3)
        # 1: Preto (morto), 7: Marrom (morto), 6: Branco (vivo), 0: Sem cor/Desconhecido
        if cor == Color.BLACK:
            cor_id = 1
        elif cor == Color.BROWN:
            cor_id = 7
        elif cor == Color.WHITE:
            cor_id = 6
        else:
            cor_id = 0
            
        print("[INFO] Bolinha detectada com cor: {} (ID: {})".format(cor, cor_id))
        enviar("cor_bolinha:{}".format(cor_id))

    elif comando == "levantar_garra":
        # Retorna a garra para a posição inicial recolhida (0 graus)
        motor_garra.run_target(200, 0)

    elif comando == "depositar_bolinha":
        # Baixa a garra para soltar a bolinha na área
        motor_garra.run_target(200, 90)
        time.sleep(0.5)
        # Recolhe a garra de volta
        motor_garra.run_target(200, 0)

    # --------------------------------------------------------------------------
    # LEITURA DO NOVO SENSOR DE COR DA PAREDE (ZONA DE RESGATE)
    # --------------------------------------------------------------------------
    elif comando == "obter_cor_parede":
        # Lê a cor da parede apontada para a direita
        cor = cor_parede.color()
        
        # Mapeamento: Verde para Canto Vivo (alive), Vermelho para Canto Morto (dead)
        if cor == Color.GREEN:
            cor_str = "verde"
        elif cor == Color.RED:
            cor_str = "vermelho"
        else:
            cor_str = "outra"
            
        enviar("cor_parede:{}".format(cor_str))
