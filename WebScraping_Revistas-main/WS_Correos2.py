"""
Email_ORCID_Extractor.py
-------------------------
Script de extracción de datos diseñado para procesar una lista de URLs de visores de PDF
(típicamente de revistas académicas) y extraer información de contacto de los autores.

El script utiliza:
1.  *Selenium* para simular la navegación, interactuar con el visor de PDF incrustado
    en la página web y buscar ORCIDs y correos visibles.
2.  *Requests* y *PyMuPDF* para descargar el archivo PDF subyacente y realizar una
    extracción de texto completa para una búsqueda exhaustiva de correos y ORCIDs.
3.  *ThreadPoolExecutor* para procesar múltiples URLs de forma concurrente,
    optimizando el tiempo de ejecución.

Los resultados finales (correos y ORCIDs únicos) se guardan en archivos CSV.
"""

import pandas as pd # Importa la librería pandas para manejo de DataFrames.
import csv # Importa el módulo csv.
import os # Importa el módulo os para interactuar con el sistema operativo (directorios).
import selenium # Importa el módulo principal de Selenium.
from selenium import webdriver # Importa el WebDriver (controlador del navegador).
from selenium.webdriver.common.by import By # Importa By para localizar elementos (ej. ID, TAG_NAME).
from selenium.webdriver.common.keys import Keys # Importa Keys para simular pulsaciones de teclado (no usado directamente).
import time # Importa time para usar pausas (sleep).
from selenium.webdriver.chrome.service import Service # Importa Service para la gestión del driver.
from webdriver_manager.chrome import ChromeDriverManager # Importa ChromeDriverManager (gestión automática del driver, aunque no se usa en la instanciación).
import re # Importa re para usar expresiones regulares.
import requests # Importa requests para hacer peticiones HTTP (descargar PDF).
import io # Importa io para manejar streams de datos en memoria.
import fitz # PyMuPDF # Importa fitz (PyMuPDF) para leer y extraer texto de PDFs.
from urllib.parse import unquote, urlparse, parse_qs # Importa módulos para analizar y decodificar URLs.
import urllib3 # Importa urllib3 (usado para deshabilitar advertencias).
from selenium.webdriver.chrome.options import Options # Importa Options para configurar el navegador Chrome.
from selenium.common.exceptions import NoSuchElementException # Importa la excepción para cuando no se encuentra un elemento.
import threading # Importa threading (aunque se usa concurrent.futures).
from threading import Thread # Importa Thread (aunque se usa concurrent.futures).
import re, io, time, requests, fitz, urllib3 # Re-importación/agrupación de librerías para PyMuPDF/Requests/tiempo/URLs.
from urllib.parse import urlparse, parse_qs, unquote # Re-importación/agrupación de librerías para URLs.
from selenium import webdriver # Re-importación/agrupación de Selenium.
from selenium.webdriver.common.by import By # Re-importación/agrupación de By.
from selenium.webdriver.chrome.options import Options # Re-importación/agrupación de Options.
from selenium.common.exceptions import NoSuchElementException # Re-importación/agrupación de excepción.
import pandas as pd # Re-importación/agrupación de pandas.
from concurrent.futures import ThreadPoolExecutor, as_completed # Importa para ejecutar tareas en paralelo (hilos).


# === Configuración general ===
df = pd.read_csv(r"C:\Users\Carlos\OneDrive\Desktop\git\mi-primer-repositorio-de-git\PDFS_CORREOS2.csv", header=None) # Lee el archivo CSV con las URLs (sin cabecera).
pdfs = df[1] # Selecciona la columna de URLs (índice 1).
print(df) # Imprime el DataFrame para depuración.

