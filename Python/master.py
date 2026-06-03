#!/usr/bin/env pybricks-micropython
import socket
from pybricks.ev3devices import Motor, UltrasonicSensor, ColorSensor
from pybricks.parameters import Port, Color
import time

# ==============================================================================
# CONFIGURAÇÃO DOS MOTORES E SENSORES DO MASTER
# ==============================================================================

# Motores de tração (dois para cada lado)
motor_dir1 = Motor(Port.A)
motor_dir2 = Motor(Port.C)
motor_esq1 = Motor(Port.B)
motor_esq2 = Motor(Port.D)

# Sensores de cor frontais para seguimento de linha
cor_esq = ColorSensor(Port.S1)
cor_dir = ColorSensor(Port.S2)

# Sensores ultrassônicos para navegação e desvio
frontal = UltrasonicSensor(Port.S3)
direita = UltrasonicSensor(Port.S4)

# Parâmetros de velocidade e manobra
velocidade = 15
roda = 60

# Configurações de Rede (GUEST é o IP do Slave)
GUEST = '192.168.100.2'
PORT = 12345

# ==============================================================================
# COMUNICAÇÃO VIA SOCKETS TCP
# ==============================================================================

def enviar(comando):
    """
    Envia um comando para o robô Slave.
    """
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.connect((GUEST, PORT))
            s.sendall(comando.encode())
    except Exception as e:
        print("[ERRO] Falha ao enviar '{}': {}".format(comando, e))

def receber(comando):
    """
    Aguarda uma mensagem vinda do Slave correspondente ao comando esperado.
    Retorna o valor associado (se houver) ou a mensagem de status recebida.
    """
    while True:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind(('', PORT))  # Escuta em todas as interfaces locais
                s.listen(1)
                conn, addr = s.accept()
                with conn:
                    dados = conn.recv(1024).decode().strip().lower()
                    recebido = dados.split(':')
                    print("[INFO] Master recebeu:", recebido)
                    
                    if recebido[0] == comando:
                        # Retorna o valor após ':' se existir, senão retorna o comando
                        return recebido[1] if len(recebido) > 1 else recebido[0]
        except Exception as e:
            print("[ERRO] Falha na escuta do socket do Master: {}".format(e))
            time.sleep(0.1)

# ==============================================================================
# CONTROLE DE MOVIMENTAÇÃO BÁSICA
# ==============================================================================

def mover(esq_vel, dir_vel):
    """
    Aplica velocidade aos motores esquerdos e direitos multiplicada pelo fator de escala.
    """
    mult = 9
    motor_dir1.run(dir_vel * mult)
    motor_dir2.run(dir_vel * mult)
    motor_esq1.run(esq_vel * mult)
    motor_esq2.run(esq_vel * mult)

def parar():
    """
    Aciona o freio eletrônico em todos os motores.
    """
    motor_dir1.brake()
    motor_dir2.brake()
    motor_esq1.brake()
    motor_esq2.brake()

def jumpzinho():
    """
    Avança uma pequena distância fixa para passar por cima de interseções ou marcadores.
    """
    mover(velocidade, velocidade)
    time.sleep(25 / velocidade)

# ==============================================================================
# ALINHAMENTO E NAVEGAÇÃO DE SENSORES
# ==============================================================================

def distancia_esquerda():
    """
    Consulta o sensor ultrassônico esquerdo conectado ao Slave.
    """
    enviar("distancia_esquerda")
    return int(receber("distancia_esquerda"))

def obter_cor_parede():
    """
    Consulta o sensor de cor lateral (direita) conectado ao Slave para detectar a cor da parede.
    """
    enviar("obter_cor_parede")
    return receber("cor_parede")

def alinhar_parede():
    """
    Alinha o robô centralizando-o entre as duas paredes (esquerda e direita).
    Gira sobre o próprio eixo até que a diferença de distâncias seja <= 3 cm.
    """
    print("[INFO] Alinhando robô com as paredes do corredor...")
    limite = 3
    while True:
        dist_esq = distancia_esquerda()
        dist_dir = direita.distance()
        
        # Se não houver parede detectada à esquerda, cancela o alinhamento
        if dist_esq >= 40:
            break
            
        diferenca = dist_esq - dist_dir
        if abs(diferenca) <= limite:
            break
            
        if diferenca > 0:
            # Longe da esquerda, perto da direita -> gira para a direita
            mover(velocidade, -velocidade)
        else:
            # Perto da esquerda, longe da direita -> gira para a esquerda
            mover(-velocidade, velocidade)
        time.sleep(0.01)
    parar()

# ==============================================================================
# CONTROLE DE CURVAS DE 90 GRAUS (USANDO O GIROSCÓPIO DO SLAVE)
# ==============================================================================

def direita90():
    """
    Executa uma curva de 90 graus para a direita auxiliada pelo giroscópio do Slave.
    """
    mover(velocidade, -velocidade)
    enviar("curva90_direita")
    receber("curva90_direita_concluida")
    parar()

