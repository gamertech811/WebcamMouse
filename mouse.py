import cv2
import mediapipe as mp
import pyautogui as pg
import math
from collections import deque
import threading, queue
import time

movimentos = queue.Queue()

def mover_mouse():
    while True:
        try:
            x, y = movimentos.get(timeout=0.05)
            pg.moveTo(x, y)
        except:
            pass

threading.Thread(target=mover_mouse, daemon=True).start()

SUAVIZACAO = 3
FATOR_TELA = 1.3
DURACAO_MOV = 0.02
PINCA_APERTA = 0.8
PINCA_SOLTA = 1.0

pg.FAILSAFE = False
image = False
controle_ativo = False
texto_ativo = ""
texto_tempo = 0

def distancia(p1, p2):
    return math.hypot(p2[0]-p1[0], p2[1]-p1[1])

def media(lista):
    return sum(lista)/len(lista)

def get_valid_camera():
    for i in range(5):
        cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
        ret, _ = cap.read()
        cap.release()
        if ret:
            print(f"Câmera detectada no índice {i}")
            return i
    print("Nenhuma câmera encontrada!")
    exit(1)

video = cv2.VideoCapture(get_valid_camera(), cv2.CAP_DSHOW)

hand = mp.solutions.hands
Hand = hand.Hands(max_num_hands=1,min_detection_confidence=0.6, min_tracking_confidence=0.5)
mpDraw = mp.solutions.drawing_utils

sc_w, sc_h = pg.size()
hist_x, hist_y = deque(maxlen=SUAVIZACAO), deque(maxlen=SUAVIZACAO)
clicando = False
prev_time = 0

while True:
    check, img = video.read()
    img = cv2.flip(img, 1)
    imgRGB = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    results = Hand.process(imgRGB)
    h, w, _ = img.shape
    pontos = []

    if results.multi_hand_landmarks:
        for points in results.multi_hand_landmarks:
            mpDraw.draw_landmarks(img, points, hand.HAND_CONNECTIONS)
            for id, cord in enumerate(points.landmark):
                cx, cy = int(cord.x * w), int(cord.y * h)
                pontos.append((cx, cy))

        if pontos:
            dist_pinça = distancia(pontos[4], pontos[8])
            dist_dedao = distancia(pontos[4], pontos[3])
            dist_anelar = distancia(pontos[4], pontos[16])
            dist_mindinho = distancia(pontos[4], pontos[20])
            dist_medio = distancia(pontos[4], pontos[12])

            ### PARTE DOS GESTOS( OU TENTATIVA DELES )

            if pontos[12][1] < pontos[10][1] and pontos[20][1] < pontos[18][1] and pontos[4][0] < pontos[3][0] and pontos[8][1] > pontos[6][1] and pontos[16][1] > pontos[14][1]:
                image = True
            elif pontos[12][1] < pontos[10][1] and pontos[20][1] < pontos[18][1] and pontos[4][0] > pontos[3][0] and pontos[8][1] > pontos[6][1] and pontos[16][1] > pontos[14][1]:
                image = False

            # if dist_mindinho < dist_dedao * 1.1:
            if dist_medio < dist_dedao * 0.7 and dist_mindinho < dist_dedao * 1.1 and pontos[8][1] < pontos[6][1] and pontos[16][1] < pontos[14][1]:
                controle_ativo = True
                texto_ativo = "Controle ativado"
                texto_tempo = time.time()
            elif (dist_pinça < dist_dedao * 0.7 and dist_anelar < dist_dedao and pontos[12][1] < pontos[10][1] and pontos[20][1] < pontos[18][1]):
            # elif (pontos[8][1] < pontos[6][1] and pontos[12][1] > pontos[10][1] and pontos[16][1] > pontos[14][1] and pontos[20][1] < pontos[18][1]):
                controle_ativo = False
                texto_ativo = "Controle desativado"
                texto_tempo = time.time()

            if controle_ativo:
                if not clicando and dist_dedao > dist_anelar * PINCA_APERTA:
                    pg.rightClick()

                cx_mao = int(sum(p[0] for p in pontos) / len(pontos))
                cy_mao = int(sum(p[1] for p in pontos) / len(pontos))

                hist_x.append(cx_mao)
                hist_y.append(cy_mao)

                if len(hist_x) >= 1:
                    x_medio = int(media(hist_x))
                    y_medio = int(media(hist_y))
                    ms_x = int((x_medio / w) * sc_w * FATOR_TELA)
                    ms_y = int((y_medio / h) * sc_h * FATOR_TELA)

                    if movimentos.qsize() > 2:
                        with movimentos.mutex:
                            movimentos.queue.clear()
                    movimentos.put((ms_x, ms_y))

                    if not results.multi_hand_landmarks:
                        with movimentos.mutex:
                            movimentos.queue.clear()
                        continue

                if not clicando and dist_pinça < dist_dedao * PINCA_APERTA:
                    pg.mouseDown()
                    clicando = True
                elif clicando and dist_pinça > dist_dedao * PINCA_SOLTA:
                    pg.mouseUp()
                    clicando = False

    if image:
        curr_time = time.time()
        fps = 1 / (curr_time - prev_time) if curr_time - prev_time > 0 else 0
        prev_time = curr_time
        cv2.putText(img, f'FPS: {int(fps)}', (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 1, (0,255,0), 2)
        if texto_ativo and time.time() - texto_tempo < 2:
            cv2.putText(img, texto_ativo, (10, 80), cv2.FONT_HERSHEY_SIMPLEX, 1, (0,255,255), 2)
        cv2.imshow("camera", img)

    if cv2.waitKey(1) & 0xFF == 27:
        break
    # cv2.imshow("img",img)

video.release()
cv2.destroyAllWindows()
