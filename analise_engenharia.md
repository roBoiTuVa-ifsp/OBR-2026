# Análise de Engenharia: Robô de Resgate OBR 2026 (Master-Slave)

Olá, pessoal! Bem-vindos à nossa análise detalhada da engenharia de software e hardware do nosso robô de resgate para a Olimpíada Brasileira de Robótica (OBR). 

Imagine que projetar um robô é como criar um pequeno ser vivo artificial: precisamos de um "cérebro" para processar dados, "músculos" para nos movermos e "sentidos" para perceber o mundo. No nosso robô, para termos potência de processamento e portas de conexão suficientes, usamos **dois cérebros (Bricks EV3)** que conversam entre si.

Neste documento, vamos destrinchar como essa tecnologia funciona, de forma simples e direta, usando conceitos de física e matemática que vocês já conhecem do segundo ano do Ensino Médio.

---

## 1. Arquitetura Master-Slave: Dois Cérebros Trabalhando Juntos

Na robótica, às vezes um único controlador não tem entradas suficientes para todos os sensores e motores de que precisamos. A solução da engenharia é usar uma arquitetura de **Mestre e Escravo (Master-Slave)**:

```mermaid
graph TD
    subgraph Master Brick EV3
        M_CPU[Processador Principal]
        M_Mot1[Motores de Tração A, B, C, D]
        M_CS1[Sensores de Linha S1, S2]
        M_US1[Ultrassônico Frontal S3]
        M_US2[Ultrassônico Direito S4]
    end
    
    subgraph Slave Brick EV3
        S_CPU[Processador Secundário]
        S_Gyro[Giroscópio S1]
        S_CSWall[Sensor Cor Parede S4]
        S_CSBall[Sensor Cor Bolinha S2]
        S_US3[Ultrassônico Esquerdo S3]
        S_Garra[Motor da Garra A]
    end
    
    M_CPU <-->|Rede Wi-Fi / Sockets TCP| S_CPU
```

*   **O Master (Mestre)**: É o comandante. Ele toma as decisões principais, controla os motores que movem as rodas e gerencia a navegação na linha preta.
*   **O Slave (Escravo)**: É o assistente especializado. Ele lê sensores adicionais (giroscópio, ultrassônico esquerdo, sensor de cor da parede e da bolinha) e controla a garra de resgate. Ele faz apenas o que o Master manda e reporta as respostas.

---

## 2. A Rede de Comunicação: Sockets TCP/IP

Como os dois blocos EV3 conversam? Eles usam a mesma tecnologia que a internet da sua casa ou do seu celular: **Sockets TCP/IP** através de uma rede local sem fio.

### O Conceito de Cliente e Servidor
Na nossa rede local, cada Brick tem um endereço de identificação único, chamado de **IP** (como o número de telefone de cada bloco).
*   O Master tem o IP `192.168.100.1` (presumido na mesma rede).
*   O Slave tem o IP `192.168.100.2`.
*   Eles se comunicam na porta de rede `12345`. Pense na porta como o "ramal" telefônico específico para este programa.

### Aprimoramento de Robustez no Código
No código corrigido, implementamos duas melhorias fundamentais de engenharia de redes:
1.  **Descoberta Dinâmica de IP (`master_ip`)**: Em vez de escrever o IP do Master de forma fixa ("hardcoded") no Slave, o Slave descobre quem é o Master assim que recebe a primeira mensagem dele (`addr[0]`). Isso evita que o robô pare de funcionar caso o IP do Master mude!
2.  **Reuso de Porta (`SO_REUSEADDR`)**: Quando fechamos uma conexão de rede no Python, o sistema operacional do EV3 segura a porta por alguns instantes por segurança. Sem o comando `setsockopt(..., SO_REUSEADDR, 1)`, se tentássemos reiniciar o robô rapidamente, ele daria o erro "Porta já em uso". Agora ele reinicia instantaneamente.

---

## 3. Seguimento de Linha (Seguidor de Luz Refletida)

Para seguir a linha preta no piso branco, o Master usa dois **Sensores de Cor** apontados para o chão (`cor_esq` e `cor_dir`). Eles medem a cor refletida.

### A Lógica das Condições:
*   **Ambos no Preto/Marrom**: O robô está centralizado na linha. Ele move ambos os motores para a frente com a mesma velocidade.
*   **Direito no Branco, Esquerdo no Preto**: O robô desviou para a esquerda (a roda direita saiu da linha). Para corrigir, ele precisa virar à direita. O motor esquerdo acelera e o direito reduz ou inverte (`mover(velocidade + roda, velocidade - roda)`).
*   **Esquerdo no Branco, Direito no Preto**: O robô desviou para a direita. Para corrigir, ele vira à esquerda (`mover(velocidade - roda, velocidade + roda)`).

### Correção de Curvas Verdes (Marcadores OBR)
Os marcadores verdes nas curvas indicam para onde o robô deve virar em cruzamentos. No código original, a direção de giro estava invertida! Corrigimos isso:
*   Se o verde está na **direita**, o robô gira no próprio eixo para a **direita** (`mover(velocidade, -velocidade)`).
*   Se o verde está na **esquerda**, o robô gira para a **esquerda** (`mover(-velocidade, velocidade)`).

```python
# Aguarda o sensor oposto encontrar a linha preta para garantir o alinhamento pós-curva
while cor_esq.color() != Color.BLACK:
    time.sleep(0.01)
```

---

## 4. O Seguidor de Parede: Controle Proporcional (P)

Na área de resgate (Arena), não há linhas pretas no chão. O robô deve navegar desviando de obstáculos e encontrando as paredes. Usamos os sensores ultrassônicos para seguir a parede a uma distância segura de **15 cm** (`DIST_PAREDE`).