# === Función principal ===
def scrape_emails(url): # Define la función principal que procesa una única URL.
    """
Procesa una URL de visor de PDF para extraer ORCIDs y correos electrónicos.

Realiza una extracción dual:
1. Scraping interactivo de la página (visor de PDF).
2. Descarga y análisis de texto del archivo PDF subyacente.

Args:
    url (str): La URL del artículo/visor de PDF a procesar.

Returns:
    dict: Un diccionario conteniendo la URL, la URL directa del PDF,
    y listas de correos y ORCIDs únicos encontrados.
    """
    print(f"\n[INICIO] Procesando: {url}") # Muestra un mensaje al iniciar el procesamiento de una URL.

    chrome_options = Options() # Crea un objeto para configurar las opciones de Chrome.
    chrome_options.add_argument("--headless=new") # Configura el modo 'headless' (sin interfaz visible).
    chrome_options.add_argument("--disable-gpu") # Deshabilita la GPU.
    chrome_options.add_argument("--no-sandbox") # Deshabilita el sandbox (a menudo necesario en headless/servidores).
    chrome_options.add_argument("--window-size=1920,1080") # Establece el tamaño de la ventana virtual.

    def get_orcids_from_page(driver): # Define una función anidada para extraer ORCIDs y correos de la página web.
        """
        Busca ORCIDs y correos electrónicos haciendo scroll y analizando el contenido
        dentro del visor de PDF incrustado (iframe).

        Args:
            driver (webdriver.Chrome): La instancia de Selenium controlando el navegador.

        Returns:
            tuple: Un conjunto (set) de ORCIDs y un conjunto (set) de correos.
        """
        orcids = set() # Inicializa un conjunto para ORCIDs únicos (extracción web).
        correos = set() # Inicializa un conjunto para correos únicos (extracción web).
        try: # Inicia bloque de manejo de errores para la interacción con el navegador.
            time.sleep(15) # Espera 15 segundos para que el visor de PDF se cargue.
            iframe = driver.find_element(By.TAG_NAME, "iframe") # Busca el elemento <iframe> (contenedor del visor).
            driver.switch_to.frame(iframe) # Cambia el foco de Selenium al contenido del iframe.
            scrollable_div = driver.find_element(By.ID, "viewerContainer") # Busca el div que contiene el PDF y es scrollable.

            step = 2000 # Define el tamaño del paso de scroll.
            delay = 1 # Define el retardo entre pasos de scroll.
            scroll_height = driver.execute_script("return arguments[0].scrollHeight", scrollable_div) # Obtiene la altura total del contenido scrollable.
            current_scroll = 0 # Inicializa el contador de scroll.

            while current_scroll < scroll_height: # Bucle para hacer scroll hasta el final del documento.
                current_scroll += step # Incrementa la posición de scroll.
                driver.execute_script("arguments[0].scrollTop = arguments[1]", scrollable_div, current_scroll) # Ejecuta el scroll con JavaScript.
                time.sleep(delay) # Pausa para permitir que el contenido se actualice.

                # Buscar ORCID
                links = driver.find_elements(By.XPATH, "//a[contains(@href, 'orcid.org/')]") # Busca enlaces que contengan 'orcid.org/'.
                for link in links: # Itera sobre los enlaces encontrados.
                    href = link.get_attribute("href") # Obtiene el atributo href (la URL del ORCID).
                    if href and "orcid.org" in href: # Verifica si es un enlace de ORCID.
                        orcids.add(href) # Añade el ORCID al conjunto.

                # Buscar correos
                spans = driver.find_elements(By.XPATH, "//span[contains(text(), '@')]") # Busca elementos span que contengan '@'.
                for span in spans: # Itera sobre los spans.
                    text = span.text.strip() # Obtiene el texto del span.
                emails_found = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text) # Busca patrones de correo dentro del texto.
                for email in emails_found: # Itera sobre los correos encontrados.
                    correos.add(email) # Añade el correo al conjunto.
        except Exception as e: # Captura cualquier excepción que ocurra.
            print("[ERROR en get_orcids_from_page]:", e) # Imprime el error.
        return orcids, correos # Devuelve los conjuntos de ORCIDs y correos.

    def get_emails_from_article(url): # Define la función para inicializar el navegador y buscar la URL del PDF.
        """
        Abre la URL, intenta localizar la URL directa del PDF incrustado (iframe/object)
        y ejecuta la búsqueda de ORCIDs/correos en la página.

        Args:
            url (str): URL del artículo.

        Returns:
            tuple: La URL del visor de PDF (o el PDF directo), y conjuntos de ORCIDs/correos
                encontrados por Selenium.
        """
        driver = webdriver.Chrome(options=chrome_options) # Inicializa el navegador Chrome con las opciones headless.
        driver.get(url) # Navega a la URL del artículo.
        time.sleep(20) # Espera 20 segundos para la carga completa de la página.

        pdf_url = "" # Inicializa la URL directa del PDF.
        try: # Intenta buscar la URL del PDF en un iframe.
            iframe = driver.find_element(By.TAG_NAME, "iframe") # Busca el iframe.
            pdf_url = iframe.get_attribute("src") # Obtiene la URL (src) del iframe.
            print("[INFO] PDF detectado en iframe:", pdf_url) # Imprime la URL encontrada.
        except NoSuchElementException: # Si no se encuentra el iframe, intenta buscar en un object.
            try: # Intenta buscar la URL del PDF en un object.
                pdf_object = driver.find_element(By.TAG_NAME, "object") # Busca el object.
                pdf_url = pdf_object.get_attribute("data") # Obtiene la URL (data) del object.
                print("[INFO] PDF detectado en object:", pdf_url) # Imprime la URL encontrada.
            except NoSuchElementException: # Si tampoco se encuentra el object.
                print("[ERROR] No se encontró PDF en la página.") # Imprime error.
                pass # Continúa la ejecución.

        orcids, correos = get_orcids_from_page(driver) # Llama a la función de extracción de ORCIDs/correos de la página.
        driver.quit() # Cierra el navegador y la sesión de Selenium.
        return pdf_url, orcids, correos # Devuelve la URL del PDF potencial y los resultados de Selenium.

    # === Obtener PDF URL y texto ===
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning) # Deshabilita advertencias de peticiones inseguras.
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"} # Define un User-Agent para las peticiones.

    def get_pdf_url(input_url): # Define la función para limpiar y obtener la URL directa del PDF.
        """
        Limpia y extrae la URL real del archivo PDF si está codificada dentro
        de los parámetros de consulta de un visor (ej. parámetro 'file').
        """
        parsed = urlparse(input_url) # Parsea la URL de entrada.
        params = parse_qs(parsed.query) # Obtiene los parámetros de consulta (query string).
        if "file" in params: # Si el parámetro 'file' existe.
            pdf_url = unquote(params["file"][0]) # Decodifica y extrae el valor del parámetro 'file'.
            return pdf_url # Devuelve la URL decodificada.
        return input_url # Si no hay parámetro 'file', devuelve la URL original.

    def extract_text_from_pdf_url(pdf_url): # Define la función para descargar y extraer texto del PDF.
        """
        Descarga el PDF directamente usando Requests y extrae todo su contenido
        de texto utilizando PyMuPDF (fitz).
        """
        
        if not pdf_url: # Si la URL del PDF está vacía.
            return "" # Devuelve cadena vacía.
        try: # Inicia bloque de manejo de errores para la descarga y lectura del PDF.
            r = requests.get(pdf_url, headers=headers, verify=False) # Descarga el PDF con Requests.
            doc = fitz.open(stream=io.BytesIO(r.content), filetype="pdf") # Abre el contenido binario del PDF con PyMuPDF.
            return "".join(page.get_text() for page in doc) # Extrae y concatena el texto de todas las páginas.
        except Exception as e: # Captura cualquier error durante la descarga o lectura del PDF.
            print("[ERROR PDF]:", e) # Imprime el error.
            return "" # Devuelve cadena vacía en caso de fallo.

    # === Lógica ===
    viewer_url, orcids, correos = get_emails_from_article(url) # Ejecuta el scraping web (Selenium).
    pdf_url = get_pdf_url(viewer_url) # Intenta limpiar y obtener la URL directa del PDF.
    text = extract_text_from_pdf_url(pdf_url) # Descarga el PDF y extrae el texto.

    # Extraer emails y orcids del texto
    match_emails = re.findall(r'[\w.+-]+@[\w-]+\.[\w.-]+', text) # Busca patrones de correo en el texto del PDF.
    match_orcids = re.findall(r"(?:https?://orcid\.org/)?\d{4}-\d{4}-\d{4}-\d{3}[0-9X]", text) # Busca patrones de ORCID en el texto del PDF.

    correos_finales = list(set(correos) | set(match_emails)) # Combina correos de web y texto, elimina duplicados (unión de sets).
    orcids_finales = list(set(orcids) | set(match_orcids)) # Combina ORCIDs de web y texto, elimina duplicados.

    print(f"[OK] {url} => {len(correos_finales)} correos, {len(orcids_finales)} ORCIDs") # Imprime el resultado final para la URL.
    return { # Devuelve un diccionario con los resultados consolidados.
        "url": url, # URL original.
        "pdf": pdf_url, # URL del PDF.
        "emails": correos_finales, # Lista de correos únicos.
        "orcids": orcids_finales # Lista de ORCIDs únicos.
    }

