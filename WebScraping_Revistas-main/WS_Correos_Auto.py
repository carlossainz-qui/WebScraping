"""
Email_ORCID_Extractor_Auto.py
------------------------------
Script de extracción de datos robusto y reanudable diseñado para procesar una lista de URLs
de visores de PDF (típicamente de revistas académicas) y extraer información de contacto.

Características clave:
1. Estrategia dual: Scraping con Selenium y análisis directo del PDF con PyMuPDF/Requests.
2. Paralelismo: Usa ThreadPoolExecutor para procesar URLs concurrentemente.
3. Reanudación: Implementa un sistema de guardado de progreso para reanudar el procesamiento
   desde el último lote completado.
4. Guardado Incremental: Guarda los resultados de cada lote en archivos CSV.

Autor: Asistente Gemini (Basado en el trabajo original de Carlos Sainz y Mariana Verdugo)
"""

import pandas as pd
import csv
import os
import selenium
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
import time
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
import re
import requests
import io
import fitz # PyMuPDF
from urllib.parse import unquote, urlparse, parse_qs
import urllib3
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import NoSuchElementException
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
import sys # Añadido para manejo de codificación

# --- ⚙️ Configuración inicial ---

# 1. Rutas de Archivos y Configuración
# Define la ruta base para los archivos (Asegúrate de que esta ruta exista y sea accesible)
BASE_DIR = r"C:\Users\Carlos\OneDrive\Desktop\git\mi-primer-repositorio-de-git"
INPUT_CSV = os.path.join(BASE_DIR, "PDFS_CORREOS2.csv") # El archivo con las URLs.
PROGRESS_FILE = os.path.join(BASE_DIR, "progress_emails.txt") # Archivo para guardar el progreso.
BATCH_SIZE = 10 # Número de URLs a procesar por lote.
MAX_WORKERS = 4 # Número máximo de hilos concurrentes.

# Configura la codificación de salida para evitar errores con caracteres especiales
sys.stdout.reconfigure(encoding='utf-8')

# 2. Cargar URLs
df = pd.read_csv(INPUT_CSV, header=None) # Lee el archivo CSV con las URLs (sin cabecera).
pdfs = df[1].dropna().astype(str).tolist() # Selecciona la columna de URLs (índice 1), elimina nulos y convierte a lista.
print(f"Total de URLs a procesar: {len(pdfs)}")

# 3. Configuración del Navegador (Headless)
chrome_options = Options()
chrome_options.add_argument("--headless=new")
chrome_options.add_argument("--disable-gpu")
chrome_options.add_argument("--no-sandbox")
chrome_options.add_argument("--window-size=1920,1080")

# 4. Variables globales para paralelismo
resultados_totales = [] # Lista temporal para los resultados del lote actual
lock = threading.Lock() # Bloqueo para acceso seguro a la lista de resultados

# --- 🚀 Funciones de Extracción ---

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

def get_pdf_url(input_url):
    """
    Limpia y extrae la URL real del archivo PDF si está codificada.
    """
    parsed = urlparse(input_url)
    params = parse_qs(parsed.query)
    if "file" in params:
        pdf_url = unquote(params["file"][0])
        return pdf_url
    return input_url

def extract_text_from_pdf_url(pdf_url):
    """
    Descarga el PDF y extrae todo su contenido de texto.
    """
    if not pdf_url:
        return ""
    try:
        r = requests.get(pdf_url, headers=headers, verify=False, timeout=15) # Añadido timeout
        doc = fitz.open(stream=io.BytesIO(r.content), filetype="pdf")
        return "".join(page.get_text() for page in doc)
    except Exception as e:
        print(f"[ERROR PDF en descarga/lectura]: {e}")
        return ""

def get_orcids_from_page(driver):
    """
    Busca ORCIDs y correos electrónicos haciendo scroll y analizando el contenido
    dentro del visor de PDF incrustado (iframe) usando Selenium.
    """
    orcids = set()
    correos = set()
    try:
        time.sleep(15) # Espera la carga del visor
        iframe = driver.find_element(By.TAG_NAME, "iframe")
        driver.switch_to.frame(iframe)
        scrollable_div = driver.find_element(By.ID, "viewerContainer")

        step = 2000
        delay = 1
        scroll_height = driver.execute_script("return arguments[0].scrollHeight", scrollable_div)
        current_scroll = 0

        while current_scroll < scroll_height:
            current_scroll += step
            driver.execute_script("arguments[0].scrollTop = arguments[1]", scrollable_div, current_scroll)
            time.sleep(delay)

            # Buscar ORCID
            links = driver.find_elements(By.XPATH, "//a[contains(@href, 'orcid.org/')]")
            for link in links:
                href = link.get_attribute("href")
                if href and "orcid.org" in href:
                    orcids.add(href)

            # Buscar correos
            # Se ha mejorado la búsqueda de correos para incluir más etiquetas comunes, no solo span
            elements = driver.find_elements(By.XPATH, "//*[contains(text(), '@')]")
            for element in elements:
                text = element.text.strip()
                emails_found = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
                for email in emails_found:
                    correos.add(email)

    except NoSuchElementException:
         print("[INFO] No se encontró iframe o visor de PDF.")
    except Exception as e:
        print(f"[ERROR en get_orcids_from_page]: {e}")
    finally:
        driver.switch_to.default_content() # Vuelve al contenido principal
    return orcids, correos

