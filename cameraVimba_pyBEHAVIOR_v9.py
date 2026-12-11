# -*- coding: utf-8 -*-
"""
Created on Wed Dec  2 17:28:58 2026

@author: jjouvion
"""

import csv
import os
import queue
import sys
import threading
import time
import cv2
import serial
from vmbpy import *

# Récupérer le dossier transmis par pyBEHAVIOR_v8.py (ou utiliser un dossier par défaut en mode autonome)
if len(sys.argv) > 1 and sys.argv[1].strip():
  OUTPUT_DIR = sys.argv[1].strip()
else:
  camera_root = (
      r"D:/Vimba_camera" if os.path.isdir("D:/")
      else os.path.join(os.environ.get("LOCALAPPDATA") or os.path.dirname(__file__), "Vimba_camera")
  )
  OUTPUT_DIR = os.path.join(camera_root, "standalone_session")

OUTPUT_FILE = os.path.join(OUTPUT_DIR, "Video.avi")
PREVIEW_FILE = os.path.join(OUTPUT_DIR, "preview.png")
STOP_FILE = os.path.join(OUTPUT_DIR, "camera.stop")
METADATA_FILE = os.path.join(OUTPUT_DIR, "Video_frame_ids.csv")
XML_CONFIG_FILE = sys.argv[2] if len(sys.argv) > 2 else "D:/test_camera/chronology_settings2.xml"
MODE = sys.argv[3] if len(sys.argv) > 3 else "preview-and-arm"
FPS = 30.0

# Configuration de la communication série avec l'Arduino
ARDUINO_PORT = "COM4"  # <-- Modifiez avec le port COM de votre Arduino
ARDUINO_BAUD = 9600
PREVIEW_PULSE_DURATION_S = 0.05  # 50 ms

frame_queue = queue.Queue(maxsize=200)
stop_event = threading.Event()
first_trigger_received = threading.Event()
last_frame_time = 0.0


def connect_arduino(port: str, baud: int):
  """Ouvre la connexion série avec l'Arduino et attend son initialisation."""
  try:
    arduino = serial.Serial(port=port, baudrate=baud, timeout=1)
    time.sleep(2.0)  # Délai nécessaire après le reset de l'Arduino
    arduino.reset_input_buffer()
    print(f"[Arduino] Connecté sur {port} ({baud} bauds).")
    return arduino
  except Exception as e:
    print(f"[Arduino] Impossible de se connecter sur {port} : {e}")
    return None


def video_writer_worker(width, height):
  fourcc = cv2.VideoWriter_fourcc(*"XVID")
  video_writer = cv2.VideoWriter(
      OUTPUT_FILE, fourcc, FPS, (width, height), isColor=False
  )

  print("[Worker] Enregistreur vidéo et CSV démarrés.")
  frame_count = 0

  with open(METADATA_FILE, mode="w", newline="") as csv_file:
    csv_writer = csv.writer(csv_file)
    csv_writer.writerow(
        ["video_frame_index", "camera_frame_id", "camera_timestamp_ns", "pc_timestamp_s"]
    )

    while not stop_event.is_set() or not frame_queue.empty():
      try:
        img, frame_id, cam_ts, pc_ts = frame_queue.get(timeout=0.2)
        video_writer.write(img)
        csv_writer.writerow([frame_count, frame_id, cam_ts, pc_ts])
        frame_count += 1

        if frame_count % 40 == 0:
          print(
              f"[Worker] {frame_count} images enregistrées... (Taille queue:"
              f" {frame_queue.qsize()})"
          )

        frame_queue.task_done()
      except queue.Empty:
        continue

  video_writer.release()
  print(
      f"[Worker] Enregistreur arrêté. Total images sauvegardées : {frame_count}"
  )


def frame_handler(cam: Camera, stream: Stream, frame: Frame):
  global last_frame_time
  if frame.get_status() == FrameStatus.Complete:
    now = time.time()
    last_frame_time = now
    first_trigger_received.set()

    img = frame.as_numpy_ndarray().copy()
    frame_id = frame.get_id()
    cam_timestamp = frame.get_timestamp()
    try:
      frame_queue.put_nowait((img, frame_id, cam_timestamp, now))
    except queue.Full:
      print(f"[Alerte Queue] File saturée ! Image {frame_id} ignorée.")
  else:
    print(
        f"[Alerte USB] Frame {frame.get_id()} incomplète (statut :"
        f" {frame.get_status()})"
    )

  cam.queue_frame(frame)