# === Ejecución con hilos ===

"""
Bloque de ejecución principal que gestiona el paralelismo mediante un pool de hilos
(ThreadPoolExecutor).

Las URLs se procesan en bloques (batches) definidos para manejar el volumen y guardar
resultados parciales de forma segura, evitando pérdidas en caso de interrupción.
"""

if __name__ == "__main__": # Inicia el bloque principal de ejecución.
    resultados_totales = [] # Lista para almacenar los resultados de la ejecución.
    prueba1 = pdfs[:20] # prueba pequeña primero # Selecciona las primeras 20 URLs para el primer batch.

    with ThreadPoolExecutor(max_workers=4) as executor: # Crea un pool de hilos con 4 trabajadores.
        futures = {executor.submit(scrape_emails, url): url for url in prueba1} # Envía cada URL a scrape_emails en un hilo, mapeando la tarea a su URL.

        for future in as_completed(futures): # Itera a medida que los hilos terminan.
            url = futures[future] # Obtiene la URL asociada al hilo completado.
            try: # Intenta obtener el resultado.
                resultado = future.result() # Obtiene el diccionario de resultados del hilo.
                resultados_totales.append(resultado) # Añade el resultado a la lista total.
            except Exception as e: # Captura si el hilo falló.
                print(f"[ERROR en {url}]: {e}") # Imprime el error con la URL.

    print("\n===== RESULTADOS TOTALES =====") # Cabecera de resultados.
    for r in resultados_totales: # Itera sobre los resultados recolectados.
        print(f"{r['url']} -> {len(r['emails'])} correos, {len(r['orcids'])} ORCIDs") # Imprime el resumen.