def get_emails_from_article(url):
    """
    Abre la URL, localiza el PDF y ejecuta la búsqueda de ORCIDs/correos en la página.
    """
    driver = webdriver.Chrome(options=chrome_options)
    driver.set_page_load_timeout(30) # Añadido timeout de carga
    
    pdf_url = ""
    orcids = set()
    correos = set()

    try:
        driver.get(url)
        time.sleep(10) # Espera inicial
        
        # 1. Buscar URL del PDF incrustado
        try:
            iframe = driver.find_element(By.TAG_NAME, "iframe")
            pdf_url = iframe.get_attribute("src")
        except NoSuchElementException:
            try:
                pdf_object = driver.find_element(By.TAG_TAG, "object")
                pdf_url = pdf_object.get_attribute("data")
            except NoSuchElementException:
                pass

        # 2. Extraer ORCIDs/Correos de la página (dentro del visor)
        orcids, correos = get_orcids_from_page(driver)

    except Exception as e:
        print(f"[ERROR Selenium en {url}]: {e}")
    finally:
        driver.quit() # Cierra el navegador
    return pdf_url, orcids, correos

def scrape_emails(url):
    """
    Función principal que procesa una única URL, ejecuta la doble extracción y consolida resultados.
    """
    print(f"\n[INICIO] Procesando: {url}")

    # --- 1. Extracción Web y Obtención de PDF URL ---
    viewer_url, orcids_web, correos_web = get_emails_from_article(url)
    pdf_url = get_pdf_url(viewer_url)

    # --- 2. Descarga y Análisis de Texto del PDF ---
    text = extract_text_from_pdf_url(pdf_url)

    # Extraer emails y orcids del texto
    match_emails = re.findall(r'[\w.+-]+@[\w-]+\.[\w.-]+', text)
    match_orcids = re.findall(r"(?:https?://orcid\.org/)?\d{4}-\d{4}-\d{4}-\d{3}[0-9X]", text)

    # --- 3. Consolidación ---
    correos_finales = list(set(correos_web) | set(match_emails))
    orcids_finales = list(set(orcids_web) | set(match_orcids))

    print(f"[OK] {url} => {len(correos_finales)} correos, {len(orcids_finales)} ORCIDs")
    
    with lock: # Usa el lock global para añadir resultados al lote actual
        resultados_totales.append({
            "url": url,
            "pdf": pdf_url,
            "emails": correos_finales,
            "orcids": orcids_finales
        })


# --- 🏃‍♂️ Lógica de Ejecución Automática (Por Lotes) ---

def guardar_resultados_lote(batch_num, resultados_totales_lote):
    """
    Consolida los resultados del lote y los añade al archivo CSV.
    """
    todos_correos = []
    todos_orcids = []

    for r in resultados_totales_lote:
        todos_correos.extend(r["emails"])
        todos_orcids.extend(r["orcids"])

    # Eliminar duplicados a nivel de lote
    todos_correos = list(set(todos_correos))
    todos_orcids = list(set(todos_orcids))

    # Crear DataFrames (incluye URL, PDF, etc., para trazabilidad si se desea)
    # Aquí se guarda solo la lista de correos/ORCIDs únicos del lote
    df_correos = pd.DataFrame(todos_correos, columns=["Correos"])
    df_orcids = pd.DataFrame(todos_orcids, columns=["ClaveOrcid"])

    # Rutas de guardado
    correos_path = os.path.join(BASE_DIR, "CORREOS_AUTO.csv")
    orcids_path = os.path.join(BASE_DIR, "ClavesOrcid_AUTO.csv")

    # Guardar (append sin duplicar cabeceras)
    header_correos = not os.path.exists(correos_path)
    header_orcids = not os.path.exists(orcids_path)
    
    df_correos.to_csv(correos_path, mode="a", header=header_correos, index=False)
    df_orcids.to_csv(orcids_path, mode="a", header=header_orcids, index=False)

    print(f"Resultados del lote {batch_num + 1} guardados en CSV.")


def run_automatic_process():
    """
    Función principal que gestiona la reanudación, el procesamiento concurrente por lotes
    y el guardado incremental.
    """
    # 1. Leer progreso anterior
    start_batch = 0
    if os.path.exists(PROGRESS_FILE):
        try:
            with open(PROGRESS_FILE, "r") as f:
                start_batch = int(f.read().strip())
        except ValueError:
            print("[Advertencia] Archivo de progreso corrupto. Iniciando desde el lote 0.")
            start_batch = 0

    print(f"Reanudando procesamiento desde el lote: {start_batch}")

    # 2. Calcular lotes
    num_batches = (len(pdfs) // BATCH_SIZE) + (1 if len(pdfs) % BATCH_SIZE != 0 else 0)

    # 3. Iterar y procesar lotes
    for batch_num in range(start_batch, num_batches):
        start = batch_num * BATCH_SIZE
        end = min(start + BATCH_SIZE, len(pdfs))
        subset = pdfs[start:end]

        if not subset:
            break

        print(f"\n---Procesando bloque {batch_num + 1}/{num_batches} (URLs {start} a {end-1}) ---")

        # Limpiar resultados del lote anterior
        global resultados_totales
        resultados_totales.clear()

        # Ejecutar en hilos
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = {executor.submit(scrape_emails, url): url for url in subset}
            for future in as_completed(futures):
                url = futures[future]
                try:
                    future.result() # Eleva excepción si el hilo falló
                except Exception as e:
                    print(f"[ERROR CRÍTICO en {url}]: El hilo falló con la excepción: {e}")

        # 4. Guardar resultados y progreso
        guardar_resultados_lote(batch_num, resultados_totales)

        with open(PROGRESS_FILE, "w") as f:
            f.write(str(batch_num + 1)) # Escribe el número del *siguiente* lote a procesar

        print(f"Bloque {batch_num + 1} completado. Progreso actualizado.")

    print("\nTodos los bloques procesados con éxito.")

if __name__ == "__main__":
    run_automatic_process()