def run_preview_phase(
    cam: Camera, arduino, xml_path: str, preview_path: str
):
  """Phase 1 : Charge les réglages XML, force le trigger matériel, envoie 50 ms à l'Arduino et sauvegarde l'aperçu."""
  print("\n--- PHASE 1 : PRÉVISUALISATION (IMPULSION 50 ms) ---")
  print(f"Chargement des paramètres '{xml_path}'...")
  cam.load_settings(xml_path)

  try:
    cam.TriggerMode.set("On")
  except Exception as e:
    print(f"[Aperçu] Note : TriggerMode.set('On') -> {e}")

  preview_frames = []

  def preview_handler(c: Camera, s: Stream, frame: Frame):
    if frame.get_status() == FrameStatus.Complete:
      preview_frames.append(frame.as_numpy_ndarray().copy())
    c.queue_frame(frame)

  try:
    cam.start_streaming(handler=preview_handler, buffer_count=10)
    time.sleep(0.1)

    if arduino is not None:
      print(
          f"[Aperçu] Envoi du signal de déclenchement à l'Arduino ({int(PREVIEW_PULSE_DURATION_S * 1000)} ms)..."
      )
      arduino.write(b"S")
      time.sleep(PREVIEW_PULSE_DURATION_S)
      arduino.write(b"X")
      arduino.flush()
    else:
      print("[Aperçu] Avertissement : Arduino non connecté, aucun signal envoyé.")

    # Attendre 400 ms pour vider toutes les frames générées pendant cette impulsion
    time.sleep(0.4)

  except Exception as e:
    print(f"[Aperçu] Erreur lors de la capture de la prévisualisation : {e}")

  finally:
    cam.stop_streaming()
    time.sleep(0.3)  # Pause pour laisser le matériel/USB se stabiliser avant Phase 2

  if preview_frames:
    img = preview_frames[0]
    # Normaliser en 8-bit si la caméra capture en 10/12/16-bit pour éviter tout crash Tkinter/PIL
    if img.dtype != "uint8":
      img = cv2.normalize(img, None, 0, 255, cv2.NORM_MINMAX).astype("uint8")

    # Écriture atomique via fichier temporaire pour éviter la lecture d'un fichier incomplet par PIL
    tmp_path = preview_path + ".tmp.png"
    cv2.imwrite(tmp_path, img)
    os.replace(tmp_path, preview_path)
    print(
        f"[Aperçu] {len(preview_frames)} image(s) reçue(s). Image sauvegardée sous : {preview_path}"
    )
  else:
    print("[Aperçu] Aucune image reçue pendant la fenêtre de 50 ms.")


def run_recording_phase(cam: Camera, xml_path: str):
  """Phase 2 : Réarme le trigger matériel et attend strictement le signal principal avant de créer les fichiers."""
  global last_frame_time

  print("\n--- PHASE 2 : ENREGISTREMENT DÉCLENCHÉ ---")
  print(f"Rechargement de la configuration '{xml_path}'...")
  cam.load_settings(xml_path)

  try:
    cam.TriggerMode.set("On")
    print(
        f"[Config] TriggerMode = {cam.TriggerMode.get()}, TriggerSource ="
        f" {cam.TriggerSource.get()}"
    )
  except Exception as e:
    print(f"[Config] Note sur le trigger : {e}")

  # Réinitialiser les événements et vider la queue avant d'armer
  stop_event.clear()
  first_trigger_received.clear()
  while not frame_queue.empty():
    try:
      frame_queue.get_nowait()
    except queue.Empty:
      break

  width = cam.Width.get()
  height = cam.Height.get()
  print(f"Résolution détectée : {width}x{height}")

  writer_thread = None

  print("\n=======================================================")
  print("Caméra armée ! EN ATTENTE du signal de l'Arduino (Pin 8)...")
  print("Aucun fichier vidéo ne sera créé tant que le signal n'est pas reçu.")
  print("=======================================================\n")

  try:
    cam.start_streaming(handler=frame_handler, buffer_count=30)
    with open(os.path.join(OUTPUT_DIR, "camera.ready"), "w"):
      pass

    # Attendre explicitement le premier vrai trigger matériel avant de créer Video.avi et le CSV
    while not first_trigger_received.wait(timeout=0.05):
      if os.path.exists(STOP_FILE):
        return

    print("Signal détecté ! Démarrage de l'enregistrement vidéo et CSV...")
    writer_thread = threading.Thread(
        target=video_writer_worker, args=(width, height)
    )
    writer_thread.start()

    # Boucle de surveillance du flux
    while not os.path.exists(STOP_FILE):
      time.sleep(0.1)
      if time.time() - last_frame_time > 1.0:
        print(
            "\n[Info] Aucun signal reçu depuis 1 seconde. L'Arduino semble"
            " s'être arrêté."
        )
        break

  except KeyboardInterrupt:
    print("\n[Info] Arrêt manuel demandé par l'utilisateur (Ctrl+C).")

  except Exception as e:
    print(f"Erreur d'acquisition : {e}")

  finally:
    print("Arrêt du flux caméra...")
    try:
      cam.stop_streaming()
    except Exception:
      pass

    if writer_thread is not None:
      print("Finalisation du fichier vidéo (vidage de la mémoire)...")
      stop_event.set()
      writer_thread.join()
      print(f"\n[Terminé] Vidéo enregistrée sous : {OUTPUT_FILE}")
      print(f"[Terminé] FrameIDs enregistrés sous : {METADATA_FILE}")
    else:
      print("\n[Info] Aucun signal reçu : aucun fichier vidéo créé.")


def main():
  if MODE not in ("preview", "arm", "preview-and-arm"):
    raise SystemExit(f"Unknown camera mode: {MODE}")
  os.makedirs(OUTPUT_DIR, exist_ok=True)
  print(f"[Config] Dossier de sauvegarde vidéo : {OUTPUT_DIR}")

  arduino = connect_arduino(ARDUINO_PORT, ARDUINO_BAUD) if MODE != "arm" else None

  try:
    with VmbSystem.get_instance() as vmb:
      cams = vmb.get_all_cameras()
      if not cams:
        print("Aucune caméra détectée.")
        return

      with cams[0] as cam:
        print(f"Caméra connectée : {cam.get_name()}")

        # Phase 1 : Réglages + impulsion Arduino de 50 ms + sauvegarde d'aperçu
        if MODE != "arm":
          run_preview_phase(cam, arduino, XML_CONFIG_FILE, PREVIEW_FILE)

        # Phase 2 : Réarmement du trigger + attente du signal Arduino + enregistrement
        if MODE != "preview":
          run_recording_phase(cam, XML_CONFIG_FILE)
  finally:
    if arduino is not None and arduino.is_open:
      arduino.close()
      print("[Arduino] Connexion série fermée.")


if __name__ == "__main__":
  main()