def esquerda90():
    """
    Executa uma curva de 90 graus para a esquerda auxiliada pelo giroscópio do Slave.
    """
    mover(-velocidade, velocidade)
    enviar("curva90_esquerda")
    receber("curva90_esquerda_concluida")
    parar()

# ==============================================================================
# MANOBRAS DE INTERSEÇÃO (MARCADORES VERDES OBR)
# ==============================================================================

def ver_verde(cor_dir_val, cor_esq_val):
    """
    Trata os marcadores verdes para curvas de 90° ou retorno de 180°.
    """
    if cor_dir_val == Color.GREEN or cor_esq_val == Color.GREEN:
        parar()
        time.sleep(0.05)
        cor_dir_val = cor_dir.color()
        cor_esq_val = cor_esq.color()
        
        # Caso 1: Dois Verdes (Retorno de 180°)
        if cor_dir_val == Color.GREEN and cor_esq_val == Color.GREEN:
            print("[INFO] Dois verdes detectados. Fazendo curva de 180°...")
            jumpzinho()
            # Gira para a esquerda
            mover(-velocidade, velocidade)
            # Aguarda o sensor direito encontrar a linha preta
            while cor_dir.color() != Color.BLACK:
                time.sleep(0.01)
            # Em seguida, o esquerdo
            while cor_esq.color() != Color.BLACK:
                time.sleep(0.01)
                
        # Caso 2: Verde na Direita (Curva de 90° à Direita)
        elif cor_dir_val == Color.GREEN and cor_esq_val != Color.GREEN:
            print("[INFO] Verde na direita detectado. Fazendo curva à direita...")
            jumpzinho()
            # Gira para a direita (esquerda avança, direita recua)
            mover(velocidade, -velocidade)
            # Aguarda o sensor esquerdo cruzar a linha preta primeiro
            while cor_esq.color() != Color.BLACK:
                time.sleep(0.01)
            # Depois aguarda o direito alinhar na linha preta
            while cor_dir.color() != Color.BLACK:
                time.sleep(0.01)
                
        # Caso 3: Verde na Esquerda (Curva de 90° à Esquerda)
        elif cor_dir_val != Color.GREEN and cor_esq_val == Color.GREEN:
            print("[INFO] Verde na esquerda detectado. Fazendo curva à esquerda...")
            jumpzinho()
            # Gira para a esquerda (esquerda recua, direita avança)
            mover(-velocidade, velocidade)
            # Aguarda o sensor direito cruzar a linha preta primeiro
            while cor_dir.color() != Color.BLACK:
                time.sleep(0.01)
            # Depois aguarda o esquerdo alinhar na linha preta
            while cor_esq.color() != Color.BLACK:
                time.sleep(0.01)

# ==============================================================================
# DESVIO DE OBSTÁCULOS (NAVEGAÇÃO EM CAIXA)
# ==============================================================================

def obstaculo():
    """
    Executa a manobra de contorno caso encontre um obstáculo na linha preta.
    """
    if frontal.distance() <= 10:
        print("[INFO] Obstáculo frontal detectado! Iniciando contorno...")
        direita90()
        
        # Avança até limpar a lateral do obstáculo (usando sensor esquerdo no Slave)
        while distancia_esquerda() < 25:
            mover(velocidade, velocidade)
            time.sleep(0.01)
        jumpzinho()
        
        esquerda90()
        # Avança ao longo do comprimento do obstáculo (usando sensor direito no Master)
        while direita.distance() < 25:
            mover(velocidade, velocity = velocidade)
            time.sleep(0.01)
        jumpzinho()
        
        esquerda90()
        # Avança de volta para interceptar a linha preta
        while cor_esq.color() != Color.BLACK and cor_esq.color() != Color.BROWN:
            mover(velocidade, velocidade)
            time.sleep(0.01)
            
        direita90()
        print("[INFO] Obstáculo contornado com sucesso.")

# ==============================================================================
# CONTROLE DE RESGATE NA ARENA
# ==============================================================================

DIST_PAREDE = 15
kP = 1.5

def seguir_parede_ate_cor(cor_alvo):
    """
    Segue a parede usando controle proporcional até o sensor lateral de cor
    do Slave detectar a cor correspondente à zona de resgate procurada.
    """
    print("[INFO] Seguindo a parede em busca da zona: {}".format(cor_alvo))
    while True:
        # Se houver parede na frente, faz a curva para continuar seguindo
        if frontal.distance() <= 12:
            parar()
            print("[INFO] Parede frontal encontrada na busca da área. Virando...")
            # Recua ligeiramente para ter espaço para a curva
            mover(-velocidade, -velocidade)
            time.sleep(0.3)
            parar()
            esquerda90()
            continue
            
        # Verifica a cor da parede
        cor_detectada = obter_cor_parede()
        if cor_detectada == cor_alvo:
            parar()
            print("[INFO] Chegou à zona de depósito correspondente!")
            break
            
        dist_dir = direita.distance()
        dist_esq = distancia_esquerda()
        
        # Controle Proporcional (Wall-Following)
        if dist_dir < 30:
            erro = dist_dir - DIST_PAREDE
            ajuste = erro * kP
            mover(velocidade + ajuste, velocidade - ajuste)
        elif dist_esq < 30:
            erro = dist_esq - DIST_PAREDE
            ajuste = erro * kP
            mover(velocidade - ajuste, velocidade + ajuste)
        else:
            mover(velocidade, velocidade)
            
        time.sleep(0.01)