if __name__ == "__main__": # Bloque principal duplicado para la segunda tanda de URLs.
    resultados_totales = [] # Reinicia la lista de resultados para esta tanda.
    # prueba1 = pdfs[201:500] #Listo
    prueba1=pdfs[101:200] # Selecciona el rango de URLs 101 a 199.

    with ThreadPoolExecutor(max_workers=4) as executor: # Crea un nuevo pool de hilos.
        futures = {executor.submit(scrape_emails, url): url for url in prueba1} # Envía las nuevas URLs.

        for future in as_completed(futures): # Itera a medida que los hilos terminan.
            url = futures[future] # Obtiene la URL.
            try: # Intenta obtener el resultado.
                resultado = future.result() # Obtiene el resultado.
                resultados_totales.append(resultado) # Añade a la lista.
            except Exception as e: # Captura si el hilo falló.
                print(f"[ERROR en {url}]: {e}") # Imprime el error con la URL.

    # === Guardar resultados ===
    os.chdir(r"C:\Users\Carlos\OneDrive\Desktop\git\mi-primer-repositorio-de-git") # Cambia el directorio de trabajo para guardar los archivos.

    # Combinar todos los correos y ORCIDs
    todos_correos = [] # Lista para acumular todos los correos.
    todos_orcids = [] # Lista para acumular todos los ORCIDs.

    for r in resultados_totales: # Itera sobre todos los resultados de la tanda actual.
        todos_correos.extend(r["emails"]) # Añade los correos a la lista global.
        todos_orcids.extend(r["orcids"]) # Añade los ORCIDs a la lista global.

    # Eliminar duplicados
    todos_correos = list(set(todos_correos)) # Convierte a set (elimina duplicados) y luego a list.
    todos_orcids = list(set(todos_orcids)) # Convierte a set (elimina duplicados) y luego a list.

    # Crear y guardar DataFrames
    df_correos = pd.DataFrame(todos_correos, columns=["Correos"]) # Crea DataFrame para correos.
    df_orcids = pd.DataFrame(todos_orcids, columns=["ClaveOrcid"]) # Crea DataFrame para ORCIDs.

    # Guardar (append sin duplicar cabeceras)
    df_correos.to_csv("CORREOS_A.csv", mode="a", header=not os.path.exists("CORREOS_A.csv"), index=True) # Guarda/añade correos al CSV, escribiendo cabecera solo si es nuevo.
    df_orcids.to_csv("ClavesOrcid_A.csv", mode="a", header=not os.path.exists("ClavesOrcid_A.csv"), index=True) # Guarda/añade ORCIDs al CSV, escribiendo cabecera solo si es nuevo.