Para que o robô ande suavemente sem colidir e sem ziguezaguear de forma brusca, usamos um **Controle Proporcional (P)**.

### A Matemática por trás do Controle Proporcional:
O robô calcula o **Erro** ($e$), que é a diferença entre a distância medida pelo sensor ($d$) e a distância ideal desejada ($DIST\_PAREDE = 15$ cm):

$$e = d - DIST\_PAREDE$$

Se o erro for positivo, o robô está muito longe. Se for negativo, está muito perto.
O **Ajuste** ($\Delta v$) de velocidade aplicado nos motores é proporcional a esse erro, multiplicado por uma constante de sensibilidade chamada **Ganho Proporcional** ($k_P$):

$$\Delta v = e \times k_P$$

Se estivermos seguindo a parede da **direita**:
*   **Longe da parede ($d = 20$ cm)**:
    $$e = 20 - 15 = 5 \text{ cm}$$
    $$\Delta v = 5 \times 1.5 = 7.5 \text{ deg/s}$$
    O Master aplica:
    $$\text{Velocidade Esquerda} = velocidade + \Delta v = 15 + 7.5 = 22.5$$
    $$\text{Velocidade Direita} = velocidade - \Delta v = 15 - 7.5 = 7.5$$
    Como o motor esquerdo está mais rápido, o robô faz uma curva suave para a **direita** (em direção à parede).
*   **Perto da parede ($d = 10$ cm)**:
    $$e = 10 - 15 = -5 \text{ cm}$$
    $$\Delta v = -5 \times 1.5 = -7.5 \text{ deg/s}$$
    $$\text{Velocidade Esquerda} = 15 + (-7.5) = 7.5$$
    $$\text{Velocidade Direita} = 15 - (-7.5) = 22.5$$
    A roda direita gira mais rápido, fazendo o robô desviar para a **esquerda** (afastando-se da parede).

---

## 5. Curvas Precisas com Giroscópio (Integração Numérica)

Curvas por tempo (ex: "gire por 1 segundo") são muito imprecisas porque dependem do nível de bateria e do atrito do piso. Por isso, usamos o **Sensor de Giroscópio** (`giro`) no Slave para fazer curvas exatas de 90°.

### Como o Giroscópio funciona?
O sensor giroscópio mede a **velocidade angular** (quantos graus o robô gira por segundo). Para saber o ângulo total girado, o processador calcula a **integral** do tempo (soma continuamente as pequenas variações de ângulo em intervalos de tempo minúsculos, ex: a cada 0.01s):

$$\theta \approx \sum (\omega \times \Delta t)$$

### Correção do Bug de Acúmulo
No código original, havia um bug crítico: o giroscópio nunca era resetado. Assim, na primeira curva de 90° o robô funcionava, mas na segunda curva o ângulo acumulado já estava em 90° e o loop terminava instantaneamente sem que o robô girasse física e espacialmente.

Corrigimos isso adicionando `giro.reset_angle(0)` no Slave exatamente no início de cada comando de curva.

---

## 6. O Algoritmo de Resgate e Máquina de Estados

A Arena de resgate funciona como uma **Máquina de Estados**, onde o robô executa ações sequenciais com base nos sensores:

```mermaid
stateDiagram-v2
    [*] --> BuscarBolinha : Wall-Following (Seguir Parede)
    BuscarBolinha --> AlinharGarra : Ultrassônico Frontal <= 12cm
    AlinharGarra --> ColetarBolinha : Alinha Centro e Avança
    ColetarBolinha --> ClassificarCor : Baixa Garra e Lê Cor
    ClassificarCor --> IrCantoMorto : Bolinha Preta/Marrom (ID 1/7)
    ClassificarCor --> IrCantoVivo : Bolinha Branca (ID 6)
    ClassificarCor --> BuscarBolinha : Sem Bolinha (ID 0)
    IrCantoMorto --> DepositarBolinha : Detectou Parede Vermelha
    IrCantoVivo --> DepositarBolinha : Detectou Parede Verde
    DepositarBolinha --> RecuarEAfastar : Solta Bolinha na Garra
    RecuarEAfastar --> BuscarBolinha : Volta a Procurar
```

### O Novo Sensor de Parede na Prática
O robô agora conta com um sensor de cor apontado para o seu lado direito (`cor_parede` no Slave).
Quando o robô recolhe a bolinha e precisa depositá-la:
1.  Ele inicia a busca da zona correta seguindo as paredes do ambiente.
2.  Enquanto navega, o Master pergunta continuamente ao Slave: `"obter_cor_parede"`.
3.  Se a bolinha resgatada for **Viva (branca)**, o robô segue a parede até que o Slave responda `"verde"`.
4.  Se for **Morta (preta/marrom)**, segue até que o Slave responda `"vermelho"`.
5.  Ao detectar a cor correta, ele para, abre a garra, deposita a bolinha, recua 20 cm e faz uma curva de 90° à esquerda para continuar procurando as outras bolinhas sem colidir com as paredes de canto.

---

## Conclusão: O que aprendemos com este projeto?

A engenharia de robôs exige a união harmoniosa de várias disciplinas:
*   **Física (Mecânica e Ondas)**: Entender a distância por ultrassom (tempo de ida e volta do som) e a leitura de reflexão de luz.
*   **Matemática (Cálculo e Álgebra)**: Equacionar o controle Proporcional e compreender a integração numérica do giroscópio.
*   **Engenharia de Software (Redes e Concorrência)**: Resolver problemas de concorrência de sockets, estruturar pacotes de rede e criar tolerância a falhas para que o robô nunca trave na pista.

Com as correções efetuadas, o código agora é limpo, modular, robusto contra falhas de conexão de rede e extremamente preciso na locomoção espacial e lógica!