def ir_canto_morto():
    """
    Navega até o canto dos robôs/bolinhas mortas (vermelho).
    """
    seguir_parede_ate_cor("vermelho")

def ir_canto_vivo():
    """
    Navega até o canto das bolinhas vivas (verde).
    """
    seguir_parede_ate_cor("verde")

vivos_resgatados = 0
mortos_resgatados = 0

def arena():
    """
    Modo Arena de Resgate: Executa o seguimento de parede, alinhamento,
    coleta de bolinhas e depósito nas respectivas áreas de resgate.
    """
    global vivos_resgatados, mortos_resgatados
    
    print("[INFO] Iniciando procedimentos na Arena de Resgate...")
    
    while vivos_resgatados < 2 or mortos_resgatados < 1:
        # Avança seguindo a parede até encontrar a parede frontal
        while frontal.distance() > 12:
            dist_dir = direita.distance()
            dist_esq = distancia_esquerda()
            
            if dist_dir < 30:
                erro = dist_dir - DIST_PAREDE
                ajuste = erro * kP
                mover(velocidade + ajuste, velocidade - ajuste)
            elif dist_esq < 30:
                erro = dist_esq - DIST_PAREDE
                ajuste = erro * kP
                mover(velocidade - ajuste, velocidade + ajuste)
            else:
                mover(velocidade, velocidade)
            time.sleep(0.01)
        
        parar()
        
        # Centraliza o robô entre as paredes para precisão da garra
        alinhar_parede()
        
        # Avança levemente em direção à bolinha
        mover(velocidade, velocidade)
        time.sleep(0.3)
        parar()
        
        # Coleta a bolinha usando o Slave
        enviar("baixar_garra")
        cor_bolinha = int(receber("cor_bolinha"))
        enviar("levantar_garra")
        
        # Determina o destino com base na cor da bolinha
        while True:
            if cor_bolinha == 1 or cor_bolinha == 7:
                # Bolinha Morta (Preto ou Marrom)
                ir_canto_morto()
                enviar("depositar_bolinha")
                mortos_resgatados += 1
                
                # Afasta-se da área de depósito
                mover(-velocidade, -velocidade)
                time.sleep(0.8)
                parar()
                esquerda90()
                break
                
            elif cor_bolinha == 6:
                # Bolinha Viva (Branco/Prata)
                ir_canto_vivo()
                enviar("depositar_bolinha")
                vivos_resgatados += 1
                
                # Afasta-se da área de depósito
                mover(-velocidade, -velocidade)
                time.sleep(0.8)
                parar()
                esquerda90()
                break
                
            else:
                print("[WARN] Nenhuma bolinha detectada ou cor desconhecida (ID: {}). Continuando busca...".format(cor_bolinha))
                # Dá um pequeno recuo para não colidir
                mover(-velocidade, -velocidade)
                time.sleep(0.5)
                parar()
                esquerda90()
                break

# ==============================================================================
# LOOP PRINCIPAL DE NAVEGAÇÃO POR SEGUIMENTO DE LINHA
# ==============================================================================

def main():
    print("[MASTER] Inicializado e seguindo linha...")
    while True:
        cor_dir_val = cor_dir.color()
        cor_esq_val = cor_esq.color()

        # Ambos sensores no preto/marrom: move em frente
        if (cor_dir_val == Color.BLACK or cor_dir_val == Color.BROWN) and (cor_esq_val == Color.BLACK or cor_esq_val == Color.BROWN):
            mover(velocidade, velocidade)
            
        # Sensor direito no branco (desvio para a esquerda detectado): ajusta para a direita
        elif cor_dir_val == Color.WHITE and (cor_esq_val == Color.BLACK or cor_esq_val == Color.BROWN):
            mover(velocidade + roda, velocidade - roda)
            
        # Sensor esquerdo no branco (desvio para a direita detectado): ajusta para a esquerda
        elif (cor_dir_val == Color.BLACK or cor_dir_val == Color.BROWN) and cor_esq_val == Color.WHITE:
            mover(velocidade - roda, velocidade + roda)
            
        # Parada total ao detectar faixa vermelha nos dois sensores
        elif cor_dir_val == Color.RED and cor_esq_val == Color.RED:
            # Confirmação da leitura de parada vermelha
            cor_dir_val = cor_dir.color()
            cor_esq_val = cor_esq.color()
            if cor_dir_val == Color.RED and cor_esq_val == Color.RED:
                print("[MASTER] Linha vermelha de chegada detectada. Encerrando execução.")
                parar()
                break
                
        # Caso ambos sensores saiam da linha (branco e branco ou verde)
        else:
            ver_verde(cor_dir_val, cor_esq_val)
            arena()
            obstaculo()
            mover(velocidade, velocidade)

if __name__ == '__main__':
    main()
